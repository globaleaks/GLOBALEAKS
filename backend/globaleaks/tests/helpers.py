"""
Utilities and basic TestCases.
"""
import atexit
import base64
import copy
import contextlib
import glob
import json
import mimetypes
import os
import secrets
import shutil
import tempfile

from datetime import timedelta

from nacl.encoding import Base32Encoder, Base64Encoder
from nacl.public import PrivateKey

from urllib.parse import urlsplit  # pylint: disable=import-error


from twisted.internet.address import IPv4Address
from twisted.internet.defer import inlineCallbacks, Deferred
from twisted.internet.task import Clock
from twisted.python.failure import Failure
from twisted.trial import unittest
from twisted.web.test.requesthelper import DummyRequest

from . import TEST_DIR

from globaleaks import db, models, orm, jobs, __version__, DATABASE_VERSION
from globaleaks.db.appdata import load_appdata
from globaleaks.orm import transact, tw
from globaleaks.handlers.base import BaseHandler
from globaleaks.handlers.admin.context import create_context, get_context
from globaleaks.handlers.admin.field import create_field, db_create_field
from globaleaks.handlers.admin.questionnaire import db_get_questionnaire, create_questionnaire, duplicate_questionnaire
from globaleaks.handlers.admin.step import db_create_step
from globaleaks.handlers.admin.tenant import create as create_tenant, db_wizard
from globaleaks.handlers.admin.user import create_user
from globaleaks.handlers.admin.user_profile import user_permissions
from globaleaks.handlers.recipient import rtip
from globaleaks.handlers.whistleblower import wbtip
from globaleaks.handlers.whistleblower.submission import create_submission
from globaleaks.models import serializers
from globaleaks.models.config import db_set_config_variable
from globaleaks.rest import decorators
from globaleaks.rest.api import JSONEncoder
from globaleaks.sessions import initialize_submission_session, Sessions
from globaleaks.settings import Settings
from globaleaks.state import State, TenantState
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature

from globaleaks.utils import dpop as dpop_utils
from globaleaks.utils import tempdict
from globaleaks.utils.crypto import GCE, generateRandomKey, sha256, sha512
from globaleaks.utils.securetempfile import SecureTemporaryFile
from globaleaks.utils.utility import datetime_now, uuid4
from globaleaks.utils.log import log
from globaleaks.rest import api

GCE.options['OPSLIMIT'] = 1

################################################################################
# BEGIN MOCKS NECESSARY FOR DETERMINISTIC ENCRYPTION
VALID_PASSWORD = 'ACollectionOfDiplomaticHistorySince_1966_ToThe_Pr esentDay#'
VALID_SALT = GCE.generate_salt()
VALID_KEY = GCE.derive_key(VALID_PASSWORD, VALID_SALT)
VALID_HASH = sha256(Base64Encoder.decode(VALID_KEY.encode()))
# Step-up confirmation payload: the valid key as the client encodes it (UTF-16-LE, base64)
VALID_CONFIRMATION = base64.b64encode(VALID_KEY.encode('utf-16-le')).decode()
VALID_BASE64_IMG = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVQYV2NgYAAAAAMAAWgmWQ0AAAAASUVORK5CYII='
INVALID_PASSWORD = 'antani'

ESCROW_PRV_KEY, ESCROW_PUB_KEY = GCE.generate_keypair()
STAT_PRV_KEY, STAT_PUB_KEY = GCE.generate_keypair()

KEY = GCE.generate_key()
USER_KEY = Base64Encoder.decode(GCE.derive_key(VALID_PASSWORD, VALID_SALT).encode())
USER_PRV_KEY, USER_PUB_KEY = GCE.generate_keypair()
USER_PRV_KEY_ENC = Base64Encoder.encode(GCE.symmetric_encrypt(USER_KEY, USER_PRV_KEY))
USER_BKP_KEY, USER_REC_KEY = GCE.generate_recovery_key(USER_PRV_KEY)
USER_REC_KEY_PLAIN = GCE.asymmetric_decrypt(USER_PRV_KEY, Base64Encoder.decode(USER_REC_KEY))
USER_REC_KEY_PLAIN = Base32Encoder.encode(USER_REC_KEY_PLAIN).replace(b'=', b'').decode('utf-8')

USER_ESCROW_PRV_KEY = Base64Encoder.encode(GCE.asymmetric_encrypt(USER_PUB_KEY, ESCROW_PRV_KEY))

GCE_orig_generate_key = GCE.generate_key
GCE_orig_generate_keypair = GCE.generate_keypair

TOKEN = b"61af2d7fb2796730c9fb9e357ed4c0f9c87d8c6f6976c4ca3731238db43e87b0"
TOKEN_SALT = b"eed1d4c5a8e97f4f953d4bddd62957ac5f9e94af6a025c6b95300d72ba41b57e"
TOKEN_ANSWER = b"61af2d7fb2796730c9fb9e357ed4c0f9c87d8c6f6976c4ca3731238db43e87b0:142"

def mock_nullfunction(*args, **kwargs):
    return


def mock_gce_generate_key():
    return KEY



@transact
def drop_report_key_copies(session):
    """
    Bring the reports back to before the copies of their keys for the escrow and the statistics
    """
    session.query(models.InternalTip).update({'crypto_escrow_bkp1_key': '',
                                              'crypto_escrow_bkp2_key': '',
                                              'crypto_stat_tip_prv_key': ''})


def _public_key_of_copy(prv_key, copy):
    if not copy:
        return ''

    tip_prv_key = GCE.asymmetric_decrypt(prv_key, Base64Encoder.decode(copy))
    return PrivateKey(tip_prv_key, Base64Encoder).public_key.encode(Base64Encoder).decode()


@transact
def get_report_key_copies(session):
    """
    Return, for every report, its public key with the public keys of the private ones kept for the
    escrow of the root site and for the statistics, empty when the report holds no such copy
    """
    return {itip.id: (itip.crypto_tip_pub_key,
                      _public_key_of_copy(ESCROW_PRV_KEY, itip.crypto_escrow_bkp1_key),
                      _public_key_of_copy(STAT_PRV_KEY, itip.crypto_stat_tip_prv_key))
            for itip in session.query(models.InternalTip)}


def mock_gce_generate_keypair():
    return USER_PRV_KEY, USER_PUB_KEY


GCE.generate_key = mock_gce_generate_key
GCE.generate_keypair = mock_gce_generate_keypair
# END MOCKS NECESSARY FOR DETERMINISTIC ENCRYPTION
################################################################################

PGPKEYS = {}

DATA_DIR = os.path.join(TEST_DIR, 'data')
kp = os.path.join(DATA_DIR, 'gpg')
for filename in os.listdir(kp):
    with open(os.path.join(kp, filename)) as pgp_file:
        PGPKEYS[filename] = pgp_file.read()


