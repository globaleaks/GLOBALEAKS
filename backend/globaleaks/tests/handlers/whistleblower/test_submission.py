from types import SimpleNamespace

from nacl.encoding import Base64Encoder
from nacl.public import PrivateKey
from twisted.internet.defer import inlineCallbacks
from twisted.trial import unittest

from globaleaks import models
from globaleaks.handlers import auth
from globaleaks.handlers.whistleblower import submission, wbtip
from globaleaks.jobs import delivery
from globaleaks.orm import transact
from globaleaks.rest import errors
from globaleaks.models.config import db_set_config_variable
from globaleaks.tests import helpers
from globaleaks.transactions import db_escrow_key
from globaleaks.utils.crypto import GCE


@transact
def inject_legacy_receipt_report(session, context_id):
    itip = models.InternalTip()
    itip.tid = 1
    itip.context_id = context_id
    itip.progressive = 9999
    _, itip.receipt_hash = GCE.calculate_key_and_hash('1234123412341234', helpers.VALID_SALT)
    session.add(itip)
    session.flush()
    return itip.id


@transact
def get_escrow_copies_of_the_last_report(session):
    itip = session.query(models.InternalTip).order_by(models.InternalTip.progressive.desc()).first()
    return itip.crypto_tip_pub_key, itip.crypto_escrow_bkp1_key, itip.crypto_escrow_bkp2_key, itip.crypto_stat_tip_prv_key


@transact
def escrow_on_secondary_site(session, escrow_pub_key, prv_key):
    db_set_config_variable(session, 2, 'crypto_escrow_pub_key', escrow_pub_key)
    itip = models.InternalTip()
    db_escrow_key(session, 2, itip, prv_key)
    return itip.crypto_escrow_bkp1_key, itip.crypto_escrow_bkp2_key


def escrowed_public_key(escrow_prv_key, copy):
    prv_key = GCE.asymmetric_decrypt(escrow_prv_key, Base64Encoder.decode(copy))
    return PrivateKey(prv_key, Base64Encoder).public_key.encode(Base64Encoder)


@transact
def set_context_selection_policy(session, context_id, allow_recipients_selection):
    context = session.query(models.Context).filter(models.Context.id == context_id).one()
    context.allow_recipients_selection = allow_recipients_selection
    context.select_all_receivers = not allow_recipients_selection


@transact
def set_context_select_all_receivers(session, context_id, value):
    session.query(models.Context).filter(models.Context.id == context_id).one().select_all_receivers = value


@transact
def set_receiver_forcefully_selected(session, user_id, value):
    session.query(models.User).filter(models.User.id == user_id).one().forcefully_selected = value


@transact
def validate_submission_receivers(session, context_id, steps, answers, requested_receivers):
    context = session.query(models.Context).filter(models.Context.id == context_id).one()
    enabled_answers = submission.db_clear_disabled_answers(steps, answers, False)
    submission.db_validate_submission_receivers(session, context, steps, enabled_answers, requested_receivers)


@transact
def get_internaltip_score(session):
    return session.query(models.InternalTip.score) \
                  .filter(models.InternalTip.tid == 1) \
                  .order_by(models.InternalTip.creation_date.desc()) \
                  .first()[0]


def scoring_steps():
    return [{
        'children': [
            {
                'id': 'f-select',
                'type': 'selectbox',
                'options': [
                    {'id': 'opt-add', 'score_type': 'addition', 'score_points': 10},
                    {'id': 'opt-mul', 'score_type': 'multiplier', 'score_points': 3},
                ],
                'children': []
            },
            {
                'id': 'f-check',
                'type': 'checkbox',
                'options': [
                    {'id': 'opt-chk', 'score_type': 'addition', 'score_points': 5},
                ],
                'children': []
            },
            {
                'id': 'f-group',
                'type': 'fieldgroup',
                'options': [],
                'children': [
                    {
                        'id': 'f-nested',
                        'type': 'selectbox',
                        'options': [
                            {'id': 'opt-nested', 'score_type': 'addition', 'score_points': 100},
                        ],
                        'children': []
                    }
                ]
            }
        ]
    }]


def gated_scoring_steps():
    # f-high carries a high-score option but is enabled only when opt-gate is
    # selected on f-gate; f-gate options carry no score.
    return [{
        'children': [
            {
                'id': 'f-gate',
                'type': 'selectbox',
                'triggered_by_options': [],
                'options': [
                    {'id': 'opt-gate', 'score_type': 'addition', 'score_points': 0},
                    {'id': 'opt-other', 'score_type': 'addition', 'score_points': 0},
                ],
                'children': []
            },
            {
                'id': 'f-high',
                'type': 'selectbox',
                'triggered_by_options': [{'field': 'f-gate', 'option': 'opt-gate', 'sufficient': True}],
                'options': [
                    {'id': 'opt-high', 'score_type': 'addition', 'score_points': 100},
                ],
                'children': []
            }
        ]
    }]


def trigger_steps(triggered, triggered2=None):
    return [{
        'children': [
            {
                'id': 'f-select',
                'type': 'selectbox',
                'triggered_by_options': [],
                'options': [
                    {'id': 'opt-trigger', 'trigger_receiver': triggered},
                    {'id': 'opt-plain', 'trigger_receiver': []},
                ],
                'children': []
            },
            {
                'id': 'f-select-2',
                'type': 'selectbox',
                'triggered_by_options': [],
                'options': [
                    {'id': 'opt-trigger-2', 'trigger_receiver': triggered2 or []},
                ],
                'children': []
            }
        ]
    }]


