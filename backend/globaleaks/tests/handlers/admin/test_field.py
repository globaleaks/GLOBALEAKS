
from globaleaks import models
from globaleaks.handlers import admin
from globaleaks.handlers.admin.field import check_field_association, create_field, delete_field
from globaleaks.handlers.public import serialize_field
from globaleaks.orm import transact
from globaleaks.rest import errors
from globaleaks.tests import helpers
from twisted.internet.defer import inlineCallbacks


@transact
def serialize_field_with_templates(session, tid, field_id):
    # Serialize a field expanding template references, as the public API does.
    field = session.query(models.Field).filter(models.Field.id == field_id).one()
    return serialize_field(session, tid, field, 'en', serialize_templates=True)


@transact
def get_id_of_first_step_of_questionnaire(session, questionnaire_id):
    return session.query(models.Step).filter(models.Step.questionnaire_id == questionnaire_id)[0].id


@transact
def run_check_field_association(session, tid, request, field_id=None):
    check_field_association(session, tid, request, field_id)


@transact
def force_fieldgroup(session, field_id, fieldgroup_id):
    # corrupt the stored tree directly, bypassing the guard
    field = session.query(models.Field).filter(models.Field.id == field_id).one()
    field.fieldgroup_id = fieldgroup_id


class TestFieldCreate(helpers.TestHandler):
    _handler = admin.field.FieldsCollection

    @inlineCallbacks
    def test_post(self):
        """
        Attempt to create a new field via a post request.
        """
        values = helpers.get_dummy_field()
        values['instance'] = 'instance'
        values['step_id'] = yield get_id_of_first_step_of_questionnaire('default')
        handler = self.request(values, role='admin')
        response = yield handler.post()
        self.assertIn('id', response)
        self.assertNotEqual(response.get('options'), None)

    @inlineCallbacks
    def test_post_create_from_template(self):
        """
        Attempt to create a new field from template via post request
        """
        values = helpers.get_dummy_field()
        values['instance'] = 'template'
        field_template = yield create_field(1, values, 'en')

        values = helpers.get_dummy_field()
        values['instance'] = 'reference'
        values['template_id'] = field_template['id']
        values['step_id'] = yield get_id_of_first_step_of_questionnaire('default')

        handler = self.request(values, role='admin')
        response = yield handler.post()
        self.assertIn('id', response)
        self.assertNotEqual(response.get('options'), None)

        # Ensure it is not possible to delete a template that is in use
        yield self.assertFailure(delete_field(1, field_template['id']), errors.InputValidationError)


class TestFieldInstance(helpers.TestHandler):
    _handler = admin.field.FieldInstance

    @inlineCallbacks
    def test_put(self):
        """
        Attempt to update a field, changing its type via a put request.
        """
        values = helpers.get_dummy_field()
        values['instance'] = 'instance'
        values['step_id'] = yield get_id_of_first_step_of_questionnaire('default')
        field = yield create_field(1, values, 'en')

        updated_sample_field = helpers.get_dummy_field()
        updated_sample_field['instance'] = 'instance'
        updated_sample_field['step_id'] = yield get_id_of_first_step_of_questionnaire('default')
        updated_sample_field.update(type=u'inputbox', options=[], x=3, y=3)

        handler = self.request(updated_sample_field, role='admin')
        response = yield handler.put(field['id'])

        self.assertEqual(field['id'], response['id'])
        self.assertEqual(3, response['x'])
        self.assertEqual(3, response['y'])

        wrong_sample_field = helpers.get_dummy_field()
        values['instance'] = 'instance'
        values['step_id'] = yield get_id_of_first_step_of_questionnaire('default')
        wrong_sample_field.update(type='nonexistingfieldtype')
        handler = self.request(wrong_sample_field, role='admin')

        self.assertRaises(errors.InputValidationError, handler.put, field['id'])

    @inlineCallbacks
    def test_put_forgets_the_default_option_taken_away(self):
        """
        The default of a selectbox names one of its options, and is forgotten once that option is taken away
        """
        values = helpers.get_dummy_field('selectbox')
        values['instance'] = 'instance'
        values['step_id'] = yield get_id_of_first_step_of_questionnaire('default')
        field = yield create_field(1, values, 'en')

        self.assertEqual(field['attrs']['default']['value'], '')

        kept, taken = field['options']

        field['attrs']['default']['value'] = taken['id']
        handler = self.request(field, role='admin')
        response = yield handler.put(field['id'])
        self.assertEqual(response['attrs']['default']['value'], taken['id'])

        response['options'] = [kept]
        handler = self.request(response, role='admin')
        response = yield handler.put(field['id'])
        self.assertEqual(response['attrs']['default']['value'], '')

    @inlineCallbacks
    def test_delete(self):
        """
        Create a new field, then attempt to delete it.
        """
        values = helpers.get_dummy_field()
        values['instance'] = 'instance'
        values['step_id'] = yield get_id_of_first_step_of_questionnaire('default')
        field = yield create_field(1, values, 'en')

        handler = self.request(role='admin')
        yield handler.delete(field['id'])