log.print = mock_nullfunction


HTTPS_DATA = {
  'key': 'key.pem',
  'cert': 'cert.pem',
  'chain': 'chain.pem'
}


HTTPS_DATA_DIR = os.path.join(DATA_DIR, 'https')
for k, fname in HTTPS_DATA.items():
    with open(os.path.join(HTTPS_DATA_DIR, 'valid', fname)) as fd:
        HTTPS_DATA[k] = fd.read()


class FakeThreadPool:
    """
    A fake L{twisted.python.threadpool.ThreadPool}, running functions inside
    the main thread instead for easing tests.
    """

    def callInThreadWithCallback(self, onResult, func, *args, **kw):
        success = True
        try:
            result = func(*args, **kw)
        except Exception:
            result = Failure()
            success = False

        onResult(success, result)


def init_state():
    Settings.set_devel_mode()
    Settings.set_test_kdf()
    Settings.disable_notifications = True
    Settings.working_path = os.path.abspath('./working_path')

    Settings.eval_paths()

    if os.path.exists(Settings.working_path):
        shutil.rmtree(Settings.working_path)

    orm.set_thread_pool(FakeThreadPool())

    State.settings.enable_api_cache = False
    State.RateLimit.enabled = False

    State.tenants[1] = TenantState()
    State.tenants[1].cache.hostname = 'globaleaks.org'
    State.tenants[1].cache.encryption = True

    State.init_environment()

    Sessions.clear()


def get_token():
    token = State.tokens.new(1)
    State.tokens.pop(token.id)
    token.id = TOKEN
    token.salt = TOKEN_SALT
    State.tokens[token.id] = token
    return TOKEN_ANSWER


# A fixed ECDSA P-256 key pair used to produce valid DPoP proofs (RFC 9449) for
# the test suite; sessions forged by request() are bound to its thumbprint.
DPOP_PRV_KEY = ec.generate_private_key(ec.SECP256R1())
_dpop_pub = DPOP_PRV_KEY.public_key().public_numbers()
DPOP_JWK = {
    "kty": "EC",
    "crv": "P-256",
    "x": dpop_utils.b64url_encode(_dpop_pub.x.to_bytes(32, 'big')),
    "y": dpop_utils.b64url_encode(_dpop_pub.y.to_bytes(32, 'big'))
}
DPOP_JKT = dpop_utils.jwk_thumbprint(DPOP_JWK)


def make_dpop_proof(method, path, session_id=None):
    """Build a valid DPoP proof signed with the test key for the given request."""
    header = {"typ": "dpop+jwt", "alg": "ES256", "jwk": DPOP_JWK}
    payload = {
        "htm": method,
        "htu": path,
        "iat": dpop_utils.now_epoch(),
        "jti": secrets.token_hex(16)
    }

    if session_id is not None:
        payload["ath"] = dpop_utils.compute_ath(session_id)

    signing_input = dpop_utils.b64url_encode(json.dumps(header).encode()) + "." + \
                    dpop_utils.b64url_encode(json.dumps(payload).encode())

    der = DPOP_PRV_KEY.sign(signing_input.encode(), ec.ECDSA(hashes.SHA256()))
    r, s = decode_dss_signature(der)
    sig = dpop_utils.b64url_encode(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))

    return (signing_input + "." + sig).encode()


def dpop_htu(request):
    """Reconstruct the htu (request path only) the backend computes for a request."""
    return request.path.decode()


# Bind every session created during the tests to the test DPoP key, so that the
# strict per-request enforcement is satisfied even for sessions created directly
# via Sessions.new (i.e. bypassing request()).
_orig_sessions_new = Sessions.new


def _test_sessions_new(tid, user_id, user_tid, user_username, user_role, cc='', ek='',
                       roles=None, permissions=None, sk='', dpop_jkt=''):
    return _orig_sessions_new(tid, user_id, user_tid, user_username, user_role, cc, ek,
                              roles, permissions, sk, dpop_jkt or DPOP_JKT)


Sessions.new = _test_sessions_new


def forge_nested_answers(field_id, depth=3000):
    """
    Build an answers payload where field_id is recursively nested `depth`
    times: the denial-of-service shape that, once persisted, exhausts the
    recursion limit when a recipient opens, exports or redacts the report.
    """
    answers = {}
    cur = answers
    for _ in range(depth):
        child = {}
        cur[field_id] = [child]
        cur = child

    return answers


def get_dummy_step():
    return {
        'id': '',
        'label': 'Step 1',
        'description': 'Step Description',
        'order': 0,
        'triggered_by_score': 0,
        'triggered_by_options': [],
        'questionnaire_id': '',
        'children': []
    }


def get_dummy_field(type='checkbox'):
    return {
        'id': '',
        'instance': 'template',
        'template_id': '',
        'template_override_id': '',
        'step_id': '',
        'fieldgroup_id': '',
        'label': 'antani',
        'placeholder': '',
        'type': type,
        'description': 'field description',
        'hint': 'field hint',
        'multi_entry': False,
        'required': False,
        'statistical': False,
        'attrs': {},
        'options': get_dummy_fieldoption_list(),
        'children': [],
        'y': 1,
        'x': 1,
        'width': 0,
        'triggered_by_score': 0,
        'triggered_by_options': []
    }


def get_dummy_fieldoption_list():
    return [
        {
            'id': uuid4(),
            'label': 'Cafe del mare',
            'order': 0,
            'score_points': 100,
            'score_type': 'none',
            'trigger_receiver': [],
            'hint1': '',
            'hint2': '',
            'block_submission': False
        },
        {
            'id': uuid4(),
            'label': 'skrilx is here',
            'order': 0,
            'score_points': 97,
            'score_type': 'none',
            'trigger_field': '',
            'trigger_step': '',
            'trigger_receiver': [],
            'hint1': '',
            'hint2': '',
            'block_submission': False
        }
    ]