def checkbox_trigger_steps():
    # A checkbox whose boxes each trigger their own recipients, and a selectbox
    # answered with a single option
    return [{
        'children': [
            {
                'id': 'f-check',
                'type': 'checkbox',
                'triggered_by_options': [],
                'options': [
                    {'id': 'opt-c1', 'trigger_receiver': ['r1']},
                    {'id': 'opt-c2', 'trigger_receiver': ['r2', 'r3']},
                    {'id': 'opt-c3', 'trigger_receiver': ['r3', 'r4']},
                    {'id': 'opt-c4', 'trigger_receiver': []},
                ],
                'children': []
            }
        ]
    }]


def gated_trigger_steps(triggered):
    # f-gated is enabled only when opt-gate is selected on f-gate
    return [{
        'children': [
            {
                'id': 'f-gate',
                'type': 'selectbox',
                'triggered_by_options': [],
                'options': [
                    {'id': 'opt-gate', 'trigger_receiver': []},
                    {'id': 'opt-other', 'trigger_receiver': []},
                ],
                'children': []
            },
            {
                'id': 'f-gated',
                'type': 'selectbox',
                'triggered_by_options': [{'field': 'f-gate', 'option': 'opt-gate', 'sufficient': True}],
                'options': [
                    {'id': 'opt-gated-trigger', 'trigger_receiver': triggered},
                ],
                'children': []
            }
        ]
    }]


def chained_trigger_steps(triggered):
    # f-c (carrying the trigger_receiver) is enabled only through f-b, which is
    # itself enabled only when opt-a1 is selected on f-a
    return [{
        'children': [
            {
                'id': 'f-a',
                'type': 'selectbox',
                'triggered_by_options': [],
                'options': [
                    {'id': 'opt-a1', 'trigger_receiver': []},
                    {'id': 'opt-a2', 'trigger_receiver': []},
                ],
                'children': []
            },
            {
                'id': 'f-b',
                'type': 'selectbox',
                'triggered_by_options': [{'field': 'f-a', 'option': 'opt-a1', 'sufficient': True}],
                'options': [
                    {'id': 'opt-b1', 'trigger_receiver': []},
                ],
                'children': []
            },
            {
                'id': 'f-c',
                'type': 'selectbox',
                'triggered_by_options': [{'field': 'f-b', 'option': 'opt-b1', 'sufficient': True}],
                'options': [
                    {'id': 'opt-c-trigger', 'trigger_receiver': triggered},
                ],
                'children': []
            }
        ]
    }]


class TestReceiversOverrideEvaluation(unittest.TestCase):
    def override_for(self, steps, answers):
        # Mirror the production pipeline: the answers are first reconciled with
        # the trigger logic (see db_create_submission) and the override is then
        # derived from the enabled fields only.
        enabled_answers = submission.db_clear_disabled_answers(steps, answers, False)
        return submission.evaluate_receivers_override(steps, enabled_answers)

    def test_no_selected_trigger_option_yields_no_override(self):
        steps = trigger_steps(['r1', 'r2'])
        self.assertIsNone(self.override_for(steps, {}))
        self.assertIsNone(self.override_for(steps, {'f-select': [{'value': 'opt-plain'}]}))

    def test_selected_trigger_option_yields_override(self):
        steps = trigger_steps(['r1', 'r2'])
        answers = {'f-select': [{'value': 'opt-trigger'}]}
        self.assertEqual(self.override_for(steps, answers), ['r1', 'r2'])

    def test_last_selected_trigger_option_wins(self):
        # The override matches the client: the last selected option that
        # declares a trigger_receiver replaces the previous one
        steps = trigger_steps(['r1'], ['r2', 'r3'])
        answers = {'f-select': [{'value': 'opt-trigger'}], 'f-select-2': [{'value': 'opt-trigger-2'}]}
        self.assertEqual(self.override_for(steps, answers), ['r2', 'r3'])

    def test_ticked_checkboxes_sum_their_triggered_recipients(self):
        # A checkbox accepts more than one answer: the recipients triggered are
        # the ones of every box ticked, taken together and without repetitions
        steps = checkbox_trigger_steps()

        answers = {'f-check': [{'opt-c1': True, 'opt-c2': False, 'opt-c3': False, 'opt-c4': False}]}
        self.assertEqual(self.override_for(steps, answers), ['r1'])

        answers = {'f-check': [{'opt-c1': True, 'opt-c2': True, 'opt-c3': True, 'opt-c4': True}]}
        self.assertEqual(self.override_for(steps, answers), ['r1', 'r2', 'r3', 'r4'])

        answers = {'f-check': [{'opt-c1': False, 'opt-c2': False, 'opt-c3': False, 'opt-c4': True}]}
        self.assertIsNone(self.override_for(steps, answers))

    def test_trigger_option_on_disabled_field_is_ignored(self):
        # A trigger option selected on a field that is not enabled by its own
        # triggering conditions must not produce an override
        steps = gated_trigger_steps(['r1'])
        answers = {'f-gate': [{'value': 'opt-other'}], 'f-gated': [{'value': 'opt-gated-trigger'}]}
        self.assertIsNone(self.override_for(steps, answers))

        # When the gating option is selected the field becomes enabled and the
        # override is produced
        answers = {'f-gate': [{'value': 'opt-gate'}], 'f-gated': [{'value': 'opt-gated-trigger'}]}
        self.assertEqual(self.override_for(steps, answers), ['r1'])

    def test_trigger_through_disabled_source_field_is_ignored(self):
        # A modified client cannot smuggle an override by selecting the trigger
        # option of an intermediate field that is itself not enabled: the client
        # clears disabled fields before evaluating downstream triggers
        steps = chained_trigger_steps(['r1'])

        smuggled = {'f-a': [{'value': 'opt-a2'}],
                    'f-b': [{'value': 'opt-b1'}],
                    'f-c': [{'value': 'opt-c-trigger'}]}
        self.assertIsNone(self.override_for(steps, smuggled))

        legit = {'f-a': [{'value': 'opt-a1'}],
                 'f-b': [{'value': 'opt-b1'}],
                 'f-c': [{'value': 'opt-c-trigger'}]}
        self.assertEqual(self.override_for(steps, legit), ['r1'])

    def test_evaluation_does_not_mutate_answers(self):
        # The reconciliation works on a copy: the original answers, still needed
        # for storage, must be left untouched.
        steps = chained_trigger_steps(['r1'])
        answers = {'f-a': [{'value': 'opt-a2'}], 'f-b': [{'value': 'opt-b1'}]}
        self.override_for(steps, answers)
        self.assertEqual(answers, {'f-a': [{'value': 'opt-a2'}], 'f-b': [{'value': 'opt-b1'}]})


