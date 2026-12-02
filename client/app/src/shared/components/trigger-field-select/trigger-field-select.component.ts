import {Component, computed, input, model} from "@angular/core";
import {FormsModule} from "@angular/forms";
import {NgLabelTemplateDirective, NgOptionTemplateDirective, NgSelectComponent} from "@ng-select/ng-select";
import {TranslatePipe} from "@ngx-translate/core";
import {ParsedFields} from "@app/models/component-model/parsedFields";
import {TriggerEntry, TriggerItem} from "@app/models/component-model/trigger-field";

@Component({
    selector: "src-trigger-field-select",
    templateUrl: "./trigger-field-select.component.html",
    standalone: true,
    imports: [FormsModule, NgSelectComponent, NgLabelTemplateDirective, NgOptionTemplateDirective, TranslatePipe]
})
export class TriggerFieldSelectComponent {
  readonly parsedFields = input.required<ParsedFields>();
  readonly excludeId = input<string>("");
  readonly labelForId = input<string>("");
  readonly value = model<string>("");

  readonly items = computed<TriggerItem[]>(() => {
    const parsedFields = this.parsedFields();
    const exclude = this.excludeId();
    const labels = parsedFields.trigger_labels || {};

    const entries: TriggerEntry[] = parsedFields.trigger_entries ||
      parsedFields.fields.map((field): TriggerEntry => ({type: "field", id: field.id, title: field.label, depth: 0, fields: []}));

    return entries
      .filter(entry => entry.type === "field" ? entry.id !== exclude : entry.fields.some(id => id !== exclude))
      .map(entry => ({
        ...entry,
        label: labels[entry.id]?.label || entry.title,
        path: labels[entry.id]?.path || "",
        disabled: entry.type !== "field"
      }));
  });

  search(term: string, item: TriggerItem): boolean {
    return item.type === "field" && item.label.toLowerCase().includes(term.toLowerCase());
  }
}