class MockDict:
    """
    This class just create all the shit we need for emulate a Node
    """

    def __init__(self):
        self.dummy_user = {
            'id': '',
            'username': 'maker@iz.cool.yeah',
            'password': VALID_KEY,
            'old_password': '',
            'salt': VALID_SALT,
            'role': 'receiver',
            'enabled': True,
            'name': 'Generic User',
            'description': 'King MockDummy',
            'last_login': '1970-01-01 00:00:00.000000',
            'language': 'en',
            'notification': True,
            'password_change_needed': False,
            'password_change_date': '1970-01-01 00:00:00.000000',
            'pgp_key_fingerprint': '',
            'pgp_key_public': '',
            'pgp_key_expiration': '1970-01-01 00:00:00.000000',
            'pgp_key_remove': False,
            'profile_id': 'none',
            'contexts': [],
            'forcefully_selected': True,
            'send_activation_link': False,
            'can_manage_settings': False,
            'can_grant_access_to_reports': True,
            'can_transfer_access_to_reports': True,
            'can_delete_submission': True,
            'can_postpone_expiration': True,
            'can_mask_information': True,
            'can_redact_information': True
        }

        self.dummy_questionnaire = {
            'id': 'test',
            'name': 'test'
        }

        self.dummy_context = {
            'id': '',
            'name': 'Already localized name',
            'description': 'Already localized desc',
            'order': 0,
            'receivers': [],
            'questionnaire_id': 'test',
            'additional_questionnaire_id': '',
            'select_all_receivers': True,
            'tip_timetolive': 20,
            'tip_reminder': 0,
            'maximum_selectable_receivers': 0,
            'show_context': True,
            'allow_recipients_selection': False,
            'show_receivers_in_alphabetical_order': False,
            'internally_available': True,
            'provide_access_code': True,
        }

        self.dummy_submission = {
            'context_id': '',
            'answers': {},
            'receivers': [],
            'mobile': False
        }

        self.dummy_node = {
            'name': 'Please, set me: name/title',
            'description': 'Platform description',
            'presentation': 'This is whæt æpp€ærs on top',
            'footer': 'check it out https://www.youtube.com/franksentus ;)',
            'footer_accessibility_declaration': '',
            'footer_privacy_policy': '',
            'footer_whistleblowing_policy': '',
            'disclaimer_text': '',
            'whistleblowing_question': '',
            'whistleblowing_button': '',
            'whistleblowing_destination': '/submission',
            'enable_receipt_login': True,
            'homepage': '/',
            'hostname': 'globaleaks.org',
            'rootdomain': 'antani.gov',
            'email': 'email@dummy.net',
            'languages_supported': [],  # ignored
            'languages_enabled': ['it', 'en'],
            'latest_version': __version__,
            'receipt_salt': VALID_SALT,
            'maximum_filesize': 30,
            'allow_indexing': False,
            'disable_submissions': False,
            'disable_privacy_badge': False,
            'default_language': 'en',
            'default_questionnaire': 'default',
            'default_user_profile': '',
            'admin_language': 'en',
            'simplified_login': False,
            'enable_scoring_system': False,
            'enable_signup': True,
            'signup_auto_authorize': True,
            'signup_demo': False,
            'signup_invite_only': False,
            'signup_profile': 'default',
            'signup_tos1_enable': False,
            'signup_tos1_title': '',
            'signup_tos1_text': '',
            'signup_tos1_checkbox_label': '',
            'signup_tos2_enable': False,
            'signup_tos2_title': '',
            'signup_tos2_text': '',
            'signup_tos2_checkbox_label': '',
            'enable_custom_privacy_badge': False,
            'custom_privacy_badge_text': '',
            'header_title_homepage': '',
            'contexts_clarification': '',
            'show_contexts_in_alphabetical_order': False,
            'threshold_free_disk_megabytes_high': 200,
            'threshold_free_disk_megabytes_low': 1000,
            'threshold_free_disk_percentage_high': 3,
            'threshold_free_disk_percentage_low': 10,
            'password_change_period': 90,
            'unread_reminder_time': 1,
            'enable_admin_exception_notification': True,
            'enable_developers_exception_notification': True,
            'counter_submissions': 0,
            'log_level': 'DEBUG',
            'log_accesses_of_internal_users': False,
            'two_factor': False,
            'encryption': False,
            'escrow': False,
            'adminonly': False,
            'basic_auth': False,
            'basic_auth_username': '',
            'basic_auth_password': '',
            'custom_support_url': '',
            'support_escalation': 'all',
            'pgp': False,
            'primary_color': '#0978CF',
            'antivirus_enabled': False,
            'antivirus_clamd_ip': 'localhost',
            'antivirus_clamd_port': 3310,
            'user_privacy_policy_text': '',
            'user_privacy_policy_url': '',
            'backup_enabled': True,
            'backup_time': '',
            'backup_period': 1,
            'backup_retention': 7,
            'idp': False,
            'idp_issuer': '',
            'idp_client_id': '',
            'idp_provisioning': False,
            'onionservice_enable': True,
            'default_tip_timetolive': 90,
            'demo': False,
            'signup_request_location': True,
            'signup_request_phone': True,
            'signup_request_tax_code': True,
            'signup_request_vat_code': True,
            'signup_request_subdomain': True,
        }

        self.dummy_network = {
            'anonymize_outgoing_connections': True,
            'onionservice_enable': True,
            'hostname': 'globaleaks.org',
            'https_admin': True,
            'https_analyst': True,
            'https_custodian': True,
            'https_receiver': True,
            'https_transmitter': True,
            'https_whistleblower': True,
            'ip_filter_admin': '',
            'ip_filter_admin_enable': False,
            'ip_filter_analyst': '',
            'ip_filter_analyst_enable': False,
            'ip_filter_custodian': '',
            'ip_filter_custodian_enable': False,
            'ip_filter_receiver': '',
            'ip_filter_receiver_enable': False,
            'ip_filter_transmitter': '',
            'ip_filter_transmitter_enable': False,
            'reachable_via_web': True
        }

        self.dummy_wizard = {
            'node_language': 'en',
            'node_name': 'test',
            'admin_username': 'admin',
            'admin_name': 'Giovanni Pellerano',
            'admin_password': VALID_KEY,
            'admin_mail_address': 'evilaliv3@globaleaks.org',
            'admin_escrow': True,
            'receiver_username': 'receipient',
            'receiver_name': 'Fabio Pietrosanti',
            'receiver_password': VALID_KEY,
            'receiver_mail_address': 'naif@globaleaks.org',
            'profile': 'default',
            'skip_admin_account_creation': False,
            'skip_recipient_account_creation': False,
            'enable_developers_exception_notification': True
        }

        self.dummy_signup = {
            'name': 'Responsabile',
            'surname': 'Anticorruzione',
            'role': '',
            'email': 'rpct@anticorruzione.it',
            'phone': '+390612345678',
            'subdomain': 'anac',
            'organization_name': 'Autorità Nazionale Anticorruzione',
            'organization_email': 'protocollo@anticorruzione.it',
            'organization_tax_code': '97584460584',
            'organization_vat_code': '97584460584',
            'organization_location': 'Via Marco Minghetti 10, 00187, Roma',
            'tos1': True,
            'tos2': True
        }