# Field ids shaped like the UUIDs the answers validation acts upon
F_GROUP = 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'
F_CHILD = 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'
F_LEAF = 'cccccccc-cccc-cccc-cccc-cccccccccccc'
F_UNKNOWN = 'dddddddd-dddd-dddd-dddd-dddddddddddd'


def schema_with_fieldgroup():
    # A questionnaire with a top-level input field and a fieldgroup carrying a
    # single leaf child; the fieldgroup is the only place a nested field id is
    # allowed to map to a list of entries.
    return [{
        'children': [
            {'id': F_LEAF, 'type': 'inputbox', 'children': []},
            {
                'id': F_GROUP,
                'type': 'fieldgroup',
                'children': [
                    {'id': F_CHILD, 'type': 'inputbox', 'children': []}
                ]
            }
        ]
    }]


class TestAnswersSchemaValidation(unittest.TestCase):
    def test_conformant_answers_are_accepted(self):
        steps = schema_with_fieldgroup()
        answers = {
            F_LEAF: [{'value': 'x'}],
            F_GROUP: [{F_CHILD: [{'value': 'y'}]}]
        }
        submission.db_validate_submission_answers(steps, answers)
        # Canonical answers are kept verbatim
        self.assertEqual(answers, {
            F_LEAF: [{'value': 'x'}],
            F_GROUP: [{F_CHILD: [{'value': 'y'}]}]
        })

    def test_unrecognized_leaf_keys_are_stripped(self):
        # The client's transient required_status flag and any key a modified
        # client appends carry no answer data: they are dropped so they can
        # neither be persisted nor escape the per-field checks.
        steps = schema_with_fieldgroup()
        answers = {
            F_LEAF: [{'value': 'x', 'required_status': False, F_UNKNOWN: 'y'}]
        }
        submission.db_validate_submission_answers(steps, answers)
        self.assertEqual(answers, {F_LEAF: [{'value': 'x'}]})

    def test_unknown_top_level_field_is_stripped(self):
        steps = schema_with_fieldgroup()
        answers = {F_LEAF: [{'value': 'x'}], F_UNKNOWN: [{'value': 'y'}]}
        submission.db_validate_submission_answers(steps, answers)
        self.assertEqual(answers, {F_LEAF: [{'value': 'x'}]})

    def test_nested_field_not_in_fieldgroup_is_stripped(self):
        # A field id nested where the schema does not define it as a child
        steps = schema_with_fieldgroup()
        answers = {F_GROUP: [{F_UNKNOWN: [{'value': 'x'}]}]}
        submission.db_validate_submission_answers(steps, answers)
        self.assertEqual(answers, {F_GROUP: [{}]})

    def test_nested_list_under_a_leaf_field_is_stripped(self):
        # A leaf field has no children: a nested field-id list smuggled into
        # its entry is dropped rather than recursed into.
        steps = schema_with_fieldgroup()
        answers = {F_LEAF: [{F_CHILD: [{'value': 'x'}]}]}
        submission.db_validate_submission_answers(steps, answers)
        self.assertEqual(answers, {F_LEAF: [{}]})

    def test_deeply_nested_answers_are_pruned_without_deep_recursion(self):
        # The denial-of-service payload: a field id recursively nested far
        # beyond the recursion limit. The traversal, driven by the schema,
        # drops it at the first level (F_GROUP is not a child of itself) without
        # ever recursing to the attacker-controlled depth.
        steps = schema_with_fieldgroup()
        entry = {}
        cur = entry
        for _ in range(3000):
            child = {}
            cur[F_GROUP] = [child]
            cur = child
        answers = {F_GROUP: [entry]}
        submission.db_validate_submission_answers(steps, answers)
        self.assertEqual(answers, {F_GROUP: [{}]})

    def test_non_uuid_keys_and_non_list_values_are_stripped(self):
        # Keys that are not field-id shaped, or that do not carry recognised
        # answer data, are never read by the consumers and are dropped.
        steps = schema_with_fieldgroup()
        answers = {F_LEAF: [{'not-a-uuid': [{'value': 'x'}], 'value': 'y'}]}
        submission.db_validate_submission_answers(steps, answers)
        self.assertEqual(answers, {F_LEAF: [{'value': 'y'}]})


