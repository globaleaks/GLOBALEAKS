import copy
import csv
import io
import re

from sqlalchemy.sql.expression import not_

from globaleaks import models
from globaleaks.handlers.base import BaseHandler, content_disposition_attachment
from globaleaks.handlers.public import db_get_languages, serialize_field, trigger_map
from globaleaks.models import fill_localized_keys
from globaleaks.orm import db_add, db_get, db_del, transact, tw
from globaleaks.rest import errors, requests
from globaleaks.state import State


# Maximum supported fieldgroup nesting depth. Field trees are serialized
# recursively (see serialize_field); without an upper bound an admin could
# persist a chain deep enough to exhaust the interpreter recursion limit and
# crash every serialization of the questionnaire (public submission render,
# schema archival, admin export). Real questionnaires nest a couple of levels;
# this bound stays well within that while remaining far below the recursion limit.
MAX_FIELD_GROUP_NESTING = 3


def db_create_option_trigger(session, tid, option_id, type, object_id, sufficient):
    """
    Transaction for creating an option trigger

    :param session: An ORM session
    :param tid: The tenant ID
    :param option_id: The option id
    :param type: The trigger type
    :param object_id: The object to be connected to the trigger
    :param sufficient: A boolean indicating if the condition is sufficient
    """
    # Authorize: the referenced option must belong to the requesting tenant
    db_get(session,
           models.FieldOption,
           (models.FieldOption.id == option_id,
            models.FieldOption.field_id == models.Field.id,
            models.Field.tid == tid))

    o = trigger_map[type]()
    o.option_id = option_id
    o.object_id = object_id
    o.sufficient = sufficient
    session.add(o)


def db_reset_option_triggers(session, type, object_id):
    """
    Transaction for resetting every option trigger set on the specified object

    :param session: An ORM session
    :param type: The type of trigger to be reset
    :param object_id: The object on which reset the triggers
    """
    m = trigger_map[type]
    db_del(session, m, m.object_id == object_id)


def db_update_fieldoption(session, field_id, fieldoption_id, option_dict, language, idx):
    """
    Transaction to update a field option

    :param session: An ORM session
    :param field_id: The field ID of the field on which the option is set
    :param fieldoption_id: The option ID
    :param option_dict: The option configuration
    :param language: The language of the request
    :param idx: The order index with reference to the other options set
    :return: The serialized descriptor of the option
    """
    option_dict['fieldoption_id'] = fieldoption_id
    option_dict['field_id'] = field_id
    option_dict['idx'] = idx

    fill_localized_keys(option_dict, models.FieldOption.localized_keys, language)

    o = None
    if fieldoption_id is not None:
        o = session.query(models.FieldOption) \
                   .filter(models.FieldOption.id == fieldoption_id,
                           models.FieldOption.field_id == field_id).one_or_none()

    if o is None:
        o = db_add(session, models.FieldOption, option_dict)
    else:
        o.update(option_dict)

    o.order = idx

    return o.id


def db_update_fieldoptions(session, field_id, options, language):
    """
    Transaction to update a set of options at once

    :param session: An ORM session
    :param field_id: The field on which the options are set
    :param options: The list of options to be updated
    :param language: The language of the request
    """
    options_ids = [db_update_fieldoption(session, field_id, option['id'], option, language, idx) for idx, option in enumerate(options)]

    ids = [id for (id,) in session.query(models.FieldOption.id).filter(
        models.FieldOption.field_id == field_id,
        not_(models.FieldOption.id.in_(options_ids))
    ).all()]

    db_del(session,
           models.FieldOption,
           models.FieldOption.id.in_(ids))

    db_reset_default_option(session, field_id, options_ids)


def db_reset_default_option(session, field_id, options_ids):
    """
    Transaction to forget the default option of a field once it is no longer among its options

    :param session: An ORM session
    :param field_id: The field on which the options are set
    :param options_ids: The IDs of the options the field keeps
    """
    attr = session.query(models.FieldAttr) \
                  .filter(models.FieldAttr.field_id == field_id,
                          models.FieldAttr.name == 'default').one_or_none()

    if attr is not None and attr.value and attr.value not in options_ids:
        attr.value = ''


