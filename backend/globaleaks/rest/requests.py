#   Requests
#   ********
#
# This file contains the specification of all the requests that can be made by a
# GLClient to a GLBackend.
# These specifications may be used with rest.validateMessage() inside each of the API
# handler in order to verify if the request is correct.

import copy

from globaleaks import models
from globaleaks.models.config_desc import ConfigL10NFilters

alphanumeric_str_regexp = r'^[^<>\/.{}\[\]]*$'
phone_regexp = r'^[+]?[0-9]*$'
key_regexp = r'^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$|^[a-z_]{0,100}$'
key_regexp_or_empty = r'^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$|^[a-z_]{0,100}$|^$'
uuid_regexp = r'^([a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12})$'
uuid_regexp_or_empty = r'^([a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12})$|^$'
user_role_regexp = r'^(admin|analyst|auditor|custodian|receiver|transmitter)$'
default_user_profile_regexp = r'^(admin|analyst|custodian|recipient)$|^([a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12})$|^$'
profile_regexp = r'^default$|^([a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12})$'
email_regexp = r'^(([\w+-\.]){0,100}[\w]{1,100}@([\w+-\.]){0,100}[\w]{2,})$'
email_regexp_or_empty = r'^(([\w+-\.]){0,100}[\w]{1,100}@([\w+-\.]){0,100}[\w]{2,})$|^$'
hostname_regexp = r'^[0-9a-z\-\.]+$'
hostname_regexp_or_empty = r'^[0-9a-z\-\.]+$|^$'
subdomain_regexp = r'^[0-9a-z\-]+$'
subdomain_regexp_or_empty = r'^[0-9a-z\-]+$|^$'
# The OIDC issuer is reflected into the Content-Security-Policy header and used
# to build outbound requests: it must be a bare http(s) origin (+ optional
# path) with no characters that could break out of the header directive or the
# URL (no ';', whitespace, quotes, userinfo, query or fragment).
idp_issuer_regexp = r'^https?://[0-9a-zA-Z\-.]+(:[0-9]{1,5})?(/[0-9a-zA-Z\-._~%/]*)?$|^$'
url_regexp = r'^https?:\/\/([0-9a-z\-]+)\.([^\n])*$'
url_regexp_or_empty = r'^https?:\/\/([0-9a-z\-]+)\.([^\n])*$|^$'
tip_operation_regexp = r'^(postpone|set)$'
sha256_hex_regexp = r'^[a-f0-9]{64}$'
short_text_regexp = r'^.{1,255}$'
short_text_regexp_or_empty = r'^.{0,255}$'
languages_list_regexp = r'^([a-zA-Z-]+)?(,\s*[a-zA-Z-]+)*$'
homepage_regexp = r'^/(submission|signup)?$'
# Which of the support requests received by a site the root tenant handles
support_escalation_regexp = r'^(none|admins|all)$'
whistleblowing_destination_regexp = r'^/(submission|login)$'
support_status_regexp = r'^(new|opened|closed)$'
# The brand color of a site, from which the palette of the interface is computed
hex_color_regexp = r'^#[0-9A-Fa-f]{6}$'

field_instance_regexp = (r'^('
                         'instance|'
                         'reference|'
                         'template)$')

field_type_regexp = (r'^('
                     'inputbox|'
                     'textarea|'
                     'selectbox|'
                     'multichoice|'
                     'checkbox|'
                     'tos|'
                     'fileupload|'
                     'date|'
                     'daterange|'
                     'voice|'
                     'fieldgroup)$')

field_attr_type_regexp = (r'^('
                          'int|'
                          'bool|'
                          'unicode|'
                          'localized)$')

identityaccessreply_regexp = (r'^('
                              'pending|'
                              'authorized|'
                              'denied)$')


def get_multilang_request_format(request_format, localized_strings):
    ret = copy.deepcopy(request_format)

    for ls in localized_strings:
        ret[ls] = dict

    return ret


DateType = r'(.*)'

# ContentType = r'(application|audio|text|video|image)'
# via stackoverflow:
# /^(application|audio|example|image|message|model|multipart|text|video)\/[a-zA-Z0-9]+([+.-][a-zA-z0-9]+)*$/
ContentType = r'(.*)'

AdminTenantDesc = {
    'name': str,
    'active': bool,
    'subdomain': subdomain_regexp_or_empty,
    'profile': profile_regexp,
}

AdminExchangeConfigDesc = {
    'questionnaire': key_regexp_or_empty,
    'request_questionnaire': key_regexp_or_empty
}

