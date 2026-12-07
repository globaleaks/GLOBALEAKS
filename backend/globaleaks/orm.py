import random
import sqlite3
import threading
import time

from sqlalchemy import __version__ as sqlalchemy_version, create_engine, event
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool, QueuePool

from twisted.internet import reactor
from twisted.internet.threads import deferToThreadPool

from globaleaks.models import AuditLog


_ORM_DEBUG = False
_ORM_DB_URI = "sqlite:///:memory:"
_ORM_THREAD_POOL = None
_ORM_TRANSACTION_RETRIES = 20

# The engines of get_session, one per database: their connections are reused
# by the following transactions
_ENGINES = {}
_ENGINES_LOCK = threading.Lock()

# The connections kept open, as the threads always running in the ORM thread
# pool: each one keeps its page cache (PRAGMA cache_size). Further connections
# are opened when needed and closed after use, without limits, so that no
# transaction waits for a connection.
_POOL_SIZE = 4

# The connections are reused with SQLAlchemy 1.4 and later; with the previous
# versions every session opens its own engine and connection
POOLED = tuple(int(x) for x in sqlalchemy_version.split('.')[:2]) >= (1, 4)


SQLITE_DELETE=9
SQLITE_FUNCTION=31
SQLITE_INSERT=18
SQLITE_READ=20
SQLITE_SELECT=21
SQLITE_TRANSACTION=22
SQLITE_UPDATE=23


def make_db_uri(db_file):
    return 'sqlite:////' + db_file


def set_db_uri(db_uri):
    global _ORM_DB_URI
    _ORM_DB_URI = db_uri


def get_db_uri():
    return _ORM_DB_URI


def get_engine(db_uri=None, foreign_keys=True, orm_lockdown=True, pooled=False):
    """
    :param pooled: Keep the connections open to be reused, by any thread
    """
    if db_uri is None:
        db_uri = get_db_uri()

    kwargs = {}
    connect_args = {'timeout': 30}
    if pooled and ':memory:' not in db_uri:
        if sqlite3.threadsafety != 0:
            # A connection is used by a thread at a time; when returned to
            # the pool its transaction is rolled back, releasing its locks
            connect_args['check_same_thread'] = False
            kwargs = {'poolclass': QueuePool, 'pool_size': _POOL_SIZE, 'max_overflow': -1}
        else:
            kwargs = {'poolclass': NullPool}

    engine = create_engine(db_uri, connect_args=connect_args, echo=_ORM_DEBUG, **kwargs)

    def authorizer_callback(action, table, column, sql_location, ignore):
        if action in [SQLITE_DELETE,
                      SQLITE_INSERT,
                      SQLITE_READ,
                      SQLITE_SELECT,
                      SQLITE_TRANSACTION,
                      SQLITE_UPDATE] or \
           (action == SQLITE_FUNCTION and column in ['count',
                                                     'length',
                                                     'lower',
                                                     'min',
                                                     'max',
                                                     'substr']):
            return sqlite3.SQLITE_OK
        else:
            return sqlite3.SQLITE_DENY

    @event.listens_for(engine, "connect")
    def do_connect(conn, connection_record):
        conn.execute('PRAGMA journal_mode=DELETE')
        conn.execute('PRAGMA synchronous=FULL')
        conn.execute('PRAGMA cache_size=-32000')
        conn.execute('PRAGMA secure_delete=ON')
        conn.execute('PRAGMA trusted_schema=OFF')
        conn.execute('PRAGMA temp_store=MEMORY')
        conn.execute('PRAGMA dqs_ddl=0')
        conn.execute('PRAGMA dqs_dml=0')

        if hasattr(conn, 'setconfig'):  # Python 3.12+
            conn.setconfig(sqlite3.SQLITE_DBCONFIG_ENABLE_TRIGGER, False)
            conn.setconfig(sqlite3.SQLITE_DBCONFIG_ENABLE_VIEW, False)
            conn.setconfig(sqlite3.SQLITE_DBCONFIG_DEFENSIVE, True)

        if foreign_keys:
            conn.execute('PRAGMA foreign_keys=ON')

        if orm_lockdown:
            conn.set_authorizer(authorizer_callback)

    return engine


def _get_shared_engine(db_uri, foreign_keys):
    key = (db_uri or get_db_uri(), foreign_keys)

    with _ENGINES_LOCK:
        engine = _ENGINES.get(key)
        if engine is None:
            engine = _ENGINES[key] = get_engine(key[0], foreign_keys, pooled=True)

    return engine


def dispose_engines():
    """
    Close the connections kept open by the engines of get_session: to be
    called when the database file is replaced (e.g. by a migration), as the
    open connections would keep using the previous file.
    """
    with _ENGINES_LOCK:
        engines = list(_ENGINES.values())
        _ENGINES.clear()

    for engine in engines:
        engine.dispose()


def get_session(db_uri=None, foreign_keys=True):
    if not POOLED:
        return sessionmaker(bind=get_engine(db_uri, foreign_keys))()

    return sessionmaker(bind=_get_shared_engine(db_uri, foreign_keys))()



def enable_orm_debug():
    global _ORM_DEBUG
    _ORM_DEBUG = True


def set_thread_pool(thread_pool):
    global _ORM_THREAD_POOL
    _ORM_THREAD_POOL = thread_pool


def get_thread_pool():
    return _ORM_THREAD_POOL


def db_add(session, model_class, model_fields):
    obj = model_class(model_fields)
    session.add(obj)
    session.flush()
    return obj


def db_query(session, selector, filter=None):
    if isinstance(selector, tuple):
        q = session.query(*selector)
    else:
        q = session.query(selector)

    if filter is None:
        return q

    if isinstance(filter, tuple):
        return q.filter(*filter)
    else:
        return q.filter(filter)


def db_get(session, selector, filter=None):
    return db_query(session, selector, filter).one()


def db_del(session, selector, filter=None):
    db_query(session, selector, filter).delete(synchronize_session=False)


def db_log(session, **kwargs):
    entry = AuditLog()

    for key, value in kwargs.items():
         setattr(entry, key, value)

    session.add(entry)


class transact:
    """
    Class decorator for managing transactions.
    """

    def __init__(self, method):
        self.method = method
        self.instance = None

    def __get__(self, instance, owner):
        self.instance = instance
        return self

    def __call__(self, *args, **kwargs):
        return self.run(self._wrap, self.method, *args, **kwargs)

    def run(self, function, *args, **kwargs):
        return deferToThreadPool(reactor,
                                 get_thread_pool(),
                                 function,
                                 *args,
                                 **kwargs)

    def _wrap(self, function, *args, **kwargs):
        """
        Wrap provided function calling it inside a thread and
        passing the ORM session to it.
        """
        session = get_session()

        retries = 0

        try:
            while True:
                try:
                    if self.instance:
                        result = function(self.instance, session, *args, **kwargs)
                    else:
                        result = function(session, *args, **kwargs)

                    session.commit()
                except OperationalError as e:
                    session.rollback()

                    if "database is locked" not in str(e):
                        raise

                    retries += 1

                    if retries >= _ORM_TRANSACTION_RETRIES:
                        raise Exception("Transaction failed with too many retries")

                    time.sleep(0.2 * random.uniform(1, 2 ** retries))  # noqa: S311 - non-crypto backoff jitter
                except Exception:
                    session.rollback()
                    raise
                else:
                    return result
        finally:
            session.close()


class transact_sync(transact):
    def run(self, function, *args, **kwargs):
        return function(*args, **kwargs)


@transact
def tw(session, f, *args, **kwargs):
    return f(session, *args, **kwargs)