class TestFieldTemplateInstance(helpers.TestHandlerWithPopulatedDB):
    _handler = admin.field.FieldTemplateInstance

    @inlineCallbacks
    def test_get(self):
        """
        Attempt to update a field, changing its type via a put request.
        """
        values = helpers.get_dummy_field()
        values['instance'] = 'template'
        field = yield create_field(1, values, 'en')

        handler = self.request(role='admin')
        yield handler.get(field['id'])

    @inlineCallbacks
    def test_put(self):
        """
        Attempt to update a field, changing its type via a put request.
        """
        values = helpers.get_dummy_field()
        values['instance'] = 'template'
        field = yield create_field(1, values, 'en')

        updated_sample_field = helpers.get_dummy_field()
        updated_sample_field['instance'] = 'template'
        updated_sample_field['type'] = 'inputbox'
        updated_sample_field['options'] = []
        updated_sample_field['x'] = 3
        updated_sample_field['y'] = 3

        handler = self.request(updated_sample_field, role='admin')
        response = yield handler.put(field['id'])
        self.assertEqual(field['id'], response['id'])
        self.assertEqual(3, response['x'])
        self.assertEqual(3, response['y'])

        wrong_sample_field = helpers.get_dummy_field()
        wrong_sample_field.update(type='nonexistingfieldtype')
        handler = self.request(wrong_sample_field, role='admin')

        self.assertRaises(errors.InputValidationError, handler.put, field['id'])

    @inlineCallbacks
    def test_delete(self):
        """
        Create a new field template, then attempt to delete it.
        """
        values = helpers.get_dummy_field()
        values['instance'] = 'template'
        field = yield create_field(1, values, 'en')

        handler = self.request(role='admin')
        yield handler.delete(field['id'])


class TestFieldTemplatesCollection(helpers.TestHandlerWithPopulatedDB):
    _handler = admin.field.FieldTemplatesCollection

    @inlineCallbacks
    def test_get(self):
        """
        Retrieve a list of all fields, and verify that they do exist in the
        database.
        """
        n = 3
        ids = []
        for _ in range(n):
            values = helpers.get_dummy_field()
            values['instance'] = 'template'
            handler = self.request(values, role='admin')
            response = yield handler.post()
            ids.append(response['id'])

        handler = self.request(role='admin')
        fields = yield handler.get()

        check_ids = [field.get('id') for field in fields]
        self.assertGreater(len(fields), n)
        self.assertNotIn(None, ids)

        for x in ids:
            self.assertIn(x, check_ids)

        # check tha childrens are not present in the list
        # as the list should contain only parents fields
        for field in fields:
            for child in field['children']:
                self.assertNotIn(child, ids)

    @inlineCallbacks
    def test_post(self):
        """
        Attempt to create a new field via a post request.
        """
        values = helpers.get_dummy_field()
        values['instance'] = 'template'
        handler = self.request(values, role='admin')
        response = yield handler.post()
        self.assertIn('id', response)
        self.assertNotEqual(response.get('options'), None)