# The question types whose answer is chosen among options
OPTION_FIELD_TYPES = ('checkbox', 'selectbox', 'multichoice')


def db_get_field_with_options(session, tid, field_id):
    """
    Transaction to retrieve a question that owns its options

    :param session: An ORM session
    :param tid: The tenant ID
    :param field_id: The ID of the question
    :return: The question
    """
    field = db_get(session,
                   models.Field,
                   (models.Field.tid == tid,
                    models.Field.id == field_id))

    # A reference shows the options of its template, and only the template can change them
    if field.instance == 'reference' or field.type not in OPTION_FIELD_TYPES:
        raise errors.InputValidationError("The question has no options of its own")

    return field


def db_get_fieldoptions(session, field_id):
    return session.query(models.FieldOption) \
                  .filter(models.FieldOption.field_id == field_id) \
                  .order_by(models.FieldOption.order).all()


def fieldoptions_to_csv(options, languages):
    """
    Write the options of a question as a CSV: the id followed by a label for each language

    :param options: The options in their order
    :param languages: The languages enabled on the site
    :return: The CSV text
    """
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(['id'] + languages)
    for option in options:
        writer.writerow([option.id] + [option.label.get(lang, '') for lang in languages])

    return out.getvalue()


def parse_fieldoptions_csv(content, languages):
    """
    Read the options of a question from a CSV written as the export does

    The header is the column id followed by languages enabled on the site; an empty id
    asks for a new one, a given id must be a UUID and appear once.

    :param content: The bytes of the file
    :param languages: The languages enabled on the site
    :return: A list of (id, labels) in the order of the file
    """
    try:
        text = content.decode('utf-8')
    except UnicodeDecodeError:
        raise errors.InputValidationError("The file is not encoded in UTF-8")

    reader = csv.reader(io.StringIO(text, newline=''))

    header = None
    options = []
    seen = set()

    try:
        for row in reader:
            if not any(cell.strip() for cell in row):
                continue

            if header is None:
                header = [cell.strip() for cell in row]
                langs = header[1:]
                if header[0] != 'id' or not langs:
                    raise errors.InputValidationError("The header must be id followed by language codes")

                if len(set(langs)) != len(langs):
                    raise errors.InputValidationError("A language appears twice in the header")

                unknown = [lang for lang in langs if lang not in languages]
                if unknown:
                    raise errors.InputValidationError("Languages not enabled on the site: %s" % ', '.join(unknown))

                continue

            line = reader.line_num
            if len(row) != len(header):
                raise errors.InputValidationError("Line %d has %d columns instead of %d" % (line, len(row), len(header)))

            option_id = row[0].strip()
            if option_id:
                if not re.match(requests.uuid_regexp, option_id):
                    raise errors.InputValidationError("Line %d: the id is not a UUID" % line)

                if option_id in seen:
                    raise errors.InputValidationError("Line %d: the id appears twice" % line)

                seen.add(option_id)

            labels = {lang: value.strip() for lang, value in zip(langs, row[1:])}
            if not any(labels.values()):
                raise errors.InputValidationError("Line %d has no label" % line)

            options.append((option_id, labels))
    except csv.Error as e:
        raise errors.InputValidationError("Line %d: %s" % (reader.line_num, e))

    if header is None:
        raise errors.InputValidationError("The file is empty")

    return options


