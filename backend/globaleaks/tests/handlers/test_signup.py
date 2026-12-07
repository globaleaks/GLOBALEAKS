from twisted.internet.defer import inlineCallbacks, returnValue
from globaleaks import models
from globaleaks.handlers import signup
from globaleaks.handlers.admin import tenant
from globaleaks.handlers.admin.invite import create_invite, update_invite
from globaleaks.models.config import ConfigFactory, db_set_config_variable
from globaleaks.orm import transact, tw
from globaleaks.rest import errors
from globaleaks.sessions import Session
from globaleaks.tests import helpers
from globaleaks.tests.handlers.admin.test_tenant import db_compose_profile, \
                                                       get_dummy_tenant_desc


@transact
def get_registration_id(session):
    """
    Return the registration awaiting the authorization of an administrator
    """
    return session.query(models.Subscriber).one().id


@transact
def get_invitation(session):
    subscriber = session.query(models.Subscriber).one()

    return {
        'organization_name': subscriber.organization_name,
        'organization_email': subscriber.organization_email
    }


@transact
def get_mail_addresses(session, subject):
    return sorted(mail.address for mail in session.query(models.Mail)
                                                  .filter(models.Mail.subject == subject))


@transact
def get_mail_bodies(session, subject):
    return [mail.body for mail in session.query(models.Mail)
                                         .filter(models.Mail.subject == subject)]


@transact
def get_mails(session, subject):
    return [{'address': mail.address, 'body': mail.body}
            for mail in session.query(models.Mail)
                               .filter(models.Mail.subject == subject)]


@transact
def get_provisioned_user(session):
    subscriber = session.query(models.Subscriber).first()
    tenant = session.query(models.Tenant).filter(models.Tenant.id == subscriber.tid).one()
    user = session.query(models.User).filter(models.User.tid == subscriber.tid).one_or_none()

    return {
        'tenant_active': tenant.active,
        'role': user.role if user else '',
        'username': user.username if user else '',
        'salt': user.salt if user else '',
        'hash': user.hash if user else '',
        'password_change_needed': user.password_change_needed if user else None
    }


@transact
def get_subscriber(session):
    subscriber = session.query(models.Subscriber).first()

    return {
        'subdomain': subscriber.subdomain,
        'name': subscriber.name,
        'surname': subscriber.surname,
        'email': subscriber.email,
        'phone': subscriber.phone,
        'organization_name': subscriber.organization_name,
        'organization_email': subscriber.organization_email,
        'organization_location': subscriber.organization_location
    }


class TestSignup(helpers.TestHandler):
    _handler = signup.Signup

    def test_post_with_signup_disabled(self):
        handler = self.request(self.dummy_signup)
        return self.assertFailure(handler.post(), errors.ForbiddenOperation)

    @inlineCallbacks
    def test_post_with_signup_enabled(self):
        yield tw(db_set_config_variable, 1, 'enable_signup', True)

        handler = self.request(self.dummy_signup)
        yield handler.post()

    @inlineCallbacks
    def test_post_rejects_existing_tenant_subdomain(self):
        yield tw(db_set_config_variable, 1, 'enable_signup', True)

        # An administrator-created tenant already owns the requested subdomain
        yield tenant.create({'active': True, 'profile': 'default',
                             'name': 'victim', 'subdomain': self.dummy_signup['subdomain']})

        # A public signup must not be able to hijack the same subdomain
        handler = self.request(self.dummy_signup)
        yield self.assertFailure(handler.post(), errors.ForbiddenOperation)


class TestSignupSubdomainCheck(helpers.TestHandler):
    _handler = signup.SignupSubdomainCheck

    @inlineCallbacks
    def _enable_signup(self):
        yield tw(db_set_config_variable, 1, 'enable_signup', True)
        yield tw(db_set_config_variable, 1, 'signup_request_subdomain', True)

    def test_post_with_signup_disabled(self):
        handler = self.request({'subdomain': 'anac'})
        return self.assertFailure(handler.post(), errors.ForbiddenOperation)

    @inlineCallbacks
    def test_post_with_subdomain_not_requested(self):
        yield tw(db_set_config_variable, 1, 'enable_signup', True)
        yield tw(db_set_config_variable, 1, 'signup_request_subdomain', False)

        handler = self.request({'subdomain': 'anac'})
        yield self.assertFailure(handler.post(), errors.ForbiddenOperation)

    @inlineCallbacks
    def test_post_available(self):
        yield self._enable_signup()

        handler = self.request({'subdomain': 'anac'})
        response = yield handler.post()
        self.assertTrue(response['available'])

    @inlineCallbacks
    def test_post_used_by_existing_tenant(self):
        yield self._enable_signup()

        yield tenant.create({'active': True, 'profile': 'default',
                             'name': 'existing', 'subdomain': 'anac'})

        handler = self.request({'subdomain': 'anac'})
        response = yield handler.post()
        self.assertFalse(response['available'])

    @inlineCallbacks
    def test_post_used_by_root_hostname(self):
        yield self._enable_signup()
        yield tw(db_set_config_variable, 1, 'rootdomain', 'example.org')
        yield tw(db_set_config_variable, 1, 'hostname', 'www.example.org')

        handler = self.request({'subdomain': 'www'})
        response = yield handler.post()
        self.assertFalse(response['available'])

    @inlineCallbacks
    def test_post_with_pending_registration(self):
        yield self._enable_signup()
        yield tw(db_set_config_variable, 1, 'signup_auto_authorize', False)

        yield self.request(dict(self.dummy_signup), handler_cls=signup.Signup).post()

        handler = self.request({'subdomain': self.dummy_signup['subdomain']})
        response = yield handler.post()
        self.assertTrue(response['available'])

    @inlineCallbacks
    def test_post_used_by_activated_registration(self):
        yield self._enable_signup()
        yield tw(db_set_config_variable, 1, 'signup_auto_authorize', True)

        yield self.request(dict(self.dummy_signup), handler_cls=signup.Signup).post()

        handler = self.request({'subdomain': self.dummy_signup['subdomain']})
        response = yield handler.post()
        self.assertFalse(response['available'])