AdminExchangeDesc = {
    'type': str,
    'source': uuid_regexp,
    'target': uuid_regexp,
    'channel': uuid_regexp_or_empty,
    'channel_name': str,
    'questionnaire': key_regexp_or_empty,
    'request_questionnaire': key_regexp_or_empty
}

AdminTenantDeleteDesc = {
    'total_reports': int,
    'open_reports': int,
    'last_update': DateType
}

FileDesc = {
    'name': str,
    'description': str,
    'size': int,
    'type': ContentType,
    'date': DateType,
    'visibility': str
}


AuthDesc = {
    'tid': int,
    'username': str,
    'password': str,
    'authcode': str
}

ReceiptAuthDesc = {
    'receipt': str
}

TokenAuthDesc = {
    'authtoken': str
}

TokenAnswerDesc = {
    'answer': int
}

SubmissionDesc = {
    'context_id': uuid_regexp,
    'receivers': [uuid_regexp],
    'identity_provided': bool,
    'answers': dict,
    'receipt': str
}

AdminUserProfileDesc = {
    'name': str,
    'role': user_role_regexp,
    'roles': [user_role_regexp],
    'permissions': dict,
}

AdminUserDesc = {
    'username': str,
    'name': str,
    'description': str,
    'public_name': str,
    'role': user_role_regexp,
    'password_change_needed': bool,
    'enabled': bool,
    'mail_address': email_regexp,
    'pgp_key_remove': bool,
    'pgp_key_fingerprint': str,
    'pgp_key_expiration': str,
    'pgp_key_public': str,
    'language': str,
    'notification': bool,
    'forcefully_selected': bool,
    'profile_id': str,
    'profile': dict,
    'send_activation_link': bool
}

AdminUserCloneDesc = {
    'user_id': uuid_regexp,
    'username': str,
    'name': str,
    'mail_address': email_regexp,
    'send_activation_link': bool,
    'reports': bool
}

AdminUserDeleteDesc = {
    'total_reports': int,
    'exclusive_reports': int,
    'last_update': DateType
}

UserUserDesc = {
    'username': str,
    'name': str,
    'description': str,
    'public_name': str,
    'role': user_role_regexp,
    'password_change_needed': bool,
    'mail_address': email_regexp,
    'pgp_key_remove': bool,
    'pgp_key_fingerprint': str,
    'pgp_key_expiration': str,
    'pgp_key_public': str,
    'language': str,
    'profile': dict,
    'notification': bool
}

CommentDesc = {
    'content': str,
    'visibility': str
}

ExchangeReportDesc = {
    'target_tid': int,
    'exchange_id': uuid_regexp_or_empty,
    'answers': dict
}

InsertedReportDesc = {
    'context_id': uuid_regexp,
    'answers': dict,
    'receipt': str
}

OpsDesc = {
    'operation': str,
    'args': dict,
}

TipOpsDesc = {
    'operation': tip_operation_regexp,
    'args': dict
}

AdditionalQuestionnaireAnswers = {
    'cmd': str,
    'answers': dict
}

WhisleblowerIdentityAnswers = {
    'identity_field_id': uuid_regexp,
    'identity_field_answers': dict
}