class TestCheckFieldAssociation(helpers.TestHandler):
    _handler = admin.field.FieldInstance

    @inlineCallbacks
    def build_chain(self):
        """
        Build a field chain A -> B -> C (A is the top fieldgroup, B a fieldgroup
        child of A, C a field child of B) and return their ids.
        """
        step_id = yield get_id_of_first_step_of_questionnaire('default')

        values = helpers.get_dummy_field(type='fieldgroup')
        values['instance'] = 'instance'
        values['step_id'] = step_id
        a = yield create_field(1, values, 'en')

        values = helpers.get_dummy_field(type='fieldgroup')
        values['instance'] = 'instance'
        values['fieldgroup_id'] = a['id']
        b = yield create_field(1, values, 'en')

        values = helpers.get_dummy_field()
        values['instance'] = 'instance'
        values['fieldgroup_id'] = b['id']
        c = yield create_field(1, values, 'en')

        return a['id'], b['id'], c['id']

    @inlineCallbacks
    def test_rejects_cycle_at_any_depth(self):
        """
        Reparenting top fieldgroup A under its grandchild C would create a
        cycle (A -> C -> B -> A) and must be rejected.
        """
        a, b, c = yield self.build_chain()

        request = helpers.get_dummy_field()
        request['id'] = a
        request['fieldgroup_id'] = c

        yield self.assertFailure(run_check_field_association(1, request),
                                 errors.InputValidationError)

    @inlineCallbacks
    def test_terminates_on_preexisting_cycle(self):
        """
        If the stored field tree already contains a cycle, the guard must still
        terminate instead of hanging the worker thread.
        """
        a, b, c = yield self.build_chain()

        # Corrupt the stored tree into a cycle A -> B -> A.
        yield force_fieldgroup(a, b)

        # Associating a brand-new field under A must terminate (and not raise,
        # since the new field is not part of the existing cycle).
        request = helpers.get_dummy_field()
        request['id'] = 'new-field-id'
        request['fieldgroup_id'] = a

        yield run_check_field_association(1, request)

    test_terminates_on_preexisting_cycle.timeout = 30

    @inlineCallbacks
    def test_rejects_cycle_with_forged_empty_id(self):
        """
        On the update path the field identity is the URL field_id, not the
        client-supplied request['id']. Sending an empty id while reparenting A
        under its direct child B forms a short 2-node cycle that the depth
        bound alone would not catch and must still be detected.
        """
        a, b, c = yield self.build_chain()

        request = helpers.get_dummy_field()
        request['id'] = ''
        request['fieldgroup_id'] = b

        yield self.assertFailure(run_check_field_association(1, request, a),
                                 errors.InputValidationError)

    @inlineCallbacks
    def test_rejects_reparenting_subtree_beyond_max_depth(self):
        """
        Reparenting the top fieldgroup A (which carries the subtree A -> B -> C)
        under a fresh root would yield R -> A -> B -> C, exceeding the maximum
        nesting depth, and must be rejected even though R's own chain is shallow.
        """
        a, b, c = yield self.build_chain()

        step_id = yield get_id_of_first_step_of_questionnaire('default')
        values = helpers.get_dummy_field(type='fieldgroup')
        values['instance'] = 'instance'
        values['step_id'] = step_id
        r = yield create_field(1, values, 'en')

        request = helpers.get_dummy_field()
        request['id'] = ''
        request['fieldgroup_id'] = r['id']

        yield self.assertFailure(run_check_field_association(1, request, a),
                                 errors.InputValidationError)


class TestTemplateSerializationDepth(helpers.TestHandler):
    @inlineCallbacks
    def make_template(self):
        values = helpers.get_dummy_field(type='fieldgroup')
        values['instance'] = 'template'
        template = yield create_field(1, values, 'en')
        return template['id']

    @inlineCallbacks
    def add_reference(self, fieldgroup_id, template_id):
        values = helpers.get_dummy_field()
        values['instance'] = 'reference'
        values['fieldgroup_id'] = fieldgroup_id
        values['template_id'] = template_id
        yield create_field(1, values, 'en')

    @inlineCallbacks
    def test_template_cycle_does_not_exhaust_recursion(self):
        """
        Two templates referencing each other via template_id form a cycle whose
        nesting is invisible to the fieldgroup_id depth bound. Serializing them
        with template expansion (as the public API does) must terminate instead
        of recursing until the interpreter recursion limit crashes the worker.
        """
        t1 = yield self.make_template()
        t2 = yield self.make_template()

        yield self.add_reference(t1, t2)
        yield self.add_reference(t2, t1)

        # Must not raise RecursionError
        yield serialize_field_with_templates(1, t1)

    @inlineCallbacks
    def test_deep_template_chain_does_not_exhaust_recursion(self):
        """
        A long chain of templates each referencing the next keeps every
        fieldgroup_id chain shallow yet nests arbitrarily deep through
        template_id; serialization must stay bounded.
        """
        top = yield self.make_template()
        prev = top
        for _ in range(200):
            nxt = yield self.make_template()
            yield self.add_reference(prev, nxt)
            prev = nxt

        # Must not raise RecursionError
        yield serialize_field_with_templates(1, top)