def get_dummy_attachment(name=None, content=None):
    if name is None:
        name = generateRandomKey() + ".pdf"

    content_type, _ = mimetypes.guess_type(name)

    if content is None:
        content = name.encode()

    temporary_file = SecureTemporaryFile(Settings.tmp_path)

    with temporary_file.open('w') as f:
        f.write(content)

    State.TempUploadFiles[os.path.basename(temporary_file.filepath)] = temporary_file

    return {
        'id': name,
        'date': datetime_now(),
        'name': name,
        'description': 'description',
        'body': temporary_file,
        'size': len(content),
        'filename': os.path.basename(temporary_file.filepath),
        'type': content_type,
        'submission': False,
        "reference_id": '',
        "visibility": b'public',
        "hash_sha256": sha256(content),
        "hash_sha512": sha512(content)
    }


def check_confirmation(self):
    return


# Most handler tests do not exercise the confirmation of sensitive operations;
# the check is replaced with a no-op and restored via self.patch() by the
# tests that verify it.
BaseHandler.real_check_confirmation = BaseHandler.check_confirmation
BaseHandler.check_confirmation = check_confirmation


def forge_request(uri=b'https://globaleaks.org/', tid=1,
                  headers=None, body='', args=None, client_addr=b'127.0.0.1', method=b'GET'):
    """
    Creates a twisted.web.Request compliant request that is from an external
    IP address.
    """
    _, host, path, query, frag = urlsplit(uri)

    x = host.split(b':')
    if len(x) > 1:
        host = x[0]
        port = int(x[1])
    elif uri.startswith(b'http://'):
        port = 8080
    else:
        port = 8443

    headers = headers if headers is not None else {}
    args = args if args is not None else {}

    request = DummyRequest([b''])
    request.tid = tid
    request.method = method
    request.uri = uri
    request.path = path
    request.args = args
    request.nonce = base64.b64encode(secrets.token_bytes(16))
    request._serverName = host

    request.code = 200
    request.hostname = b''
    request.headers = None
    request.client_ip = client_addr.decode()
    request.client_ua = b''
    request.client_using_mobile = False
    request.client_using_tor = False
    request.port = 8443
    request.language = 'en'
    request.multilang = False
    request.oidc_token = ''

    def isSecure():
        return request.port == 8443

    request.isSecure = isSecure

    def getResponseBody():
        return b''.join(request.written) if isinstance(request.written[0], bytes) else ''.join(request.written)

    request.getResponseBody = getResponseBody

    def getHost():
        return IPv4Address('TCP', request.client_ip, port)

    request.client = getHost()
    request.getHost = getHost

    def notifyFinish():
        return Deferred()

    request.notifyFinish = notifyFinish

    request.requestHeaders.setRawHeaders('host', [b'127.0.0.1'])
    request.requestHeaders.setRawHeaders('user-agent', [b'NSA Agent'])

    for k, v in headers.items():
        request.requestHeaders.setRawHeaders(k, [v])

    request.headers = request.getAllHeaders()

    class FakeBody:
        def read(self):
            ret = body
            if isinstance(ret, dict):
                ret = json.dumps(ret, cls=JSONEncoder)

            if isinstance(ret, str):
                ret = ret.encode()

            return ret

    request.content = FakeBody()

    return request


# The database a test starts from is the same for every test, and the population
# a test is given is the same for every test of its shape: both are built once
# and copied from there on, instead of being rebuilt hundreds of times over a
# run. They are kept out of the working path, which is wiped before each test,
# and named after the process, so that the workers of a parallel run do not
# read a copy another one is still writing.
DATABASE_TEMPLATES = os.path.join(tempfile.gettempdir(), f'globaleaks-tests-{os.getpid()}')
EMPTY_DATABASE_TEMPLATE = DATABASE_TEMPLATES + '-empty.db'
POPULATED_DATABASE_TEMPLATE = DATABASE_TEMPLATES + '-populated.db'
POPULATED_DATABASES = {}


@atexit.register
def drop_database_templates():
    for template in glob.glob(DATABASE_TEMPLATES + '*'):
        with contextlib.suppress(OSError):
            os.remove(template)