# Field and option ids shaped like the UUIDs the answers validation acts upon
F_TEXT = 'eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee'
F_SELECT = 'ffffffff-ffff-ffff-ffff-ffffffffffff'
F_CHECK = '99999999-9999-9999-9999-999999999999'
F_EMAIL = '88888888-8888-8888-8888-888888888888'
F_DATE = '77777777-7777-7777-7777-777777777777'
F_DATERANGE = '66666666-6666-6666-6666-666666666666'
F_TOS = '55555555-5555-5555-5555-555555555555'
OPT_A = '11111111-1111-1111-1111-111111111111'
OPT_B = '22222222-2222-2222-2222-222222222222'
OPT_UNKNOWN = '33333333-3333-3333-3333-333333333333'


def schema_with_constraints():
    # A questionnaire mixing a length-bounded text field, an input-validated
    # text field, the three kinds of choice fields and the date/daterange/tos
    # fields, used to exercise the per-field answer validation.
    options = [{'id': OPT_A}, {'id': OPT_B}]
    return [{
        'children': [
            {'id': F_TEXT, 'type': 'inputbox', 'children': [],
             'attrs': {'min_len': {'value': '2'}, 'max_len': {'value': '5'}}},
            {'id': F_EMAIL, 'type': 'inputbox', 'children': [],
             'attrs': {'input_validation': {'value': 'email'}}},
            {'id': F_SELECT, 'type': 'selectbox', 'children': [], 'options': options},
            {'id': F_CHECK, 'type': 'checkbox', 'children': [], 'options': options},
            {'id': F_DATE, 'type': 'date', 'children': [], 'attrs': {}},
            {'id': F_DATERANGE, 'type': 'daterange', 'children': [], 'attrs': {}},
            {'id': F_TOS, 'type': 'tos', 'children': [], 'attrs': {}},
        ]
    }]