AdminNodeDesc = {
    'name': str,
    'description': str,
    'presentation': str,
    'footer': str,
    'footer_privacy_policy': str,
    'footer_whistleblowing_policy': str,
    'disclaimer_text': str,
    'rootdomain': hostname_regexp_or_empty,
    'homepage': homepage_regexp,
    'whistleblowing_question': str,
    'whistleblowing_button': str,
    'whistleblowing_destination': whistleblowing_destination_regexp,
    'enable_receipt_login': bool,
    'languages_enabled': [str],
    'languages_supported': list,
    'default_language': str,
    'default_questionnaire': str,
    'maximum_filesize': int,
    'allow_indexing': bool,
    'disable_privacy_badge': bool,
    'disable_submissions': bool,
    'simplified_login': bool,
    'support_escalation': support_escalation_regexp,
    'enable_scoring_system': bool,
    'enable_signup': bool,
    'onionservice_enable': bool,
    'default_tip_timetolive': int,
    'demo': bool,
    'signup_invite_only': bool,
    'signup_auto_authorize': bool,
    'signup_demo': bool,
    'signup_profile': profile_regexp,
    'signup_request_location': bool,
    'signup_request_phone': bool,
    'signup_request_tax_code': bool,
    'signup_request_vat_code': bool,
    'signup_request_subdomain': bool,
    'signup_tos1_enable': bool,
    'signup_tos1_title': str,
    'signup_tos1_text': str,
    'signup_tos1_checkbox_label': str,
    'signup_tos2_enable': bool,
    'signup_tos2_title': str,
    'signup_tos2_text': str,
    'signup_tos2_checkbox_label': str,
    'enable_custom_privacy_badge': bool,
    'custom_privacy_badge_text': str,
    'header_title_homepage': str,
    'contexts_clarification': str,
    'show_contexts_in_alphabetical_order': bool,
    'threshold_free_disk_megabytes_high': int,
    'threshold_free_disk_megabytes_low': int,
    'threshold_free_disk_percentage_high': int,
    'threshold_free_disk_percentage_low': int,
    'password_change_period': int,
    'unread_reminder_time': int,
    'enable_admin_exception_notification': bool,
    'enable_developers_exception_notification': bool,
    'log_level': str,
    'log_accesses_of_internal_users': bool,
    'two_factor': bool,
    'adminonly': bool,
    'custom_support_url': url_regexp_or_empty,
    'pgp': bool,
    'primary_color': hex_color_regexp,
    'user_privacy_policy_text': str,
    'user_privacy_policy_url': str,
    'backup_enabled': bool,
    'backup_time': str,
    'backup_period': int,
    'backup_retention': int,
    'idp': bool,
    'idp_issuer': idp_issuer_regexp,
    'default_user_profile': default_user_profile_regexp,
    'idp_client_id': str,
    'idp_provisioning': bool,
    'antivirus_enabled': bool,
    'antivirus_clamd_ip': str,
    'antivirus_clamd_port': int,
}

AdminNetworkDesc = {
    'onionservice_enable': bool,
    'https_admin': bool,
    'https_analyst': bool,
    'https_custodian': bool,
    'https_whistleblower': bool,
    'https_receiver': bool,
    'https_transmitter': bool,
    'reachable_via_web': bool,
    'anonymize_outgoing_connections': bool,
    'ip_filter_admin_enable': bool,
    'ip_filter_admin': str,
    'ip_filter_analyst_enable': bool,
    'ip_filter_analyst': str,
    'ip_filter_custodian_enable': bool,
    'ip_filter_custodian': str,
    'ip_filter_receiver_enable': bool,
    'ip_filter_receiver': str,
    'ip_filter_transmitter_enable': bool,
    'ip_filter_transmitter': str
}

AdminNotificationSettingsDesc = {
    'enable_admin_notification_emails': bool,
    'enable_analyst_notification_emails': bool,
    'enable_custodian_notification_emails': bool,
    'enable_receiver_notification_emails': bool,
    'tip_expiration_threshold': int
}

AdminNotificationTemplatesDesc = {k: str for k in ConfigL10NFilters['notification']}

# An empty password leaves the one the server holds, and no authentication drops it: the password
# is written and never read back
AdminSMTPDesc = {
    'server': str,
    'port': int,
    'security': str,  # 'TLS' or 'SSL' only
    'authentication': bool,
    'username': str,
    'password': str,
    'source_email': email_regexp,
    'enabled': bool
}

AdminSMTP2Desc = dict(AdminSMTPDesc, template_types=[str])

AdminFieldOptionDesc = {
    'id': uuid_regexp_or_empty,
    'label': str,
    'hint1': str,
    'hint2': str,
    'block_submission': bool,
    'order': int,
    'score_type': str,
    'score_points': int,
    'trigger_receiver': list
}

AdminFieldOptionDescRaw = get_multilang_request_format(AdminFieldOptionDesc, models.FieldOption.localized_keys)

AdminFieldAttrDesc = {
    'id': uuid_regexp_or_empty,
    'name': str,
    'type': field_attr_type_regexp,
    'value': list
}

AdminFieldAttrDescRaw = get_multilang_request_format(AdminFieldAttrDesc, models.FieldAttr.localized_keys)

AdminFieldDesc = {
    'id': key_regexp_or_empty,
    'instance': field_instance_regexp,
    'template_id': key_regexp_or_empty,
    'template_override_id': key_regexp_or_empty,
    'step_id': uuid_regexp_or_empty,
    'fieldgroup_id': key_regexp_or_empty,
    'label': str,
    'description': str,
    'hint': str,
    'placeholder': str,
    'multi_entry': bool,
    'x': int,
    'y': int,
    'width': int,
    'required': bool,
    'statistical': bool,
    'type': field_type_regexp,
    'attrs': dict,
    'options': [AdminFieldOptionDesc],
    'children': list,
    'triggered_by_options': list
}