class TestFieldOptions(helpers.TestHandler):
    _handler = admin.field.FieldOptionsCollection

    @inlineCallbacks
    def create_selectbox(self):
        values = helpers.get_dummy_field('selectbox')
        values['instance'] = 'instance'
        values['step_id'] = yield get_id_of_first_step_of_questionnaire('default')
        field = yield create_field(1, values, 'en')
        return field

    @inlineCallbacks
    def test_get_exports_id_and_labels(self):
        field = yield self.create_selectbox()

        handler = self.request(role='admin')
        response = yield handler.get(field['id'])

        lines = response.splitlines()
        self.assertEqual(lines[0], 'id,en')
        self.assertEqual(lines[1:], ['%s,%s' % (o['id'], o['label']) for o in field['options']])

    @inlineCallbacks
    def test_post_adds_and_updates(self):
        field = yield self.create_selectbox()
        first, second = field['options']
        new_id = '3f5c1d2e-0000-4000-8000-000000000001'

        body = 'id,en\n%s,Renamed\n,Generated\n%s,Chosen\n' % (first['id'], new_id)
        response = yield self.request(body, role='admin').post(field['id'])

        self.assertEqual([o['label'] for o in response['options']],
                         ['Renamed', 'skrilx is here', 'Generated', 'Chosen'])
        self.assertEqual(response['options'][0]['id'], first['id'])
        self.assertEqual(response['options'][0]['score_points'], first['score_points'])
        self.assertEqual(response['options'][3]['id'], new_id)
        self.assertEqual(response['options'][2]['score_type'], 'none')

    @inlineCallbacks
    def test_put_replaces_in_the_order_of_the_file(self):
        field = yield self.create_selectbox()
        first, second = field['options']

        field['attrs']['default']['value'] = first['id']
        yield self.request(field, role='admin', handler_cls=admin.field.FieldInstance).put(field['id'])

        body = 'id,en\n,New\n%s,Kept\n' % second['id']
        response = yield self.request(body, role='admin').put(field['id'])

        self.assertEqual([o['label'] for o in response['options']], ['New', 'Kept'])
        self.assertEqual(response['options'][1]['id'], second['id'])
        self.assertEqual(response['attrs']['default']['value'], '')

        # Replacing again with the same file gives the same list
        body = 'id,en\n%s,New\n%s,Kept\n' % (response['options'][0]['id'], second['id'])
        again = yield self.request(body, role='admin').put(field['id'])
        self.assertEqual(again['options'], response['options'])

    @inlineCallbacks
    def test_delete_takes_away_every_option(self):
        field = yield self.create_selectbox()

        response = yield self.request(role='admin').delete(field['id'])
        self.assertEqual(response['options'], [])

    @inlineCallbacks
    def test_rejects_invalid_files(self):
        field = yield self.create_selectbox()
        other = yield self.create_selectbox()

        for body in ['',
                     'label,en\n,A\n',
                     'id\n,A\n',
                     'id,xx\n,A\n',
                     'id,en,en\n,A,B\n',
                     'id,en\n,A,B\n',
                     'id,en\nnot-a-uuid,A\n',
                     'id,en\n%s,\n' % field['options'][0]['id'],
                     'id,en\n%s,A\n%s,B\n' % (field['options'][0]['id'], field['options'][0]['id']),
                     'id,en\n%s,A\n' % other['options'][0]['id'],
                     b'id,en\n,\xff\n']:
            yield self.assertFailure(self.request(body, role='admin').put(field['id']), errors.InputValidationError)

        response = yield self.request(role='admin').get(field['id'])
        self.assertEqual(len(response.splitlines()), 3)

    @inlineCallbacks
    def test_rejects_questions_without_options(self):
        values = helpers.get_dummy_field('inputbox')
        values['instance'] = 'instance'
        values['options'] = []
        values['step_id'] = yield get_id_of_first_step_of_questionnaire('default')
        field = yield create_field(1, values, 'en')

        yield self.assertFailure(self.request(role='admin').delete(field['id']), errors.InputValidationError)


class TestFieldLastOption(helpers.TestHandler):
    _handler = admin.field.FieldInstance

    @inlineCallbacks
    def test_put_without_options_takes_them_away(self):
        values = helpers.get_dummy_field('selectbox')
        values['instance'] = 'instance'
        values['step_id'] = yield get_id_of_first_step_of_questionnaire('default')
        field = yield create_field(1, values, 'en')

        field['options'] = []
        response = yield self.request(field, role='admin').put(field['id'])
        self.assertEqual(response['options'], [])