class TestGL(unittest.TestCase):
    initialize_test_database_using_archived_db = False
    pgp_configuration = 'ALL'
    clientside_hashing = True

    @inlineCallbacks
    def setUp(self):
        self.test_reactor = Clock()

        jobs.job.reactor = self.test_reactor
        tempdict.TempDict.reactor = self.test_reactor

        self.state = State

        init_state()

        self.setup_dummies()

        if self.initialize_test_database_using_archived_db:
            shutil.copy(
                os.path.join(DATA_DIR, 'workingdirs', 'empty', str(DATABASE_VERSION), 'globaleaks.db'),
                os.path.join(Settings.db_file_path)
            )
        elif os.path.exists(EMPTY_DATABASE_TEMPLATE):
            # The database a test starts from is the same for every test: it is
            # built once and copied from there on, so that the schema and the
            # defaults are not rebuilt hundreds of times over a run
            shutil.copy(EMPTY_DATABASE_TEMPLATE, Settings.db_file_path)
        else:
            yield db.create_db()
            yield db.initialize_db()

            shutil.copy(Settings.db_file_path, EMPTY_DATABASE_TEMPLATE)

        yield self.set_hostnames(1)

        yield db.refresh_tenant_cache()

        self.internationalized_text = load_appdata()['node']['whistleblowing_button']

    @transact
    def set_hostnames(self, session, i):
        hosts = [('www.antani.gov', 'aaaaaaaaaaaaaaaa.onion'),
                 ('www.state.gov', 'bbbbbbbbbbbbbbbb.onion'),
                 ('www.gov.il', 'cccccccccccccccc.onion'),
                 ('www.gov.cn', 'eeeeeeeeeeeeeeee.onion'),
                 ('governament.ru', 'dddddddddddddddd.onion')]

        hostname, onionservice = hosts[i]
        db_set_config_variable(session, i, 'hostname', hostname)
        db_set_config_variable(session, i, 'onionservice', onionservice)

    def setup_dummies(self):
        dummy_stuff = MockDict()

        self.dummy_wizard = dummy_stuff.dummy_wizard
        self.dummy_signup = dummy_stuff.dummy_signup
        self.dummy_network = dummy_stuff.dummy_network
        self.dummy_questionnaire = dummy_stuff.dummy_questionnaire
        self.dummy_context = dummy_stuff.dummy_context
        self.dummy_submission = dummy_stuff.dummy_submission
        self.dummy_admin = self.get_dummy_user('admin', 'admin')
        self.dummy_analyst = self.get_dummy_user('analyst', 'analyst')
        self.dummy_custodian = self.get_dummy_user('custodian', 'custodian')
        self.dummy_receiver_1 = self.get_dummy_receiver('receiver1')
        self.dummy_receiver_2 = self.get_dummy_receiver('receiver2')

        if self.pgp_configuration == 'ALL':
            self.dummy_receiver_1['pgp_key_public'] = PGPKEYS['VALID_PGP_KEY1_PUB']
            self.dummy_receiver_2['pgp_key_public'] = PGPKEYS['VALID_PGP_KEY2_PUB']
        elif self.pgp_configuration == 'ONE_VALID_ONE_EXPIRED':
            self.dummy_receiver_1['pgp_key_public'] = PGPKEYS['VALID_PGP_KEY1_PUB']
            self.dummy_receiver_2['pgp_key_public'] = PGPKEYS['EXPIRED_PGP_KEY_PUB']
        elif self.pgp_configuration == 'NONE':
            self.dummy_receiver_1['pgp_key_public'] = ''
            self.dummy_receiver_2['pgp_key_public'] = ''

        self.dummy_node = dummy_stuff.dummy_node

        self.assertEqual(os.listdir(Settings.attachments_path), [])
        self.assertEqual(os.listdir(Settings.tmp_path), [])

    def get_dummy_user(self, role, username):
        new_u = dict(MockDict().dummy_user)
        new_u['id'] = username
        new_u['role'] = role

        if role == 'admin':
            new_u['roles'] = [role, 'custodian']
        else:
            new_u['roles'] = [role]

        new_u['username'] = username
        new_u['name'] = new_u['public_name'] = new_u['mail_address'] = f"{username}@{username}.xxx"
        new_u['description'] = ''
        new_u['password'] = VALID_KEY
        new_u['enabled'] = True
        new_u['salt'] = VALID_SALT

        return new_u

    def get_dummy_receiver(self, username):
        new_u = self.get_dummy_user('receiver', username)
        new_r = dict(MockDict().dummy_user)

        return {**new_r, **new_u}

    @staticmethod
    def random_text_answer(field):
        """
        Return a text answer, as long as the field admits

        :param field: The field being answered
        """
        text = ''.join(chr(x) for x in range(0x400, 0x4FF))

        try:
            max_len = int(field.get('attrs', {}).get('max_len', {}).get('value'))
        except (TypeError, ValueError):
            max_len = -1

        return {'value': text[:max_len] if 0 < max_len < len(text) else text}

    def fill_random_field_recursively(self, answers, field):
        field_type = field['type']

        if field_type == 'checkbox':
            value = {option['id']: True for option in field['options']}
        elif field_type in {'selectbox', 'multichoice'}:
            value = {'value': field['options'][0]['id']}
        elif field_type == 'date':
            value = {'value': datetime_now().isoformat()}
        elif field_type == 'daterange':
            value = {'value': '1741734000000:1742425200000'}
        elif field_type == 'tos':
            value = {'value': True}
        elif field_type in {'fileupload', 'voice'}:
            # A file and a recording are attached apart from the answers: nothing to fill in here
            value = {'value': ''}
        elif field_type == 'fieldgroup':
            value = {}
            for child in field['children']:
                self.fill_random_field_recursively(value, child)
        else:
            value = self.random_text_answer(field)

        answers[field['id']] = [value]

    @transact
    def fill_random_answers(self, session, questionnaire_id):
        """
        return randomly populated questionnaire
        """
        answers = {}

        questionnaire = db_get_questionnaire(session, 1, questionnaire_id, 'en')

        for step in questionnaire['steps']:
            for field in step['children']:
                self.fill_random_field_recursively(answers, field)

        return answers

    @transact
    def questionnaire_named(self, session, name):
        questionnaire = session.query(models.Questionnaire) \
                               .filter(models.Questionnaire.name == name).one()

        return {'id': questionnaire.id, 'name': questionnaire.name}

    @inlineCallbacks
    def copy_questionnaire(self, questionnaire_id, name):
        """
        Copy a questionnaire and return the copy
        """
        yield duplicate_questionnaire(1, None, questionnaire_id, name)

        return (yield self.questionnaire_named(name))

    @inlineCallbacks
    def get_dummy_submission(self, context_id):
        """
        this may works until the content of the fields do not start to be validated. like
        numbers shall contain only number, and not URL.
        This validation would not be implemented in validate_request but in structures.Fields

        need to be enhanced generating appropriate data based on the fields.type
        """
        context = yield get_context(1, context_id, 'en')
        answers = yield self.fill_random_answers(context['questionnaire_id'])

        if self.clientside_hashing:
            receipt = GCE.derive_key(GCE.generate_receipt(), VALID_SALT)
        else:
            receipt = GCE.generate_receipt()

        return {
            'context_id': context_id,
            'receivers': context['receivers'],
            'identity_provided': False,
            'answers': answers,
            'receipt': receipt
        }

    def get_dummy_attachment(self, name=None, content=None):
        return get_dummy_attachment(name=name, content=content)

    def get_dummy_redirect(self, x=''):
        return {
            'path1': '/old' + x,
            'path2': '/new' + x
        }

    def emulate_file_upload(self, session, n):
        """
        This emulates the file upload of an incomplete submission
        """
        for _ in range(n):
            session.files.append(self.get_dummy_attachment())

    @transact
    def get_rtips(self, session):
        ret = []
        for i, r in session.query(models.InternalTip, models.ReceiverTip) \
                         .filter(models.ReceiverTip.internaltip_id == models.InternalTip.id,
                                 models.ReceiverTip.receiver_id == self.dummy_receiver_1['id'],
                                 models.InternalTip.tid == 1):
            ret.append(serializers.serialize_rtip(session, i, r, 'en'))

        return ret

    @transact
    def add_redaction(self, session, itip_id, reference_id, temporary_redaction, entry='0'):
        redaction = models.Redaction()
        redaction.internaltip_id = itip_id
        redaction.reference_id = reference_id
        redaction.entry = entry
        redaction.temporary_redaction = temporary_redaction
        redaction.permanent_redaction = []
        session.add(redaction)

    @transact
    def set_redaction_privileges(self, session, user_id, value):
        user = session.get(models.User, user_id)
        # The permissions are read from the profile of the user
        for permission in ('can_mask_information', 'can_redact_information'):
            row = session.query(models.UserProfilePermission) \
                         .filter(models.UserProfilePermission.profile_id == user.profile_id,
                                 models.UserProfilePermission.permission == permission).one_or_none()
            if value and row is None:
                session.add(models.UserProfilePermission({'profile_id': user.profile_id,
                                                          'permission': permission}))
            elif not value and row is not None:
                session.delete(row)

    @transact
    def get_wbfiles(self, session, rtip_id):
        return [x[0] for x in session.query(models.WhistleblowerFile.id) \
                                     .filter(models.WhistleblowerFile.receivertip_id == rtip_id)]

    @transact
    def get_ifiles_by_wbtip_id(self, session, wbtip_id):
        return [x[0] for x in session.query(models.InternalFile.id) \
                                     .filter(models.InternalFile.internaltip_id == wbtip_id)]

    @transact
    def get_wbtips(self, session):
        ret = []
        for i in session.query(models.InternalTip) \
                        .filter(models.InternalTip.tid == 1):
            x = serializers.serialize_wbtip(session, i, 'en')
            x['receivers_ids'] = list(zip(*session.query(models.ReceiverTip.receiver_id)
                                           .filter(models.ReceiverTip.internaltip_id == i.id), strict=True))[0]
            ret.append(x)

        return ret

    @transact
    def get_rfiles(self, session, wbtip_id):
        return [{'id': rfile.id} for rfile in session.query(models.ReceiverFile)
                                                       .filter(models.ReceiverFile.internaltip_id == wbtip_id)]

    @transact
    def set_user_enabled(self, session, user_id, enabled):
        session.query(models.User).filter(models.User.id == user_id).one().enabled = enabled

    def db_test_model_count(self, session, model, n):
        self.assertEqual(session.query(model).count(), n)

    @transact
    def test_model_count(self, session, model, n):
        self.db_test_model_count(session, model, n)

    @transact
    def get_model_count(self, session, model):
        return session.query(model).count()

    def write_reset_token(self, token, user_id):
        """Seed a password-reset token on the ramdisk as the backend expects it."""
        token_path = os.path.abspath(os.path.join(State.settings.ramdisk_path, sha256(token).decode()))
        with open(token_path, "w") as f:
            f.write(user_id)

    def verify_questionnaire_hashes(self, tip_desc):
        self.assertTrue('questionnaires' in tip_desc)
        self.assertTrue(len(tip_desc['questionnaires']) > 0)

        for questionnaire in tip_desc['questionnaires']:
            self.assertTrue('hash_sha256' in questionnaire)
            self.assertTrue('hash_sha512' in questionnaire)
            self.assertIsInstance(questionnaire['hash_sha256'], str)
            self.assertIsInstance(questionnaire['hash_sha512'], str)
            self.assertTrue(len(questionnaire['hash_sha256']) > 0)
            self.assertTrue(len(questionnaire['hash_sha512']) > 0)
            self.assertEqual(len(questionnaire['hash_sha256']), 64)
            self.assertEqual(len(questionnaire['hash_sha512']), 128)