class TestAnswersConstraintsValidation(unittest.TestCase):
    def test_text_within_length_bounds_is_accepted(self):
        steps = schema_with_constraints()
        submission.db_validate_submission_answers(steps, {F_TEXT: [{'value': 'hello'}]})

    def test_text_exceeding_max_len_is_rejected(self):
        steps = schema_with_constraints()
        self.assertRaises(errors.InputValidationError,
                          submission.db_validate_submission_answers,
                          steps, {F_TEXT: [{'value': 'too-long'}]})

    def test_zero_max_len_does_not_limit_text_answers(self):
        for field_type in ('inputbox', 'textarea'):
            field = {'id': F_TEXT, 'type': field_type, 'children': [],
                     'attrs': {'max_len': {'value': '0'}}}
            answers = {F_TEXT: [{'value': 'a' * 4097}]}
            submission.db_validate_submission_answers([{'children': [field]}], answers)

    def test_text_shorter_than_min_len_is_rejected(self):
        steps = schema_with_constraints()
        self.assertRaises(errors.InputValidationError,
                          submission.db_validate_submission_answers,
                          steps, {F_TEXT: [{'value': 'a'}]})

    def test_empty_text_is_accepted_regardless_of_min_len(self):
        # Mirroring the client, an empty answer bypasses the length bounds: its
        # presence is governed by the conditional required-field policy.
        steps = schema_with_constraints()
        submission.db_validate_submission_answers(steps, {F_TEXT: [{'value': ''}]})

    def test_non_string_text_value_is_rejected(self):
        steps = schema_with_constraints()
        self.assertRaises(errors.InputValidationError,
                          submission.db_validate_submission_answers,
                          steps, {F_TEXT: [{'value': ['x']}]})

    def test_existing_selectbox_option_is_accepted(self):
        steps = schema_with_constraints()
        submission.db_validate_submission_answers(steps, {F_SELECT: [{'value': OPT_A}]})

    def test_unselected_selectbox_is_accepted(self):
        steps = schema_with_constraints()
        submission.db_validate_submission_answers(steps, {F_SELECT: [{'value': ''}]})

    def test_inexistent_selectbox_option_is_rejected(self):
        steps = schema_with_constraints()
        self.assertRaises(errors.InputValidationError,
                          submission.db_validate_submission_answers,
                          steps, {F_SELECT: [{'value': OPT_UNKNOWN}]})

    def test_existing_checkbox_options_are_accepted(self):
        steps = schema_with_constraints()
        answers = {F_CHECK: [{OPT_A: True, OPT_B: False, 'required_status': False}]}
        submission.db_validate_submission_answers(steps, answers)
        # The boolean option flags are kept; the transient flag is stripped
        self.assertEqual(answers, {F_CHECK: [{OPT_A: True, OPT_B: False}]})

    def test_non_boolean_checkbox_flag_is_stripped(self):
        # A flag that is not a boolean (e.g. an oversized string smuggled under
        # a valid option id) carries no selection and is dropped.
        steps = schema_with_constraints()
        answers = {F_CHECK: [{OPT_A: 'x' * 10000}]}
        submission.db_validate_submission_answers(steps, answers)
        self.assertEqual(answers, {F_CHECK: [{}]})

    def test_inexistent_checkbox_option_is_rejected(self):
        steps = schema_with_constraints()
        self.assertRaises(errors.InputValidationError,
                          submission.db_validate_submission_answers,
                          steps, {F_CHECK: [{OPT_UNKNOWN: True}]})

    def test_valid_email_input_validation_is_accepted(self):
        steps = schema_with_constraints()
        submission.db_validate_submission_answers(steps, {F_EMAIL: [{'value': 'wb@example.com'}]})

    def test_invalid_email_input_validation_is_rejected(self):
        steps = schema_with_constraints()
        self.assertRaises(errors.InputValidationError,
                          submission.db_validate_submission_answers,
                          steps, {F_EMAIL: [{'value': 'not-an-email'}]})

    def test_valid_date_is_accepted(self):
        steps = schema_with_constraints()
        submission.db_validate_submission_answers(steps, {F_DATE: [{'value': '2026-06-17T00:00:00.000Z'}]})

    def test_malformed_date_is_rejected(self):
        steps = schema_with_constraints()
        self.assertRaises(errors.InputValidationError,
                          submission.db_validate_submission_answers,
                          steps, {F_DATE: [{'value': '2026-13-40T00:00:00.000Z'}]})

    def test_non_string_date_is_rejected(self):
        steps = schema_with_constraints()
        self.assertRaises(errors.InputValidationError,
                          submission.db_validate_submission_answers,
                          steps, {F_DATE: [{'value': 12345}]})

    def test_valid_daterange_is_accepted(self):
        steps = schema_with_constraints()
        submission.db_validate_submission_answers(steps, {F_DATERANGE: [{'value': '1000000000000:2000000000000'}]})

    def test_inverted_daterange_is_rejected(self):
        steps = schema_with_constraints()
        self.assertRaises(errors.InputValidationError,
                          submission.db_validate_submission_answers,
                          steps, {F_DATERANGE: [{'value': '2000000000000:1000000000000'}]})

    def test_malformed_daterange_is_rejected(self):
        steps = schema_with_constraints()
        self.assertRaises(errors.InputValidationError,
                          submission.db_validate_submission_answers,
                          steps, {F_DATERANGE: [{'value': 'notanumber:2000000000000'}]})

    def test_daterange_with_wrong_arity_is_rejected(self):
        steps = schema_with_constraints()
        self.assertRaises(errors.InputValidationError,
                          submission.db_validate_submission_answers,
                          steps, {F_DATERANGE: [{'value': '1000000000000'}]})

    def test_boolean_tos_is_accepted(self):
        steps = schema_with_constraints()
        submission.db_validate_submission_answers(steps, {F_TOS: [{'value': True}]})

    def test_non_boolean_tos_is_rejected(self):
        steps = schema_with_constraints()
        self.assertRaises(errors.InputValidationError,
                          submission.db_validate_submission_answers,
                          steps, {F_TOS: [{'value': 'accepted'}]})


class TestServersideScore(unittest.TestCase):
    context = SimpleNamespace(score_threshold_medium=10, score_threshold_high=50)

    def evaluate(self, answers):
        return submission.db_evaluate_answers_score(self.context, scoring_steps(), answers)

    def test_no_answers_scores_zero(self):
        self.assertEqual(self.evaluate({}), 0)

    def test_addition_lands_in_medium_band(self):
        self.assertEqual(self.evaluate({'f-select': [{'value': 'opt-add'}]}), 1)

    def test_multiplier_alone_does_not_raise_band(self):
        # sum stays 0, the multiplier applies to 0
        self.assertEqual(self.evaluate({'f-select': [{'value': 'opt-mul'}]}), 0)

    def test_checkbox_addition_accumulates(self):
        self.assertEqual(self.evaluate({'f-check': [{'opt-chk': True}]}), 0)

    def test_nested_fieldgroup_reaches_high_band(self):
        answers = {'f-group': [{'f-nested': [{'value': 'opt-nested'}]}]}
        self.assertEqual(self.evaluate(answers), 2)

    def test_malformed_answers_are_ignored(self):
        # non-dict entries and non-list answers must not raise
        self.assertEqual(self.evaluate({'f-select': 'not-a-list'}), 0)
        self.assertEqual(self.evaluate({'f-select': ['not-a-dict']}), 0)

    def evaluate_enabled(self, steps, answers):
        # Mirror the production pipeline: the answers are reconciled with the
        # trigger logic before being scored (see db_create_submission).
        enabled_answers = submission.db_clear_disabled_answers(steps, answers, False)
        return submission.db_evaluate_answers_score(self.context, steps, enabled_answers)

    def test_trigger_hidden_field_is_not_scored(self):
        # A modified client cannot forge the score by selecting the high-score
        # option of a field the questionnaire keeps hidden: with the gating
        # option unselected, f-high is disabled and must not be counted.
        steps = gated_scoring_steps()
        forged = {'f-gate': [{'value': 'opt-other'}], 'f-high': [{'value': 'opt-high'}]}
        self.assertEqual(self.evaluate_enabled(steps, forged), 0)

    def test_triggered_field_is_scored(self):
        # When the gating option is selected the field is enabled and its
        # high-score option is counted, reaching the high band.
        steps = gated_scoring_steps()
        legit = {'f-gate': [{'value': 'opt-gate'}], 'f-high': [{'value': 'opt-high'}]}
        self.assertEqual(self.evaluate_enabled(steps, legit), 2)


