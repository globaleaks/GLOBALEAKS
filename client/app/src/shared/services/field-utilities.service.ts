import {Injectable} from "@angular/core";
import {Option, WhistleblowerIdentity} from "@app/models/app/shared-public-model";
import {ParsedFields} from "@app/models/component-model/parsedFields";
import {TriggerEntry, TriggerLabel} from "@app/models/component-model/trigger-field";
import {Answers} from "@app/models/receiver/receiver-tip-data";
import {Step} from "@app/models/resolvers/questionnaire-model";
import {Children} from "@app/models/whistleblower/wb-tip-data";
import {Constants} from "@app/shared/constants/constants";

@Injectable({
  providedIn: "root"
})
export class FieldUtilitiesService {

  parseQuestionnaire(questionnaire: any, parsedFields: ParsedFields) {
    questionnaire.steps.forEach((step: Step)=> {
      parsedFields = this.parseFields(step.children, parsedFields);
    });

    return parsedFields;
  }

  underscore(s: string) {
    return s.replace(new RegExp("-", "g"), "_");
  }

  fieldFormName(id: string) {
    return "fieldForm_" + this.underscore(id);
  }

  getValidator(field: any) {
    const validators: any = {
      "custom": field.attrs.regexp ? field.attrs.regexp.value : "",
      "none": "",
      "email": Constants.emailRegexp,
      "number": Constants.numberRegexp,
      "phonenumber": Constants.phoneNumberRegexp,
    };

    if (field.attrs.input_validation) {
      return validators[field.attrs.input_validation.value];
    } else {
      return "";
    }
  }

  getClass(field: any, row_length: number) {
    if (field.width !== 0) {
      return "col-md-" + field.width;
    }

    return "col-md-" + ((row_length > 12) ? 1 : (12 / row_length));
  }

  findField(answers_obj: any, field_id: any): any {
    let r;

    for (const key in answers_obj) {
      if (key === field_id) {
        return answers_obj[key][0];
      }

      if (Object.prototype.hasOwnProperty.call(answers_obj, key) && Array.isArray(answers_obj[key]) && answers_obj[key].length > 0) {
        r = this.findField(answers_obj[key][0], field_id);
        if (typeof r !== "undefined") {
          return r;
        }
      }
    }
    return r;
  }

  splitRows(fields: Children[]) {
    const rows: any = [];
    let y: number | null = null;

    fields.forEach(function (f: Children) {
      if (y !== f.y) {
        y = f.y;
        rows.push([]);
      }

      rows[rows.length - 1].push(f);
    });
    return rows;
  }

  // A question answered with one option starts from its default, while that is still one of its options
  initialEntry(field: any): any {
    const option = field.attrs?.default?.value;
    if (["selectbox", "multichoice"].indexOf(field.type) > -1 && option && field.options.some((o: Option) => o.id === option)) {
      return {value: option};
    }

    return {};
  }

  updateAnswers(scope: any, parent: any, list: any, answers: any, partOfWhistleblowerIdentity: boolean) {
    let entry, option, i, j;

    partOfWhistleblowerIdentity = partOfWhistleblowerIdentity || (parent && parent.template_id === 'whistleblower_identity');

    list.forEach((field: any) => {
      if (this.isFieldTriggered(parent, field, scope.answers, scope.submission && scope.submission.submission.identity_provided, partOfWhistleblowerIdentity)) {
        if (!(field.id in answers)) {
          answers[field.id] = [this.initialEntry(field)];
        }
      } else {
        if (field.id in answers) {
          answers[field.id] = [{}];
        }
      }

      if (field.id in answers) {
        for (i = 0; i < answers[field.id].length; i++) {
          this.updateAnswers(scope, field, field.children, answers[field.id][i], partOfWhistleblowerIdentity);
        }
      } else {
        this.updateAnswers(scope, field, field.children, {}, partOfWhistleblowerIdentity);
      }

      if (!field.enabled) {
        return;
      }

      for (i = 0; i < answers[field.id].length; i++) {
        entry = answers[field.id][i];

        if (["inputbox", "textarea"].indexOf(field.type) > -1) {
          entry.required_status = (field.required || field.attrs.min_len.value > 0) && !entry["value"];
        } else if (field.type === "checkbox") {
          if (!field.required) {
            entry.required_status = false;
          } else {
            entry.required_status = true;
            for (j = 0; j < field.options.length; j++) {
              if (entry[field.options[j].id]) {
                entry.required_status = false;
                break;
              }
            }
          }
        } else if (["fileupload"].indexOf(field.type) > -1) {
          entry.required_status = field.required && (!scope.uploads[field.id] || !scope.uploads[field.id].flowJs.files.length);
        } else if (["voice"].indexOf(field.type) > -1) {
          entry.required_status = field.required && (!scope.uploads[field.id] || !scope.uploads[field.id].files.length);
        } else {
          entry.required_status = field.required && !entry["value"];
        }

        if (["checkbox", "selectbox", "multichoice"].indexOf(field.type) > -1) {
          // A checkbox accepts more than one answer at a time: the recipients
          // it triggers are the ones of every box ticked, taken together. The
          // fields answered with a single option contribute that option alone,
          // so the same sum leaves them unchanged.
          const triggered: string[] = [];

          for (j = 0; j < field.options.length; j++) {
            option = field.options[j];
            option.set = false;
            if (field.type === "checkbox") {
              if (entry[option.id]) {
                option.set = true;
              }
            } else {
              if (option.id === entry["value"]) {
                option.set = true;
              }
            }

            if (option.set) {
              if (option.block_submission) {
                scope.block_submission = true;
              }

              for (const receiver of option.trigger_receiver) {
                if (triggered.indexOf(receiver) === -1) {
                  triggered.push(receiver);
                }
              }
            }
          }

          if (scope.submission && triggered.length) {
            scope.submission.override_receivers = triggered;
          }
        }
      }
    });
  }