AdminFieldDescRaw = get_multilang_request_format(AdminFieldDesc, models.Field.localized_keys)
AdminFieldDescRaw['options'] = [AdminFieldOptionDescRaw]
# AdminFieldDescRaw['attrs']; FIXME: we still miss a way for validating a hierarchy where
#                                    we have a variable dictionary like the attrs dictionary.

AdminStepDesc = {
    'id': uuid_regexp_or_empty,
    'label': str,
    'description': str,
    'children': [AdminFieldDesc],
    'questionnaire_id': key_regexp_or_empty,
    'order': int,
    'triggered_by_options': list
}

AdminStepDescRaw = get_multilang_request_format(AdminStepDesc, models.Step.localized_keys)
AdminStepDescRaw['children'] = [AdminFieldDescRaw]

AdminQuestionnaireDesc = {
    'id': key_regexp_or_empty,
    'name': str,
    'steps': list
}

AdminQuestionnaireDescRaw = get_multilang_request_format(AdminQuestionnaireDesc, models.Questionnaire.localized_keys)
AdminQuestionnaireDescRaw['steps'] = list

AdminContextDesc = {
    'id': uuid_regexp_or_empty,
    'name': str,
    'profiles': [uuid_regexp],
    'slug': str,
    'hidden': bool,
    'description': str,
    'maximum_selectable_receivers': int,
    'tip_timetolive': int,
    'tip_reminder': int,
    'receivers': [uuid_regexp],
    'select_all_receivers': bool,
    'allow_recipients_selection': bool,
    'score_threshold_medium': int,
    'score_threshold_high': int,
    'order': int,
    'show_steps_navigation_interface': bool,
    'show_receivers_in_alphabetical_order': bool,
    'internally_available': bool,
    'provide_access_code': bool,
    'questionnaire_id': key_regexp_or_empty,
    'additional_questionnaires': [key_regexp],
    'additional_questionnaire_id': key_regexp_or_empty
}

AdminTLSCertFilesConfigDesc = {
    'key': str,
    'chain': str,
    'cert': str,
}

AdminTLSCfgFileResourceDesc = {
    'name': str,
    'content': str,
}

AdminCSRDesc = {
    'country': r'^[A-Za-z]{2}$|^$',
    'province': short_text_regexp_or_empty,
    'city': short_text_regexp_or_empty,
    'company': short_text_regexp_or_empty,
    'email': email_regexp_or_empty
}

AdminRedirectDesc = {
    'path1': str,
    'path2': str
}

NodeDesc = {
    'adminonly': bool,
    'contexts_clarification': str,
    'custom_privacy_badge_text': str,
    'default_language': str,
    'default_questionnaire': str,
    'disable_privacy_badge': bool,
    'disable_submissions': bool,
    'disclaimer_text': str,
    'enable_custom_privacy_badge': bool,
    'enable_scoring_system': bool,
    'enable_signup': bool,
    'footer': str,
    'footer_privacy_policy': str,
    'footer_whistleblowing_policy': str,
    'header_title_homepage': str,
    'https_whistleblower': bool,
    'languages_enabled': [str],
    'languages_supported': list,
    'maximum_filesize': int,
    'name': str,
    'presentation': str,
    'primary_color': hex_color_regexp,
    'rootdomain': hostname_regexp_or_empty,
    'show_contexts_in_alphabetical_order': bool,
    'signup_tos1_checkbox_label': str,
    'signup_tos1_enable': bool,
    'signup_tos1_text': str,
    'signup_tos1_title': str,
    'signup_tos2_checkbox_label': str,
    'signup_tos2_enable': bool,
    'signup_tos2_text': str,
    'signup_tos2_title': str,
    'simplified_login': bool,
    'start_time': DateType,
    'support': bool,
    'whistleblowing_button': str,
    'whistleblowing_destination': str,
    'enable_receipt_login': bool,
    'whistleblowing_question': str,
    'user_privacy_policy_text': str,
    'user_privacy_policy_url': str
}

ReceiverIdentityAccessRequestDesc = {
    'request_motivation': str
}

CustodianIdentityAccessRequestDesc = {
    'reply': identityaccessreply_regexp,
    'reply_motivation': str
}

ReceiverDesc = {
    'name': str,
    'description': str,
    'id': uuid_regexp,
}