class TestGLWithPopulatedDB(TestGL):
    population_of_recipients = 2
    population_of_submissions = 2
    population_of_attachments = 2
    population_of_tenants = 3

    # Seed a legacy report so the tenant starts in server-side hashing mode.
    wb_legacy_receipt_seed = False

    def population_signature(self):
        """
        What makes the population of a test differ from the population of another
        """
        return '-'.join(str(x) for x in (self.population_of_tenants,
                                         self.wb_legacy_receipt_seed,
                                         self.pgp_configuration,
                                         self.clientside_hashing,
                                         # a population whose keys are all the same
                                         # is not the population of one whose keys differ
                                         GCE.generate_keypair is mock_gce_generate_keypair))

    @inlineCallbacks
    def setUp(self):
        yield TestGL.setUp(self)

        # A population of the same shape is built once and copied from there on:
        # the database it produced, and the descriptors the test reads it by
        signature = self.population_signature()
        built = POPULATED_DATABASES.get(signature)

        if built is not None:
            shutil.copy(built['database'], Settings.db_file_path)
            self.__dict__.update(copy.deepcopy(built['descriptors']))
        else:
            before = set(self.__dict__)
            yield self.fill_data()

            database = f'{POPULATED_DATABASE_TEMPLATE}.{signature}'
            shutil.copy(Settings.db_file_path, database)

            POPULATED_DATABASES[signature] = {
                'database': database,
                'descriptors': copy.deepcopy({k: v for k, v in self.__dict__.items()
                                              if k.startswith('dummy') or k not in before})
            }
        yield db.refresh_tenant_cache()

    @transact
    def mock_users_keys(self, session):
        OLD_USER_KEY, OLD_USER_KEY_HASH = GCE.calculate_key_and_hash(VALID_PASSWORD, VALID_SALT)
        OLD_USER_PRV_KEY_ENC = Base64Encoder.encode(GCE.symmetric_encrypt(OLD_USER_KEY, USER_PRV_KEY))

        db_set_config_variable(session, 1, 'receipt_salt', VALID_SALT)
        db_set_config_variable(session, 1, 'crypto_escrow_pub_key', ESCROW_PUB_KEY)
        db_set_config_variable(session, 1, 'crypto_stat_pub_key', STAT_PUB_KEY)

        for user in session.query(models.User):
            if user.id == self.dummy_admin['id']:
                user.crypto_escrow_prv_key = Base64Encoder.encode(GCE.asymmetric_encrypt(USER_PUB_KEY, ESCROW_PRV_KEY))

            # The statistical key is held by the analysts alone
            if user.id == self.dummy_analyst['id']:
                user.crypto_global_stat_prv_key = Base64Encoder.encode(GCE.asymmetric_encrypt(USER_PUB_KEY, STAT_PRV_KEY))

            if self.clientside_hashing:
                user.salt = VALID_SALT
                user.hash = VALID_HASH
                user.crypto_prv_key = USER_PRV_KEY_ENC
            else:
                user.salt = VALID_SALT
                user.hash = OLD_USER_KEY_HASH
                user.crypto_prv_key = OLD_USER_PRV_KEY_ENC

            user.crypto_pub_key = USER_PUB_KEY
            user.crypto_bkp_key = USER_BKP_KEY
            user.crypto_rec_key = USER_REC_KEY

            user.crypto_escrow_bkp1_key = Base64Encoder.encode(GCE.asymmetric_encrypt(ESCROW_PUB_KEY, USER_PRV_KEY))

    @inlineCallbacks
    def fill_data(self):
        # fill_data/create_admin
        self.dummy_admin = yield create_user(1, None, self.dummy_admin, 'en')

        # fill_data/create_analyst
        self.dummy_analyst = yield create_user(1, None, self.dummy_analyst, 'en')

        # fill_data/create_custodian
        self.dummy_custodian = yield create_user(1, None, self.dummy_custodian, 'en')

        # fill_data/create_receiver
        self.dummy_receiver_1 = yield create_user(1, None, self.dummy_receiver_1, 'en')
        self.dummy_receiver_2 = yield create_user(1, None, self.dummy_receiver_2, 'en')

        yield self.mock_users_keys()

        # fill_data/create 'test' questionnaire'
        self.dummy_questionnaire = yield create_questionnaire(1, None, self.dummy_questionnaire, 'en')

        # create a first step including every type of question
        step = get_dummy_step()
        step['questionnaire_id'] = self.dummy_questionnaire['id']
        step = yield tw(db_create_step, 1, step, 'en')
        fieldgroup_id = ''
        for t in models.field_types:
            field = get_dummy_field(t)
            field['step_id'] = step['id']
            field = yield create_field(1, field, 'en')
            if t == 'fieldgroup':
                fieldgroup_id = field['id']

        # create children fields for the fieldgroup created
        for t in models.field_types:
            field = get_dummy_field(t)
            field['fieldgroup_id'] = fieldgroup_id
            yield create_field(1, field, 'en')

        # create a second step including the whistleblower identity question
        step = get_dummy_step()
        step['questionnaire_id'] = self.dummy_questionnaire['id']
        step = yield tw(db_create_step, 1, step, 'en')
        yield self.add_whistleblower_identity_field_to_step(step['id'])

        # fill_data/create_context
        self.dummy_context['receivers'] = [self.dummy_receiver_1['id'], self.dummy_receiver_2['id']]
        self.dummy_context = yield create_context(1, None, self.dummy_context, 'en')

        # fill_data create_tenant
        for i in range(1, self.population_of_tenants):
            name = 'tenant-' + str(i+1)
            t = yield create_tenant({'name': name, 'active': True, 'subdomain': name, 'profile': 'default'})
            yield tw(db_wizard, t['id'], '127.0.0.1', self.dummy_wizard)
            yield self.set_hostnames(i)

        if self.wb_legacy_receipt_seed:
            yield self.mock_whistleblower_legacy_receipt_mode()

    @transact
    def mock_whistleblower_legacy_receipt_mode(self, session):
        itip = models.InternalTip()
        itip.tid = 1
        itip.context_id = self.dummy_context['id']
        itip.progressive = -1
        _, itip.receipt_hash = GCE.calculate_key_and_hash(GCE.generate_receipt(), VALID_SALT)
        session.add(itip)

    @transact
    def clear_whistleblower_legacy_receipt_seed(self, session):
        # Drop the seed once real server-hashed reports keep the tenant in mode.
        session.query(models.InternalTip).filter(models.InternalTip.progressive == -1).delete()

    @transact
    def add_whistleblower_identity_field_to_step(self, session, step_id):
        wbf = session.query(models.Field).filter(models.Field.id == 'whistleblower_identity', models.Field.tid == 1).one()

        reference_field = get_dummy_field()
        reference_field['instance'] = 'reference'
        reference_field['template_id'] = wbf.id
        reference_field['step_id'] = step_id
        db_create_field(session, 1, reference_field, 'en')

    def perform_submission_start(self):
        return initialize_submission_session(1)

    def perform_submission_uploads(self, submission_id):
        for _ in range(self.population_of_attachments):
            Sessions.get(submission_id).files.append(self.get_dummy_attachment())

    @inlineCallbacks
    def perform_submission_actions(self, session_id):
        receipt = self.dummy_receipt = GCE.generate_receipt()
        if self.clientside_hashing:
            receipt = GCE.derive_key(receipt, VALID_SALT)

        session = Sessions.get(session_id)

        self.dummy_submission['context_id'] = self.dummy_context['id']
        self.dummy_submission['receivers'] = self.dummy_context['receivers']
        self.dummy_submission['identity_provided'] = False
        self.dummy_submission['answers'] = yield self.fill_random_answers(self.dummy_context['questionnaire_id'])
        self.dummy_submission['receipt'] = receipt

        yield create_submission(1, self.dummy_submission, session, True, False)

    @inlineCallbacks
    def perform_post_submission_actions(self):
        self.dummy_rtips = yield self.get_rtips()

        for rtip_desc in self.dummy_rtips:
            yield rtip.create_comment(1,
                                      rtip_desc['receiver_id'],
                                      rtip_desc['id'],
                                      'comment')

        self.dummy_wbtips = yield self.get_wbtips()

        for wbtip_desc in self.dummy_wbtips:
            yield wbtip.create_comment(1,
                                       wbtip_desc['id'],
                                       'comment')

    @inlineCallbacks
    def perform_minimal_submission_actions(self):
        session = self.perform_submission_start()
        self.perform_submission_uploads(session.id)
        yield self.perform_submission_actions(session.id)

        if self.wb_legacy_receipt_seed:
            yield self.clear_whistleblower_legacy_receipt_seed()

    @inlineCallbacks
    def perform_full_submission_actions(self):
        """Populates the DB with tips, comments, and files"""
        for _ in range(self.population_of_submissions):
            session = self.perform_submission_start()
            self.perform_submission_uploads(session.id)
            yield self.perform_submission_actions(session.id)

        if self.wb_legacy_receipt_seed:
            yield self.clear_whistleblower_legacy_receipt_seed()

        yield self.perform_post_submission_actions()

    @transact
    def set_itips_expiration(self, session, date):
        session.query(models.InternalTip).update({'expiration_date': date})

    @transact
    def set_itips_expiration_as_near_to_expire(self, session):
        date = datetime_now() + timedelta(days=self.state.tenants[1].cache.notification.tip_expiration_threshold - 1)
        session.query(models.InternalTip).update({'expiration_date': date})

    @transact
    def set_itips_expiration_as_expired(self, session):
        date = datetime_now()
        session.query(models.InternalTip).update({'expiration_date': date})