def block_submission_steps():
    return [{
        'children': [
            {
                'id': 'f-select',
                'type': 'selectbox',
                'options': [
                    {'id': 'opt-plain', 'block_submission': False},
                    {'id': 'opt-block', 'block_submission': True},
                ],
                'children': []
            },
            {
                'id': 'f-check',
                'type': 'checkbox',
                'options': [
                    {'id': 'opt-chk-block', 'block_submission': True},
                ],
                'children': []
            },
            {
                'id': 'f-group',
                'type': 'fieldgroup',
                'options': [],
                'children': [
                    {
                        'id': 'f-nested',
                        'type': 'selectbox',
                        'options': [
                            {'id': 'opt-nested-block', 'block_submission': True},
                        ],
                        'children': []
                    }
                ]
            }
        ]
    }]


def gated_block_steps():
    # f-blocking carries a blocking option but is enabled only when opt-gate is
    # selected on f-gate.
    return [{
        'children': [
            {
                'id': 'f-gate',
                'type': 'selectbox',
                'triggered_by_options': [],
                'options': [
                    {'id': 'opt-gate', 'block_submission': False},
                    {'id': 'opt-other', 'block_submission': False},
                ],
                'children': []
            },
            {
                'id': 'f-blocking',
                'type': 'selectbox',
                'triggered_by_options': [{'field': 'f-gate', 'option': 'opt-gate', 'sufficient': True}],
                'options': [
                    {'id': 'opt-block', 'block_submission': True},
                ],
                'children': []
            }
        ]
    }]


class TestBlockSubmissionEvaluation(unittest.TestCase):
    def evaluate(self, answers):
        return submission.db_evaluate_block_submission(block_submission_steps(), answers)

    def test_no_answers_do_not_block(self):
        self.assertFalse(self.evaluate({}))

    def test_non_blocking_option_does_not_block(self):
        self.assertFalse(self.evaluate({'f-select': [{'value': 'opt-plain'}]}))

    def test_selectbox_blocking_option_blocks(self):
        self.assertTrue(self.evaluate({'f-select': [{'value': 'opt-block'}]}))

    def test_checkbox_blocking_option_blocks(self):
        self.assertTrue(self.evaluate({'f-check': [{'opt-chk-block': True}]}))

    def test_blocking_option_nested_in_fieldgroup_blocks(self):
        answers = {'f-group': [{'f-nested': [{'value': 'opt-nested-block'}]}]}
        self.assertTrue(self.evaluate(answers))

    def test_malformed_answers_do_not_block(self):
        self.assertFalse(self.evaluate({'f-select': 'not-a-list'}))
        self.assertFalse(self.evaluate({'f-select': ['not-a-dict']}))

    def evaluate_enabled(self, steps, answers):
        # Mirror the production pipeline: the blocking screening is evaluated on
        # the answers reconciled with the trigger logic (see db_validate_answers).
        enabled_answers = submission.db_clear_disabled_answers(steps, answers, False)
        return submission.db_evaluate_block_submission(steps, enabled_answers)

    def test_blocking_option_on_disabled_field_does_not_block(self):
        # A blocking option selected on a field the questionnaire keeps hidden
        # must not abort the submission, exactly as the client only screens the
        # fields it actually enables.
        steps = gated_block_steps()
        answers = {'f-gate': [{'value': 'opt-other'}], 'f-blocking': [{'value': 'opt-block'}]}
        self.assertFalse(self.evaluate_enabled(steps, answers))

    def test_blocking_option_on_enabled_field_blocks(self):
        # When the gating option is selected the field is enabled and its
        # blocking option aborts the submission.
        steps = gated_block_steps()
        answers = {'f-gate': [{'value': 'opt-gate'}], 'f-blocking': [{'value': 'opt-block'}]}
        self.assertTrue(self.evaluate_enabled(steps, answers))


