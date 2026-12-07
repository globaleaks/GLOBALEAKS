import os
import sqlalchemy
import threading
from sqlalchemy import text
from twisted.internet.defer import inlineCallbacks
from twisted.trial.unittest import SkipTest

from globaleaks import orm
from globaleaks.models import Tenant
from globaleaks.orm import dispose_engines, get_engine, get_session, transact
from globaleaks.settings import Settings
from globaleaks.tests import helpers


class TestORM(helpers.TestGL):
    initialize_test_database_using_archived_db = False

    @transact
    def _transact_with_success(self, session):
        self.db_add_config(session)

    @transact
    def _transact_with_exception(self, session):
        self.db_add_config(session)
        raise Exception("antani")

    def db_add_config(self, session):
        session.add(Tenant())

    @inlineCallbacks
    def test_transact_with_stuff(self):
        yield self._transact_with_success()

        # now check data actually written
        session = get_session()
        self.assertEqual(session.query(Tenant).count(), 2)

    @inlineCallbacks
    def test_transaction_with_exception(self):
        session = get_session()
        count1 = session.query(Tenant).count()

        yield self.assertFailure(self._transact_with_exception(), Exception)

        count2 = session.query(Tenant).count()

        self.assertEqual(count1, count2)

    def test_transact_decorate_function(self):
        @transact
        def transaction(session):
            self.assertTrue(getattr(session, 'query'))

        return transaction()

    @inlineCallbacks
    def test_authorizer_callback_denied(self):
        session = get_session()

        # Denied operation, such as DROP TABLE (we expect an exception)
        yield self.assertRaises(sqlalchemy.exc.DatabaseError, session.execute, sqlalchemy.text("DROP TABLE Tenant"))

    def test_connections_are_reused(self):
        if not orm.POOLED:
            raise SkipTest('The connections are reused with SQLAlchemy 1.4 and later')

        def connection():
            session = get_session()
            try:
                return session.connection().connection.dbapi_connection
            finally:
                session.close()

        first = connection()
        self.assertIs(connection(), first)

        # by another thread
        ret = []
        t = threading.Thread(target=lambda: ret.append(connection()))
        t.start()
        t.join()
        self.assertIs(ret[0], first)

        # not after the replacement of the database file
        dispose_engines()
        self.assertIsNot(connection(), first)

    def test_returned_connections_hold_no_lock(self):
        if not orm.POOLED:
            raise SkipTest('The connections are reused with SQLAlchemy 1.4 and later')

        self.patch(orm, '_POOL_SIZE', 1)
        dispose_engines()

        session = get_session()
        session.execute(text('UPDATE tenant SET id = id WHERE id = -1'))
        session.close()

        # the write lock is released when the connection returns to the pool,
        # also by a transaction neither committed nor rolled back
        session = get_engine(foreign_keys=True, pooled=False, orm_lockdown=False).connect()
        try:
            with session.begin():
                session.exec_driver_sql('PRAGMA busy_timeout = 0')
                session.execute(text('UPDATE tenant SET id = id WHERE id = -1'))
        finally:
            session.close()

    def test_do_connect_pragmas_values(self):
        # Test that verifies that the PRAGMA configurations are effectively applied
        dstpath = os.path.join(Settings.working_path, 'globaleaks.db')
        engine = get_engine(db_uri="sqlite:////" + dstpath, foreign_keys=True, orm_lockdown=False)

        # Connect to the database
        with engine.connect() as conn:
            result = conn.execute(text("PRAGMA secure_delete")).fetchone()
            self.assertEqual(result[0], 1)  # ON = 1

            result = conn.execute(text("PRAGMA temp_store")).fetchone()
            self.assertEqual(result[0], 2)  # MEMORY = 2

            result = conn.execute(text("PRAGMA trusted_schema")).fetchone()
            self.assertEqual(result[0], 0)  # OFF = 0

            result = conn.execute(text("PRAGMA foreign_keys")).fetchone()
            self.assertEqual(result[0], 1)  # ON = 1

            result = conn.execute(text("PRAGMA journal_mode")).fetchone()
            self.assertEqual(result[0].upper(), "DELETE")

            result = conn.execute(text("PRAGMA synchronous")).fetchone()
            self.assertEqual(result[0], 2)  # FULL = 2

            result = conn.execute(text("PRAGMA cache_size")).fetchone()
            self.assertEqual(result[0], -32000) # 32MB