class TestHandler(TestGLWithPopulatedDB):
    """
    :attr _handler: handler class to be tested
    """
    session = None
    _handler = None
    _test_desc = {}
    # _test_desc = {
    #  'model': Context
    #  'create': context.create_context
    #  'data': {
    #
    #  }
    # }
    can_upload_files = True

    def setUp(self):
        return TestGL.setUp(self)

    def _dummy_user_id(self, role):
        """
        Return the identifier of the dummy user that impersonates a role
        """
        return {'admin': lambda: self.dummy_admin['id'],
                'analyst': lambda: self.dummy_analyst['id'],
                'receiver': lambda: self.dummy_receiver_1['id'],
                'custodian': lambda: self.dummy_custodian['id']}.get(role, lambda: None)()

    def _new_session(self, tid, user_id, role, permissions, properties):
        """
        Open the session a mock request is performed with
        """
        if role == 'whistleblower' and user_id is None:
            session = initialize_submission_session(1, dpop_jkt=DPOP_JKT)
        else:
            escrow_prv_key = USER_ESCROW_PRV_KEY if role == 'admin' else ''
            session = Sessions.new(tid, user_id, 1, user_id, role, USER_PRV_KEY, escrow_prv_key, [role], permissions, dpop_jkt=DPOP_JKT)

        session.permissions = self._session_permissions(role, permissions)

        if properties:
            session.properties.update(properties)

        return session

    @staticmethod
    def _session_permissions(role, permissions):
        """
        Return the permissions the session of a mock request is opened with

        :param role: The role the request is performed with
        :param permissions: The permissions a test scopes the session to
        """
        if permissions:
            for p in user_permissions:
                if p not in permissions:
                    permissions[p] = user_permissions[p]

        ret = copy.deepcopy(user_permissions)

        # An administrator is provisioned with the whole set of
        # administrative permissions, exactly as the wizard does for the
        # first administrator of a tenant; a test that needs a scoped
        # administrator overrides them through the permissions argument.
        if role == 'admin':
            for p in models.admin_permissions:
                ret[p] = True

        if permissions:
            ret.update(permissions)

        return ret

    @staticmethod
    def _dpop_session_id(session, headers):
        """
        Return the session the DPoP proof of a mock request is bound to
        """
        if session is not None:
            return session.id

        raw_sid = headers.get(b'x-session', headers.get('x-session'))
        if raw_sid is None:
            return None

        return raw_sid.decode() if isinstance(raw_sid, bytes) else raw_sid

    @staticmethod
    def _decorate_once(handler_cls):
        """
        Decorate a handler class with the same guard attribute as the production
        decoration path (APIResourceWrapper) so that registry handlers are not
        decorated twice; double decoration would run check_dpop twice and reject
        the second pass as a jti replay.
        """
        if '_decorated' in vars(handler_cls):
            return

        handler_cls._decorated = True
        for method in ['get', 'post', 'put', 'delete']:
            if getattr(handler_cls, method, None) is not None:
                decorators.decorate_method(handler_cls, method)

    def request(self, body='', uri=b'https://globaleaks.org/', tid=1,
                user_id=None, role=None, multilang=False, headers=None, token=False, permissions=None, properties=None,
                client_addr=b'127.0.0.1',
                handler_cls=None, attachment=None,
                args=None, kwargs=None):
        """
        Constructs a handler for preforming mock requests using the bag of params described below.
        """
        if headers is None:
            headers = {}

        if args is None:
            args = {}

        if kwargs is None:
            kwargs = {}

        if user_id is None:
            user_id = self._dummy_user_id(role)

        session = None
        if role is not None:
            session = self._new_session(tid, user_id, role, permissions, properties)
            headers[b'x-session'] = session.id

        # during unit tests a token is always provided to any handler
        headers[b'x-token'] = get_token()

        # Attach a valid DPoP proof (RFC 9449) bound to the session the request
        # carries (created above for a role, or referenced via a manually passed
        # X-Session header) so that the strict per-request enforcement is
        # satisfied. Session-binding handlers (login, submission) consume a proof
        # without a session.
        dpop_session_id = self._dpop_session_id(session, headers)

        if handler_cls is None:
            handler_cls = self._handler

        request = forge_request(uri=uri,
                                headers=headers,
                                args=args,
                                body=body,
                                client_addr=client_addr,
                                method=b'GET',
                                tid=tid)

        # Attach the proof after forging the request so the htu is derived from
        # the same request path the backend reconstructs.
        request.headers[b'dpop'] = make_dpop_proof('GET', dpop_htu(request), session_id=dpop_session_id)

        api.APIResourceWrapper()

        self._decorate_once(handler_cls)

        handler = handler_cls(self.state, request, **kwargs)

        if multilang:
            request.language = None

        if handler.upload_handler:
            handler.uploaded_file = attachment if attachment else self.get_dummy_attachment()

        return handler

    def get_dummy_request(self):
        request = self._test_desc['model']().dict('en')
        if isinstance(self._test_desc['model'](), models.User):
            request['roles'] = [request['role']]
            request['profile'] = {}
        elif isinstance(self._test_desc['model'](), models.UserProfile):
            request['role'] = 'admin'
            request['roles'] = ['admin', 'recipient']
            request['contexts'] = []
            request['permissions'] = {}
            for p in user_permissions:
                request['permissions'][p] = False


        return request