def db_load_fieldoptions(session, tid, field_id, content, replace):
    """
    Transaction to load the options of a question from a CSV

    The options of the file whose id the question already has get the labels of the file,
    keeping everything else; the others are added with the id of the file or a new one.
    Replacing, the file is the whole list of options, in its order; otherwise the new
    options follow the ones of the question.

    :param session: An ORM session
    :param tid: The tenant ID
    :param field_id: The ID of the question
    :param content: The bytes of the CSV
    :param replace: True to replace the options of the question, False to add to them
    :return: The question
    """
    field = db_get_field_with_options(session, tid, field_id)
    rows = parse_fieldoptions_csv(content, db_get_languages(session, tid))

    current = db_get_fieldoptions(session, field.id)
    by_id = {option.id: option for option in current}

    # The options table is shared by every question of every site:
    # an id already in use elsewhere cannot be taken
    foreign = [option_id for option_id, _ in rows if option_id and option_id not in by_id]
    if foreign and session.query(models.FieldOption.id).filter(models.FieldOption.id.in_(foreign)).first():
        raise errors.InputValidationError("An id of the file belongs to another question")

    order = [] if replace else [option.id for option in current]

    for option_id, labels in rows:
        option = by_id.get(option_id)
        if option is None:
            option = models.FieldOption()
            if option_id:
                option.id = option_id
            option.field_id = field.id
            option.label = {}
            option.hint1 = {}
            option.hint2 = {}
            option.score_type = 'none'
            option.trigger_receiver = []
            session.add(option)
            session.flush()
            by_id[option.id] = option
            order.append(option.id)
        elif replace:
            order.append(option.id)

        option.label = {**option.label, **labels}

    for idx, option_id in enumerate(order):
        by_id[option_id].order = idx

    if replace:
        db_del(session,
               models.FieldOption,
               (models.FieldOption.field_id == field.id,
                not_(models.FieldOption.id.in_(order))))

        db_reset_default_option(session, field.id, order)

    return field


def db_reset_fieldoptions(session, tid, field_id):
    """
    Transaction to take away every option of a question

    :param session: An ORM session
    :param tid: The tenant ID
    :param field_id: The ID of the question
    :return: The question
    """
    field = db_get_field_with_options(session, tid, field_id)

    db_del(session, models.FieldOption, models.FieldOption.field_id == field.id)

    db_reset_default_option(session, field.id, [])

    return field


@transact
def export_fieldoptions(session, tid, field_id):
    field = db_get_field_with_options(session, tid, field_id)

    return fieldoptions_to_csv(db_get_fieldoptions(session, field.id), db_get_languages(session, tid))


@transact
def load_fieldoptions(session, tid, field_id, content, replace, language):
    field = db_load_fieldoptions(session, tid, field_id, content, replace)
    session.flush()
    session.expire_all()

    return serialize_field(session, tid, field, language)


@transact
def reset_fieldoptions(session, tid, field_id, language):
    field = db_reset_fieldoptions(session, tid, field_id)
    session.flush()
    session.expire_all()

    return serialize_field(session, tid, field, language)


def db_update_fieldattr(session, field_id, attr_name, attr_dict, language):
    """
    Transaction for updating a fieldattr

    :param session: An ORM session
    :param field_id: The field on which the attribute is configured
    :param attr_name: The attribute name
    :param attr_dict: The attribute configuration
    :param language: The language of the request
    :return: The ID of the attribute
    """
    attr_dict['name'] = attr_name
    attr_dict['field_id'] = field_id

    if attr_dict['type'] == 'localized' and language is not None:
        fill_localized_keys(attr_dict, ['value'], language)

    o = session.query(models.FieldAttr) \
               .filter(models.FieldAttr.field_id == field_id,
                       models.FieldAttr.name == attr_name).one_or_none()

    if o is None:
        o = db_add(session, models.FieldAttr, attr_dict)
    else:
        o.update(attr_dict)

    return o.name


def db_update_fieldattrs(session, field_id, field_attrs, language):
    """
    Transaction to update a set of fieldattrs at once

    :param session: An ORM session
    :param field_id: The field on which the fieldattrs are set
    :param field_attrs: The list of fieldattrs to be updated
    :param language: The language of the request
    """
    attrs_names = [db_update_fieldattr(session, field_id, attr_name, attr, language) for attr_name, attr in field_attrs.items()]

    if not attrs_names:
        return

    session.query(models.FieldAttr) \
           .filter(models.FieldAttr.field_id == field_id,
                   not_(models.FieldAttr.name.in_(attrs_names))) \
           .delete(synchronize_session=False)