  onAnswersUpdate(scope: any) {
    scope.block_submission = false;

    if (!scope.questionnaire) {
      return;
    }

    if (scope.submission) {
      scope.submission.override_receivers = [];
    }

    scope.questionnaire.steps.forEach((step: any) => {
      step.enabled = this.isFieldTriggered(null, step, scope.answers, scope.submission && scope.submission.submission.identity_provided, false);
      this.updateAnswers(scope, step, step.children, scope.answers, false);
    });

    for (const key in scope.uploads) {
      if (!scope.uploads[key].field.enabled) {
        delete scope.uploads[key];
      }
    }

    if (scope.submission) {
      scope.submission.blocked = scope.block_submission;
    }
  }


  isFieldTriggered(parent: any, field: any, answers: Answers | WhistleblowerIdentity, identity_provided: boolean, partOfIdentityQuestion: boolean) {
    let count = 0;
    let i;

    field.enabled = false;

    if (parent !== null && !parent.enabled) {
      return false;
    }

    if (partOfIdentityQuestion && !identity_provided) {
      return false;
    }

    if (!field.triggered_by_options || field.triggered_by_options.length === 0) {
      field.enabled = true;
      return true;
    }

    for (i = 0; i < field.triggered_by_options.length; i++) {
      const trigger = field.triggered_by_options[i];
      const answers_field = this.findField(answers, trigger.field);
      if (typeof answers_field === "undefined") {
        continue;
      }

      if (trigger.option === answers_field.value ||
        Object.prototype.hasOwnProperty.call(answers_field, trigger.option) && answers_field[trigger.option]) {
        if (trigger.sufficient) {
          field.enabled = true;
          return true;
        }

        count += 1;
      }
    }

    if (count === field.triggered_by_options.length) {
      field.enabled = true;
      return true;
    }

    return false;
  }

  parseFields(fields: any, parsedFields: any) {
    fields.forEach((field: any) =>{
      parsedFields = this.parseField(field, parsedFields);
    });

    return parsedFields;
  }

  parseField(field: any, parsedFields: ParsedFields) {
    if (!Object.keys(parsedFields).length) {
      parsedFields.fields = [];
      parsedFields.fields_by_id = {};
      parsedFields.options_by_id = {};
    }

    if (["checkbox", "selectbox", "multichoice"].indexOf(field.type) > -1) {
      parsedFields.fields_by_id[field.id] = field;
      parsedFields.fields.push(field);
      field.options.forEach(function (option: Option) {
        parsedFields.options_by_id[option.id] = option;
      });

    } else if (field.type === "fieldgroup") {
      field.children.forEach((childField: any) => {
        this.parseField(childField, parsedFields);
      });
    }

    return parsedFields;
  }

  indexTriggerFields(roots: any[], rootType: "step" | "fieldgroup", parsedFields: ParsedFields): ParsedFields {
    const entries: TriggerEntry[] = [];
    const labels: Record<string, TriggerLabel> = {};
    const canTrigger = (field: any) => field.id in parsedFields.fields_by_id;
    const nameOf = (item: any) => (item.label || "").trim();
    const shortId = (id: string) => "[" + id.substring(0, 8) + "]";

    const walk = (container: any, type: "step" | "fieldgroup", position: number, depth: number, path: string[], parent: string): string[] => {
      const name = nameOf(container) || (type === "step" ? String(position) : "");
      const header: TriggerEntry = {type: type, id: container.id, title: name, depth: depth, fields: []};
      const children = [...(container.children || [])].sort((a: any, b: any) => (a.y - b.y) || (a.x - b.x));
      const containerPath = name ? [...path, name] : path;
      const closest = name || parent;
      const childDepth = name && type === "fieldgroup" ? depth + 1 : depth;

      const titles: Record<string, number> = {};
      children.filter(canTrigger).forEach((field: any) => titles[nameOf(field)] = (titles[nameOf(field)] || 0) + 1);

      const start = entries.length;
      if (name) {
        entries.push(header);
      }

      for (const child of children) {
        if (canTrigger(child)) {
          const title = nameOf(child);
          const label = !title ? shortId(child.id) : titles[title] > 1 ? title + " " + shortId(child.id) : title;

          entries.push({type: "field", id: child.id, title: label, depth: childDepth, fields: []});
          labels[child.id] = {
            label: closest ? label + " (" + closest + ")" : label,
            path: [...containerPath, label].join(" › ")
          };
          header.fields.push(child.id);
        } else if (child.type === "fieldgroup") {
          header.fields.push(...walk(child, "fieldgroup", 0, childDepth, containerPath, closest));
        }
      }

      if (!header.fields.length) {
        entries.length = start;
      }

      return header.fields;
    };

    roots.forEach((root, index) => walk(root, rootType, index + 1, 0, [], ""));

    const counts: Record<string, number> = {};
    Object.values(labels).forEach(label => counts[label.label] = (counts[label.label] || 0) + 1);
    Object.keys(labels).forEach(id => {
      if (counts[labels[id].label] > 1 && !labels[id].label.includes(shortId(id))) {
        labels[id].label += " " + shortId(id);
      }
    });

    parsedFields.trigger_entries = entries;
    parsedFields.trigger_labels = labels;

    return parsedFields;
  }
}