ContextDesc = {
    'id': uuid_regexp,
    'name': str,
    'slug': str,
    'hidden': bool,
    'description': str,
    'order': int,
    'receivers': [uuid_regexp],
    'select_all_receivers': bool,
    'tip_timetolive': int,
    'tip_reminder': int,
    'allow_recipients_selection': bool,
    'maximum_selectable_receivers': int,
    'show_receivers_in_alphabetical_order': bool,
    'picture': bool
}

ContextCollectionDesc = [ContextDesc]

PublicResourcesDesc = {
    'node': NodeDesc,
    'contexts': [ContextDesc],
    'receivers': [ReceiverDesc]
}

InternalTipDesc = {
    'id': uuid_regexp,
    'new': bool,
    'context_id': uuid_regexp,
    'wb_steps': list,
    'receivers': [uuid_regexp],
    'files': [uuid_regexp],
    'creation_date': DateType,
    'expiration_date': DateType,
    'identity_provided': bool
}

WizardDesc = {
    'node_language': str,
    'node_name': str,
    'admin_username': str,
    'admin_name': str,
    'admin_password': str,
    'admin_mail_address': email_regexp_or_empty,
    'admin_escrow': bool,
    'receiver_username': str,
    'receiver_name': str,
    'receiver_password': str,
    'receiver_mail_address': email_regexp_or_empty,
    'profile': r'^(default)$',
    'skip_admin_account_creation': bool,
    'skip_recipient_account_creation': bool,
    'enable_developers_exception_notification': bool
}

SignupDesc = {
    'subdomain': subdomain_regexp_or_empty,
    'name': alphanumeric_str_regexp,
    'surname': alphanumeric_str_regexp,
    'role': alphanumeric_str_regexp,
    'email': email_regexp,
    'organization_name': str,
    'organization_email': email_regexp_or_empty,
    'organization_location': str,
    # The phone number of the organization; the users are not asked for theirs
    'phone': phone_regexp,
    'organization_tax_code': alphanumeric_str_regexp,
    'organization_vat_code': alphanumeric_str_regexp,
    'tos1': bool,
    'tos2': bool
}

SignupSubdomainDesc = {
    'subdomain': subdomain_regexp
}

TenantInviteDesc = {
    'organization_name': str,
    'email': email_regexp,
    'mail_template': str
}

TenantInviteUpdateDesc = {
    'action': r'^(accept|deny)$'
}

TenantInviteAcceptanceDesc = {
    'name': alphanumeric_str_regexp,
    'surname': alphanumeric_str_regexp,
    'role': alphanumeric_str_regexp,
    'email': email_regexp,
    'phone': phone_regexp,
    'tos1': bool,
    'tos2': bool
}

SupportDesc = {
    'mail_address': email_regexp,
    'text': str
}

AuthenticatedSupportDesc = {
    'text': str
}

AdminSupportRequestDesc = {
    'status': support_status_regexp,
}

SupportMessageDesc = {
    'content': str
}

PasswordReset1Desc = {
    'username': str
}

PasswordReset2Desc = {
    'reset_token': sha256_hex_regexp,
    'recovery_key': str,
    'auth_code': str
}

# The variables of the first settings tab (General settings), the only ones a
# non administrator holding can_manage_settings is entitled to configure. This
# is the single source of truth for that set: it defines what such a user can
# write (SiteSettingsDesc) and mirrors the fields presented by the first tab, so
# that everything the tab shows is actually saved and nothing beyond it is.
SITE_SETTINGS_FIELDS = [
    'name',
    'description',
    'header_title_homepage',
    'presentation',
    'whistleblowing_question',
    'whistleblowing_button',
    'whistleblowing_destination',
    'disclaimer_text',
    'footer',
    'footer_privacy_policy',
    'footer_whistleblowing_policy',
]

SiteSettingsDesc = {field: str for field in SITE_SETTINGS_FIELDS}

QuestionnaireDuplicationDesc = {
    'questionnaire_id': str,
    'new_name': str
}

SubmissionStatusDesc = {
    'label': str,
    'order': int
}

SubmissionSubStatusDesc = {
    'label': str,
    'order': int,
    'tip_timetolive': int
}

SessionUpdateDesc = {
    'token': str
}

AdminStatisticalTemplateDesc = {
    'label': str,
    'data': dict
}

AdminStatisticalReportDesc = {
    'label': str,
    'template_id': key_regexp_or_empty,
    'data': dict
}