def db_field_subtree_height(session, tid, root_id, cap):
    """
    Return the height (number of levels, root included) of the field subtree
    rooted at root_id, capped at cap + 1 and safe against pre-existing cycles.

    A field with no children has height 1; an empty/None root has height 1.

    :param session: The ORM session
    :param tid: The tenant ID
    :param root_id: The id of the subtree root
    :param cap: The maximum height worth computing
    """
    if not root_id:
        return 1

    height = 0
    visited = set()
    level = {root_id}
    while level and height <= cap:
        height += 1
        visited |= level
        rows = session.query(models.Field.id).filter(
            models.Field.tid == tid,
            models.Field.fieldgroup_id.in_(level)).all()
        level = {r[0] for r in rows if r[0] not in visited}

    return height


def check_field_association(session, tid, request, field_id=None):
    """
    Transaction to check consistency of field association

    :param session: The ORM session
    :param tid: The tenant ID
    :param request: The request data to be verified
    :param field_id: The authoritative id of the field being updated, if any
    """
    if request.get('fieldgroup_id', '') and session.query(models.Field).filter(
            models.Field.id == request['fieldgroup_id'],
            models.Field.tid != tid).count():
        raise errors.InputValidationError

    if request.get('template_id', '') and session.query(models.Field).filter(
            models.Field.id == request['template_id'],
            not_(models.Field.tid.in_({1, tid}))).count():
        raise errors.InputValidationError

    if request.get('template_override_id', '') and session.query(models.Field).filter(
            models.Field.id == request['template_override_id'],
            not_(models.Field.tid.in_({1, tid}))).count():
        raise errors.InputValidationError

    if request.get('step_id', '') and session.query(models.Step).filter(
            models.Step.id == request['step_id'],
            models.Questionnaire.id == models.Step.questionnaire_id,
            models.Questionnaire.tid != tid).count():
        raise errors.InputValidationError

    option_ids = [t['option'] for t in request.get('triggered_by_options', []) if t.get('option')]
    if option_ids and session.query(models.FieldOption).filter(
            models.FieldOption.id.in_(option_ids),
            models.FieldOption.field_id == models.Field.id,
            models.Field.tid != tid).count():
        raise errors.InputValidationError

    if request.get('fieldgroup_id', ''):
        # The authoritative identity of the field being (re)associated is the
        # field_id from the URL on update; request['id'] may be empty or forged.
        node_id = field_id or request.get('id', '')

        # Walk the ancestor chain upward from the new parent, counting its depth
        # and rejecting any association that would close a cycle back onto the
        # field itself.
        ancestor = request['fieldgroup_id']
        ancestors = 0
        seen = set()
        while ancestor:
            if node_id and ancestor == node_id:
                raise errors.InputValidationError("Provided field association would cause recursion loop")
            if ancestor in seen:  # pre-existing cycle in stored data: stop, don't hang
                break
            seen.add(ancestor)
            ancestors += 1
            ancestor = session.query(models.Field.fieldgroup_id) \
                              .filter(models.Field.id == ancestor).scalar()

        # Re-parenting moves the field together with its whole descendant
        # subtree; the resulting nesting is the depth above the new parent plus
        # the height of that subtree. Bound it so a deep tree cannot crash the
        # recursive serialization.
        subtree_height = db_field_subtree_height(session, tid, node_id, MAX_FIELD_GROUP_NESTING)
        if ancestors + subtree_height > MAX_FIELD_GROUP_NESTING:
            raise errors.InputValidationError("Provided field association would exceed the maximum nesting depth")


def db_get_field(session, tid, field_id, language=None, data=None, serialize_templates=False):
    field = db_get(session,
                   models.Field,
                   (models.Field.tid == tid,
                    models.Field.id == field_id))

    return serialize_field(session, tid, field, language, data, serialize_templates)