class TestSignupWithInvitation(helpers.TestHandler):
    _handler = signup.Signup

    def admin_session(self):
        """
        Session of the administrator issuing the invitation, that the audit log
        """
        return Session(1, self.dummy_admin['id'], 1, 'admin', 'admin', '')

    @inlineCallbacks
    def _invite(self):
        yield tw(db_set_config_variable, 1, 'enable_signup', True)
        yield tw(db_set_config_variable, 1, 'signup_invite_only', True)

        created = yield create_invite(1, self.admin_session(),
                                      {'organization_name': 'Autorità Nazionale Anticorruzione',
                                       'email': 'protocollo@anticorruzione.it'}, 'en')

        invitation = yield get_invitation()
        invitation['token'] = created['token']

        returnValue(invitation)


class TestSignupActivation(helpers.TestHandlerWithPopulatedDB):
    _handler = signup.SignupActivation

    def test_get_with_signup_disabled(self):
        handler = self.request(self.dummy_signup)
        return self.assertFailure(handler.post('valid_or_invalid'), errors.ForbiddenOperation)


    @inlineCallbacks
    def test_invalid_signup_with_invalid_activation_token(self):
        yield tw(db_set_config_variable, 1, 'enable_signup', True)

        handler = self.request(self.dummy_signup)
        r = yield handler.post('invalid')

        self.assertTrue(not r)


@transact
def db_profile_uuid(session, tid):
    return ConfigFactory(session, tid).get_val('uuid')


@transact
def db_provisioned_site(session, subdomain):
    """
    Return what a registration made of the site it created: the channels the
    site holds, the account it provisions, the user profile that names it and
    the channels that account receives on
    """
    subscriber = session.query(models.Subscriber) \
                        .filter(models.Subscriber.subdomain == subdomain).one()

    contexts = session.query(models.Context) \
                      .filter(models.Context.tid == subscriber.tid).all()

    user = session.query(models.User) \
                  .filter(models.User.tid == subscriber.tid).one()

    profile = session.query(models.UserProfile) \
                     .filter(models.UserProfile.id == user.profile_id).one_or_none()

    received = [rc.context_id for rc in session.query(models.ReceiverContext)
                                               .filter(models.ReceiverContext.receiver_id == user.id)]

    return {
        'tid': subscriber.tid,
        'channels': {context.id: context.name for context in contexts},
        'role': user.role,
        'profile_name': profile.name if profile is not None else None,
        'received': received
    }


class TestSignupFromAProfile(helpers.TestHandlerWithPopulatedDB):
    """
    A registration completed builds a site made as the profile the platform
    assigns to the registrations: the channels of the profile are on it, and
    the account it provisions carries the user profile that profile elects by
    default, receiving on the channel that profile names.
    """
    _handler = signup.Signup

    @inlineCallbacks
    def setUp(self):
        yield helpers.TestHandlerWithPopulatedDB.setUp(self)

        profile = yield tenant.create(get_dummy_tenant_desc('signup-profile'),
                                      is_profile=True)
        self.profile_tid = profile['id']
        self.composed = yield db_compose_profile(self.profile_tid)

        # the profile elects the user profile assigned to the accounts of the
        # sites made from it, and the platform assigns the profile itself to
        # the sites the registrations create
        yield tw(db_set_config_variable, self.profile_tid,
                 'default_user_profile', self.composed['profile_id'])

        uuid = yield db_profile_uuid(self.profile_tid)
        yield tw(db_set_config_variable, 1, 'signup_profile', uuid)

        yield tw(db_set_config_variable, 1, 'enable_signup', True)
        yield tw(db_set_config_variable, 1, 'signup_auto_authorize', False)

    def admin_session(self):
        return Session(1, self.dummy_admin['id'], 1, 'admin', 'admin', '')

    @inlineCallbacks
    def _complete_signup(self):
        self._handler = signup.Signup
        yield self.request(self.dummy_signup).post()

        # The registration is authorized where it is listed, as the interface
        # does it: the activation token never leaves the database
        registration = yield get_registration_id()
        yield update_invite(1, self.admin_session(), registration, {'action': 'accept'}, 'en')

    @inlineCallbacks
    def test_the_site_created_is_made_as_the_profile(self):
        yield self._complete_signup()

        provisioned = yield db_provisioned_site(self.dummy_signup['subdomain'])

        self.assertIn('Channel of the profile',
                      [name.get('en') for name in provisioned['channels'].values()])

    @inlineCallbacks
    def test_the_account_provisioned_carries_the_profile_of_the_profile(self):
        yield self._complete_signup()

        provisioned = yield db_provisioned_site(self.dummy_signup['subdomain'])

        self.assertEqual(provisioned['role'], 'receiver')
        self.assertEqual(provisioned['profile_name'], 'Recipients of the profile')

    @inlineCallbacks
    def test_the_account_provisioned_receives_on_the_channel_of_the_profile(self):
        yield self._complete_signup()

        provisioned = yield db_provisioned_site(self.dummy_signup['subdomain'])

        named = [context_id for context_id, name in provisioned['channels'].items()
                 if name.get('en') == 'Channel of the profile']

        self.assertTrue(named)
        for context_id in named:
            self.assertIn(context_id, provisioned['received'])