class TestSubmission(helpers.TestHandlerWithPopulatedDB):
    _handler = submission.SubmissionInstance

    files_created = 6

    @inlineCallbacks
    def create_submission(self, request):
        self.submission_desc = yield self.get_dummy_submission(self.dummy_context['id'])
        handler = self.request(self.submission_desc, role='whistleblower')
        yield handler.post()

    @inlineCallbacks
    def create_submission_with_files(self, request):
        self.submission_desc = yield self.get_dummy_submission(self.dummy_context['id'])
        handler = self.request(self.submission_desc, role='whistleblower')
        self.emulate_file_upload(handler.session, 3)
        yield handler.post()

    @inlineCallbacks
    def test_create_submission_with_no_recipients(self):
        self.submission_desc = yield self.get_dummy_submission(self.dummy_context['id'])
        self.submission_desc['receivers'] = []
        handler = self.request(self.submission_desc, role='whistleblower')
        yield self.assertFailure(handler.post(), errors.InputValidationError)

    @inlineCallbacks
    def test_create_submission_with_recipients_subset_rejected_when_selection_disabled(self):
        # The dummy context disables recipients selection: the backend must
        # reject a client-supplied subset of the configured recipients.
        self.submission_desc = yield self.get_dummy_submission(self.dummy_context['id'])
        self.submission_desc['receivers'] = [self.dummy_receiver_1['id']]
        handler = self.request(self.submission_desc, role='whistleblower')
        yield self.assertFailure(handler.post(), errors.InputValidationError)

    @inlineCallbacks
    def test_create_submission_with_recipient_not_configured_on_the_context_rejected(self):
        self.submission_desc = yield self.get_dummy_submission(self.dummy_context['id'])
        self.submission_desc['receivers'].append('00000000-0000-0000-0000-000000000000')
        handler = self.request(self.submission_desc, role='whistleblower')
        yield self.assertFailure(handler.post(), errors.InputValidationError)

    @inlineCallbacks
    def test_create_submission_with_deeply_nested_answers_is_pruned(self):
        # A modified client cannot persist answers nested beyond the
        # questionnaire schema: such a report would later exhaust the recursion
        # limit when an assigned recipient opens or exports it. The schema-driven
        # traversal drops the nested payload at the first level (the forged field
        # is not defined there) so the submission succeeds carrying no such data,
        # without ever recursing to the attacker-controlled depth.
        self.submission_desc = yield self.get_dummy_submission(self.dummy_context['id'])
        self.submission_desc['answers'] = helpers.forge_nested_answers('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa')
        before = yield self.get_model_count(models.InternalTip)
        handler = self.request(self.submission_desc, role='whistleblower')
        yield handler.post()
        self.assertEqual((yield self.get_model_count(models.InternalTip)), before + 1)

    @inlineCallbacks
    def test_create_submission_must_include_mandatory_recipients_when_selection_allowed(self):
        yield set_context_selection_policy(self.dummy_context['id'], True)
        yield set_receiver_forcefully_selected(self.dummy_receiver_2['id'], False)

        # A selection omitting the mandatory recipient is rejected
        self.submission_desc = yield self.get_dummy_submission(self.dummy_context['id'])
        self.submission_desc['receivers'] = [self.dummy_receiver_2['id']]
        handler = self.request(self.submission_desc, role='whistleblower')
        yield self.assertFailure(handler.post(), errors.InputValidationError)

        # A selection omitting an optional recipient is accepted
        self.submission_desc = yield self.get_dummy_submission(self.dummy_context['id'])
        self.submission_desc['receivers'] = [self.dummy_receiver_1['id']]
        handler = self.request(self.submission_desc, role='whistleblower')
        yield handler.post()

    @inlineCallbacks
    def test_selection_disabled_with_select_all_requires_the_full_set(self):
        # allow_recipients_selection=False + select_all_receivers=True (the
        # dummy context default): the client selects every configured recipient,
        # so the backend accepts exactly the full set and rejects a subset.
        yield validate_submission_receivers(self.dummy_context['id'], [], {},
                                            {self.dummy_receiver_1['id'], self.dummy_receiver_2['id']})

        yield self.assertFailure(validate_submission_receivers(self.dummy_context['id'], [], {},
                                                               {self.dummy_receiver_1['id']}),
                                 errors.InputValidationError)

    @inlineCallbacks
    def test_selection_disabled_without_select_all_requires_only_mandatory(self):
        # allow_recipients_selection=False + select_all_receivers=False: the
        # client pre-selects only the forcefully selected recipients, so the
        # backend must accept exactly that set and reject the full one that the
        # client would never submit in this configuration.
        yield set_context_select_all_receivers(self.dummy_context['id'], False)
        yield set_receiver_forcefully_selected(self.dummy_receiver_2['id'], False)

        # Only the mandatory recipient is accepted
        yield validate_submission_receivers(self.dummy_context['id'], [], {},
                                            {self.dummy_receiver_1['id']})

        # The full set, that the client would not submit, is rejected
        yield self.assertFailure(validate_submission_receivers(self.dummy_context['id'], [], {},
                                                               {self.dummy_receiver_1['id'], self.dummy_receiver_2['id']}),
                                 errors.InputValidationError)

        # An empty selection, omitting the mandatory recipient, is rejected
        yield self.assertFailure(validate_submission_receivers(self.dummy_context['id'], [], {}, set()),
                                 errors.InputValidationError)

    @inlineCallbacks
    def test_triggered_recipients_override_takes_precedence(self):
        steps = trigger_steps([self.dummy_receiver_2['id']])
        answers = {'f-select': [{'value': 'opt-trigger'}]}

        # The triggered override derogates both the mandatory recipients
        # and the disabled recipients selection configured on the context
        yield validate_submission_receivers(self.dummy_context['id'], steps, answers,
                                            {self.dummy_receiver_2['id']})

        # A selection not matching the triggered override is rejected, both
        # when missing a triggered recipient and when adding an extra one
        yield self.assertFailure(validate_submission_receivers(self.dummy_context['id'], steps, answers,
                                                               {self.dummy_receiver_1['id']}),
                                 errors.InputValidationError)

        yield self.assertFailure(validate_submission_receivers(self.dummy_context['id'], steps, answers,
                                                               {self.dummy_receiver_1['id'], self.dummy_receiver_2['id']}),
                                 errors.InputValidationError)

    @inlineCallbacks
    def test_create_simple_submission(self):
        self.submission_desc = yield self.get_dummy_submission(self.dummy_context['id'])
        yield self.create_submission(self.submission_desc)

    @inlineCallbacks
    def test_the_key_of_the_report_is_escrowed(self):
        self.submission_desc = yield self.get_dummy_submission(self.dummy_context['id'])
        yield self.create_submission(self.submission_desc)

        pub_key, bkp1, bkp2, _ = yield get_escrow_copies_of_the_last_report()
        self.assertEqual(escrowed_public_key(helpers.ESCROW_PRV_KEY, bkp1), pub_key.encode())
        self.assertEqual(bkp2, '')

    @inlineCallbacks
    def test_the_key_of_the_report_is_kept_for_the_statistical_key(self):
        self.submission_desc = yield self.get_dummy_submission(self.dummy_context['id'])
        yield self.create_submission(self.submission_desc)

        pub_key, _, _, stat_copy = yield get_escrow_copies_of_the_last_report()
        self.assertEqual(escrowed_public_key(helpers.STAT_PRV_KEY, stat_copy), pub_key.encode())

    @inlineCallbacks
    def test_a_report_of_a_secondary_site_is_escrowed_to_both_sites(self):
        escrow_prv_key, escrow_pub_key = GCE.generate_keypair()
        prv_key, pub_key = GCE.generate_keypair()

        bkp1, bkp2 = yield escrow_on_secondary_site(escrow_pub_key, prv_key)

        self.assertEqual(escrowed_public_key(helpers.ESCROW_PRV_KEY, bkp1), pub_key)
        self.assertEqual(escrowed_public_key(escrow_prv_key, bkp2), pub_key)

    @inlineCallbacks
    def test_create_submission_attach_files_finalize_and_verify_file_creation(self):
        self.submission_desc = yield self.get_dummy_submission(self.dummy_context['id'])
        yield self.create_submission_with_files(self.submission_desc)
        yield delivery.Delivery().run()

    @inlineCallbacks
    def test_update_submission(self):
        self.submission_desc = yield self.get_dummy_submission(self.dummy_context['id'])

        self.submission_desc['answers'] = yield self.fill_random_answers(self.dummy_context['questionnaire_id'])

        yield self.create_submission(self.submission_desc)

        session = yield auth.login_whistleblower(1, self.submission_desc['receipt'], True)

        wbtip_desc, _ = yield wbtip.get_wbtip(session.user_id, 'en')

        self.assertTrue('data' in wbtip_desc)

    @inlineCallbacks
    def test_existing_session_cannot_finalize_when_submissions_disabled(self):
        # An existing submission session must not be able to finalize a report
        # once intake has been disabled, either administratively or by the
        # low-disk lockout that flips State.accept_submissions to False.
        self.submission_desc = yield self.get_dummy_submission(self.dummy_context['id'])
        handler = self.request(self.submission_desc, role='whistleblower')

        self.state.accept_submissions = False
        try:
            yield self.assertFailure(handler.post(), errors.SubmissionDisabled)
        finally:
            self.state.accept_submissions = True

        self.state.tenants[1].cache['disable_submissions'] = True
        try:
            yield self.assertFailure(handler.post(), errors.SubmissionDisabled)
        finally:
            self.state.tenants[1].cache['disable_submissions'] = False

    @inlineCallbacks
    def test_submission_cannot_downgrade_tenant_receipt_auth_mode(self):
        # A key-mode tenant must reject a receipt that is not the client-derived key.
        if not self.clientside_hashing:
            return

        self.assertEqual((yield auth.get_auth_type(1, ''))['type'], 'key')

        self.submission_desc = yield self.get_dummy_submission(self.dummy_context['id'])
        self.submission_desc['receipt'] = '1234123412341234'
        handler = self.request(self.submission_desc, role='whistleblower')
        yield self.assertFailure(handler.post(), errors.InputValidationError)

        self.assertEqual((yield auth.get_auth_type(1, ''))['type'], 'key')

    @inlineCallbacks
    def test_tenant_holding_both_formats_keeps_access_to_every_report(self):
        if not self.clientside_hashing:
            return

        yield self.perform_full_submission_actions()

        # A legacy-format report switches the tenant to password mode
        yield inject_legacy_receipt_report(self.dummy_context['id'])
        self.assertEqual((yield auth.get_auth_type(1, ''))['type'], 'password')

        # The client sends the receipt itself and both formats are accessible
        self.assertTrue((yield auth.login_whistleblower(1, self.dummy_receipt, True)) is not None)
        self.assertTrue((yield auth.login_whistleblower(1, '1234123412341234', True)) is not None)


class TestSubmissionServersideHashing(TestSubmission):
    clientside_hashing = False
    wb_legacy_receipt_seed = True