class TestCollectionHandler(TestHandler):
    @inlineCallbacks
    def setUp(self):
        yield TestHandler.setUp(self)
        yield self.fill_data()

    @inlineCallbacks
    def fill_data(self):
        # fill_data/create_admin
        self.dummy_admin = yield create_user(1, None, self.dummy_admin, 'en')

    @inlineCallbacks
    def test_get(self):
        data = self.get_dummy_request()

        for k, v in self._test_desc['data'].items():
            data[k] = v

        yield self._test_desc['create'](1, self.session, data, 'en')

        handler = self.request(role='admin')

        if hasattr(handler, 'get'):
            yield handler.get()

    @inlineCallbacks
    def test_post(self):
        data = self.get_dummy_request()

        for k, v in self._test_desc['data'].items():
            data[k] = v

        handler = self.request(data, role='admin')

        if hasattr(handler, 'post'):
            data = yield handler.post()

            for k, v in self._test_desc['data'].items():
                if k not in ['send_activation_link']:
                    self.assertEqual(data[k], v)


class TestInstanceHandler(TestHandler):
    @inlineCallbacks
    def setUp(self):
        yield TestHandler.setUp(self)
        yield self.fill_data()

    @inlineCallbacks
    def fill_data(self):
        # fill_data/create_admin
        self.dummy_admin = yield create_user(1, None, self.dummy_admin, 'en')

    @inlineCallbacks
    def test_get(self):
        data = self.get_dummy_request()

        for k, v in self._test_desc['data'].items():
            data[k] = v

        data = yield self._test_desc['create'](1, self.session, data, 'en')

        handler = self.request(data, role='admin')

        if hasattr(handler, 'get'):
            yield handler.get(data['id'])

    @inlineCallbacks
    def test_put(self):
        data = self.get_dummy_request()

        data = yield self._test_desc['create'](1, self.session, data, 'en')

        for k, v in self._test_desc['data'].items():
            data[k] = v

        handler = self.request(data, role='admin')

        if hasattr(handler, 'put'):
            data = yield handler.put(data['id'])

            for k, v in self._test_desc['data'].items():
                if k not in ['send_activation_link']:
                    self.assertEqual(data[k], v)

    @inlineCallbacks
    def test_delete(self):
        data = self.get_dummy_request()

        data = yield self._test_desc['create'](1, self.session, data, 'en')

        handler = self.request(None, role='admin')

        if hasattr(handler, 'delete'):
            yield handler.delete(data['id'])


class TestHandlerWithPopulatedDB(TestHandler):
    def setUp(self):
        return TestGLWithPopulatedDB.setUp(self)