def db_create_field(session, tid, request, language):
    """
    Transaction for creating a field

    :param session: An ORM session
    :param tid: The tenant ID
    :param request: The request data
    :param language: The language of the request
    :return: The created field
    """
    request['tid'] = tid

    fill_localized_keys(request, models.Field.localized_keys, language)

    check_field_association(session, tid, request)

    if not request.get('template_id'):
        field = db_add(session, models.Field, request)

        attrs = request.get('attrs')
        if not attrs:
            attrs = copy.deepcopy(State.field_attrs.get(field.type, {}))

        options = request.get('options')

        db_update_fieldattrs(session, field.id, attrs, language)
        db_update_fieldoptions(session, field.id, options, language)

        for trigger in request.get('triggered_by_options', []):
            db_create_option_trigger(session, tid, trigger['option'], 'field', field.id, trigger.get('sufficient', True))
    else:
        if request['template_id'] == 'whistleblower_identity':
            if request.get('step_id', '') == '':
                raise errors.InputValidationError("Cannot associate whistleblower identity field to a fieldgroup")

            q_id = session.query(models.Questionnaire.id).join(models.Step).filter(
                models.Step.id == request['step_id']
            ).scalar()

            field = session.query(models.Field) \
                           .filter(models.Field.template_id == 'whistleblower_identity',
                                   models.Field.step_id == models.Step.id,
                                   models.Step.questionnaire_id == q_id).one_or_none()

            if field is not None:
                raise errors.InputValidationError("Whistleblower identity field already present")

        field = db_add(session, models.Field, request)

        template = session.query(models.Field).filter(models.Field.id == request['template_id']).one()

        field.label = template.label
        field.description = template.description
        field.hint = template.hint
        field.placeholder = template.placeholder

        attrs = request.get('attrs')
        if not attrs:
            attrs = copy.deepcopy(State.field_attrs.get(field.template_id, {}))

        db_update_fieldattrs(session, field.id, attrs, None)

    for c in request.get('children', []):
        c['tid'] = field.tid
        c['fieldgroup_id'] = field.id
        db_create_field(session, tid, c, language)

    return field


@transact
def create_field(session, tid, request, language):
    """
    Transaction for creating a field

    :param session: An ORM session
    :param tid: The tenant ID
    :param request: The request data
    :param language: The language of the request
    :return: The serializated descriptor of the created field
    """
    field = db_create_field(session, tid, request, language)

    return serialize_field(session, tid, field, language)


def db_update_field(session, tid, field_id, request, language):
    """
    Transaction for updating a field

    :param session: An ORM session
    :param tid: The tenant ID
    :param field_id: The ID of the object to be updated
    :param request: The request data
    :param language: The language of the request
    :return: The updated field
    """
    field = db_get(session,
                   models.Field,
                   (models.Field.tid == tid,
                    models.Field.id == field_id))

    check_field_association(session, tid, request, field_id)

    fill_localized_keys(request, models.Field.localized_keys, language)

    if field.instance != 'reference' or field.template_id == 'whistleblower_identity':
        db_update_fieldattrs(session, field.id, request['attrs'], language)

    db_reset_option_triggers(session, 'field', field.id)

    for trigger in request.get('triggered_by_options', []):
        db_create_option_trigger(session, tid, trigger['option'], 'field', field.id, trigger.get('sufficient', True))

    if field.instance != 'reference':
        db_update_fieldoptions(session, field.id, request['options'], language)

        # full update
        field.update(request)

    else:
        # partial update
        field.update({
            'label': request['label'],
            'hint': request['hint'],
            'description': request['description'],
            'placeholder': request['placeholder'],
            'template_override_id': request['template_override_id'],
            'x': request['x'],
            'y': request['y'],
            'width': request['width'],
            'required': request['required']
        })

    return field


@transact
def update_field(session, tid, field_id, field, language):
    """
    Transaction for updating a field
    :param session: An ORM session
    :param tid: The tenant ID
    :param field_id: A field ID of the field to be updated
    :param field: A descriptor of field configuration
    :param language: The language of the request
    :return: The serialized descriptor of the updated field
    """
    field = db_update_field(session, tid, field_id, field, language)

    return serialize_field(session, tid, field, language)


@transact
def delete_field(session, tid, field_id):
    """
    Transaction to delete a field

    :param session: An ORM session
    :param tid: The tenant ID
    :param field_id: The id of the field to be deleted
    """
    field = db_get(session,
                   models.Field,
                   (models.Field.tid == tid,
                    models.Field.id == field_id))

    if field.instance == 'template' and session.query(models.Field).filter(models.Field.tid == tid, models.Field.template_id == field.id).count():
        raise errors.InputValidationError("Cannot remove the field template as it is used by one or more questionnaires")

    session.delete(field)


@transact
def get_fieldtemplate_list(session, tid, language):
    """
    Transaction to retrieve the list of the field templates defined on a tenant

    :param session: An ORM session
    :param tid: The tenant ID on which perform the lookup
    :param language: The language of the request
    :return: The list of serialized field template descriptors
    """
    templates = session.query(models.Field).filter(models.Field.tid.in_({1, tid}),
                                                   models.Field.instance == 'template',
                                                   models.Field.fieldgroup_id.is_(None))

    return [serialize_field(session, tid, f, language) for f in templates]


class FieldTemplatesCollection(BaseHandler):
    check_roles = 'admin'
    invalidate_cache = True

    def get(self):
        """
        Return a list of all the fields templates.
        """
        return get_fieldtemplate_list(self.request.tid, self.request.language)

    def post(self):
        """
        Create a field template.
        """
        if self.request.multilang:
            language = None
            validator = requests.AdminFieldDescRaw
        else:
            language = self.request.language
            validator = requests.AdminFieldDesc

        request = self.validate_request(self.request.content.read(), validator)

        request['instance'] = 'template'
        for k in ['fieldgroup_id', 'step_id', 'template_id', 'template_override_id', 'triggered_by_options']:
            del request[k]

        return create_field(self.request.tid, request, language)


class FieldTemplateInstance(BaseHandler):
    check_roles = 'admin'
    invalidate_cache = True

    def get(self, field_id):
        """
        Export field template
        """
        return tw(db_get_field, self.request.tid, field_id, None)

    def put(self, field_id):
        """
        Update a field template
        """
        request = self.validate_request(self.request.content.read(),
                                        requests.AdminFieldDesc)

        return update_field(self.request.tid,
                            field_id,
                            request,
                            self.request.language)

    def delete(self, field_id):
        """
        Delete a field template.
        """
        return delete_field(self.request.tid, field_id)


class FieldsCollection(BaseHandler):
    check_roles = 'admin'
    invalidate_cache = True

    def post(self):
        """
        Create a field.
        """
        request = self.validate_request(self.request.content.read(),
                                        requests.AdminFieldDesc)

        return create_field(self.request.tid,
                            request,
                            self.request.language)


class FieldInstance(BaseHandler):
    check_roles = 'admin'
    invalidate_cache = True

    def put(self, field_id):
        """
        Update a field.
        """
        request = self.validate_request(self.request.content.read(),
                                        requests.AdminFieldDesc)

        return update_field(self.request.tid,
                            field_id,
                            request,
                            self.request.language)

    def delete(self, field_id):
        """
        Delete a field.
        """
        return delete_field(self.request.tid, field_id)


class FieldOptionsCollection(BaseHandler):
    """
    The options of a question as a CSV: id followed by a label for each language
    """
    check_roles = 'admin'
    invalidate_cache = True

    def get(self, field_id):
        """
        Export the options
        """
        def write(content):
            self.request.setHeader(b'Content-Type', b'text/csv; charset=utf-8')
            self.request.setHeader(b'Content-Disposition', content_disposition_attachment('options.csv'))
            return content

        return export_fieldoptions(self.request.tid, field_id).addCallback(write)

    def post(self, field_id):
        """
        Add the options of the file to the ones of the question
        """
        return load_fieldoptions(self.request.tid, field_id, self.request.content.read(), False, self.request.language)

    def put(self, field_id):
        """
        Replace the options of the question with the ones of the file
        """
        return load_fieldoptions(self.request.tid, field_id, self.request.content.read(), True, self.request.language)

    def delete(self, field_id):
        """
        Take away every option of the question
        """
        return reset_fieldoptions(self.request.tid, field_id, self.request.language)
