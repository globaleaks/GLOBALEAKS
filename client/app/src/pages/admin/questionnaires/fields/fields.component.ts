import {Component, OnInit, inject, input, output} from "@angular/core";
import {NgForm, FormsModule} from "@angular/forms";
import {ListItemComponent} from "@app/shared/components/list-item/list-item.component";
import {NgbModal, NgbInputDatepicker, NgbTooltipModule} from "@ng-bootstrap/ng-bootstrap";
import {AddOptionHintComponent} from "@app/shared/modals/add-option-hint/add-option-hint.component";
import {AssignScorePointsComponent} from "@app/shared/modals/assign-score-points/assign-score-points.component";
import {DeleteConfirmationComponent} from "@app/shared/modals/delete-confirmation/delete-confirmation.component";
import {TriggerReceiverComponent} from "@app/shared/modals/trigger-receiver/trigger-receiver.component";
import {SearchInputComponent} from "@app/shared/components/search/search.component";
import {PaginationComponent} from "@app/shared/components/pagination/pagination.component";
import {FieldTemplatesResolver} from "@app/shared/resolvers/field-templates-resolver.service";
import {NodeResolver} from "@app/shared/resolvers/node.resolver";
import {FieldUtilitiesService} from "@app/shared/services/field-utilities.service";
import {HttpService} from "@app/shared/services/http.service";
import {UtilsService} from "@app/shared/services/utils.service";
import {Observable} from "rxjs";
import {Step} from "@app/models/resolvers/questionnaire-model";
import {ParsedFields} from "@app/models/component-model/parsedFields";
import {Field, fieldtemplatesResolverModel} from "@app/models/resolvers/field-template-model";
import {Children, Option, TriggeredByOption} from "@app/models/app/shared-public-model";
import {AuthenticationService} from "@app/services/helper/authentication.service";
import {DatePipe} from "@angular/common";
import {AddFieldComponent} from "../add-field/add-field.component";
import {AddFieldFromTemplateComponent} from "../add-field-from-template/add-field-from-template.component";
import {OrderByPipe} from "@app/shared/pipes/order-by.pipe";
import {TranslatePipe} from "@ngx-translate/core";

@Component({
    selector: "src-fields",
    templateUrl: "./fields.component.html",
    standalone: true,
    imports: [FormsModule, NgbInputDatepicker, NgbTooltipModule, AddFieldComponent, AddFieldFromTemplateComponent, DatePipe, OrderByPipe, TranslatePipe, ListItemComponent, SearchInputComponent, PaginationComponent]
})
export class FieldsComponent implements OnInit {
  private authenticationService = inject(AuthenticationService);
  private modalService = inject(NgbModal);
  nodeResolver = inject(NodeResolver);
  private httpService = inject(HttpService);
  private utilsService = inject(UtilsService);
  private fieldTemplates = inject(FieldTemplatesResolver);
  private fieldUtilities = inject(FieldUtilitiesService);

  readonly editField = input.required<NgForm>();
  readonly field = input.required<Children | Step | Field>();
  readonly fields = input<Children[] | Field[] | Step[]>();
  readonly type = input<string>();
  readonly step = input<Step>();
  readonly parsedFields = input.required<ParsedFields>();
  readonly deleted = output<string>();
  readonly updated = output<void>();
  custom = "custom";
  editing = false;
  openMinDate = false;
  openMaxDate = false;
  showAddTrigger = false;
  showAddQuestionFromTemplate = false;
  showAddQuestion = false;
  fieldIsMarkableSubjectToStats: boolean;
  fieldTemplatesData: fieldtemplatesResolverModel[];
  children: Children[] | Step[] | Field[];
  new_trigger: { field: string; option: string; sufficient: boolean } = {
    field: "",
    option: "",
    sufficient: false,
  };
  instance: string;

  // Beyond this many options the list is filtered and shown a page at a time
  readonly optionsPerPage = 20;
  optionsSearch = "";
  optionsPage = 1;

  ngOnInit(): void {
    if (Array.isArray(this.fieldTemplates.dataModel)) {
      this.fieldTemplatesData = this.fieldTemplates.dataModel;
    } else {
      this.fieldTemplatesData = [this.fieldTemplates.dataModel];
    }
    this.fieldIsMarkableSubjectToStats = this.isMarkableSubjectToStats(this.field());
    this.children = this.field().children;
  }

  saveField(field: Step | Field) {
    this.utilsService.assignUniqueOrderIndex(field.options);
    return this.httpService.requestUpdateAdminQuestionnaireField(field.id, field).subscribe((updated: Field) => {
      this.applyOptions(field, updated);
    });
  }

  // The new options get their id from the backend: without it they could
  // not be chosen as trigger and a further save would recreate them;
  // and the default is forgotten by the backend once its option is taken away
  private applyOptions(field: Step | Field, updated: Field) {
    field.options = updated.options;
    if ("attrs" in field && field.attrs.default && updated.attrs?.default) {
      field.attrs.default.value = updated.attrs.default.value;
    }
    this.updated.emit();
  }

  minDateFormat(value: { year: number; month: number; day: number } | string): string {
    if (typeof (value) !== "string") {
      return `${value.year}-${value.month}-${value.day}`;
    } else {
      return value;
    }
  }

  maxDateFormat(value: { year: number; month: number; day: number } | string): string {
    if (typeof (value) !== "string") {
      return `${value.year}-${value.month}-${value.day}`;
    } else {
      return value;
    }
  }

  exportQuestion(field: Step | Field) {
    this.utilsService.saveAs(this.authenticationService,field.label + ".json","api/admin/fieldtemplates/" + field.id + "?multilang=1");
  }

  delField(field: Step | Field) {
    this.openConfirmableModalDialog(field, "").subscribe();
  }

  openConfirmableModalDialog(arg: Step | Field, scope: any): Observable<string> {
    return new Observable(() => {
      const modalRef = this.modalService.open(DeleteConfirmationComponent, {backdrop: 'static', keyboard: false});
      modalRef.componentInstance.arg = arg;
      modalRef.componentInstance.scope = scope;

      modalRef.componentInstance.confirmFunction = () => {
        return this.httpService.requestDeleteAdminQuestionareField(arg.id).subscribe(() => {
          this.deleted.emit(arg.id);
        });
      };
    });
  }

  moveUpAndSave(field: Step | Field): void {
    this.utilsService.moveUp(field);
    this.saveField(field);
    this.updated.emit();
  }

  moveDownAndSave(field: Step | Field): void {
    this.utilsService.moveDown(field);
    this.saveField(field);
    this.updated.emit();
  }

  moveLeftAndSave(field: Step | Field): void {
    this.utilsService.moveLeft(field);
    this.saveField(field);
    this.updated.emit();
  }

  moveRightAndSave(field: Step | Field): void {
    this.utilsService.moveRight(field);
    this.saveField(field);
    this.updated.emit();
  }

  typeSwitch(type: string): string {
    if (["inputbox", "textarea"].indexOf(type) !== -1) {
      return "inputbox_or_textarea";
    }

    if (["checkbox", "selectbox"].indexOf(type) !== -1) {
      return "checkbox_or_selectbox";
    }

    return type;
  }

  isMarkableSubjectToStats(field: Step | Field): boolean {
    return ["inputbox", "textarea", "fieldgroup"].indexOf(field.type) === -1;
  }

  toggleMinDate() {
    this.openMinDate = !this.openMinDate;
  }

  toggleMaxDate() {
    this.openMaxDate = !this.openMaxDate;
  }

  toggleAddTrigger() {
    this.showAddTrigger = !this.showAddTrigger;
  };

  delTrigger(trigger: TriggeredByOption): void {
    const index = this.field().triggered_by_options.indexOf(trigger);
    if (index !== -1) {
      this.field().triggered_by_options.splice(index, 1);
    }
  }

  addTrigger() {
    this.field().triggered_by_options.push(this.new_trigger);
    this.toggleAddTrigger();
    this.new_trigger = {"field": "", "option": "", "sufficient": false};
  }

  showOptions(field: Step | Field): boolean {
    if (field.instance === "reference") {
      return false;
    }

    return ["checkbox", "selectbox", "multichoice"].indexOf(field.type) > -1;
  }

  paginateOptions(): boolean {
    return this.field().options.length > this.optionsPerPage;
  }

  filteredOptions(): { option: Option; index: number }[] {
    const entries = this.field().options.map((option, index) => ({option, index}));
    const search = this.optionsSearch.trim().toLowerCase();
    if (!this.paginateOptions() || !search) {
      return entries;
    }

    return entries.filter(entry => (entry.option.label || "").toLowerCase().includes(search));
  }

  visibleOptions(): { option: Option; index: number }[] {
    const entries = this.filteredOptions();
    if (!this.paginateOptions()) {
      return entries;
    }

    const pages = Math.max(Math.ceil(entries.length / this.optionsPerPage), 1);
    this.optionsPage = Math.min(Math.max(this.optionsPage, 1), pages);
    const start = (this.optionsPage - 1) * this.optionsPerPage;
    return entries.slice(start, start + this.optionsPerPage);
  }

  addOption(): void {
    const new_option = {
      id: "",
      label: "",
      hint1: "",
      hint2: "",
      block_submission: false,
      score_points: 0,
      score_type: "none",
      trigger_receiver: [],
      order: 0,
    };

    new_option.order = this.utilsService.newItemOrder(this.field().options, "order");

    this.field().options.push(new_option);

    // The new option is shown where it lands, at the end of the list
    this.optionsSearch = "";
    this.optionsPage = Math.ceil(this.field().options.length / this.optionsPerPage);
  }

  delOption(option: Option): void {
    const index = this.field().options.indexOf(option);
    if (index !== -1) {
      this.field().options.splice(index, 1);
    }

    // An option taken away is no longer the default
    const attr = this.field().attrs.default;
    if (attr && attr.value === option.id) {
      attr.value = "";
    }
  }

  isDefaultOption(option: Option): boolean {
    return !!option.id && this.field().attrs.default?.value === option.id;
  }

  // Marking an option makes it the default in place of any other, marking it again leaves none:
  // either is saved at once, as the moves of the question
  flipDefaultOption(option: Option): void {
    const attr = this.field().attrs.default;
    if (!attr || !option.id) {
      return;
    }

    attr.value = attr.value === option.id ? "" : option.id;
    this.saveField(this.field());
  }

  // The options in the editor are saved first, so that the file acts on what is seen
  private saveOptionsThen(field: Step | Field, next: () => void): void {
    this.utilsService.assignUniqueOrderIndex(field.options);
    this.httpService.requestUpdateAdminQuestionnaireField(field.id, field).subscribe((updated: Field) => {
      this.applyOptions(field, updated);
      next();
    });
  }

  // The CSV of the options: id followed by a label for each language of the site
  exportOptions(): void {
    const field = this.field();
    this.saveOptionsThen(field, () => {
      this.utilsService.saveAs(this.authenticationService, field.label + ".csv", "api/admin/fields/" + field.id + "/options");
    });
  }

  // Import adds the options of the file to the ones of the question, Replace makes them its whole list;
  // the options are then the ones the backend returns
  importOptions(input: HTMLInputElement, replace: boolean): void {
    const files = input.files;
    if (!files || files.length === 0) {
      return;
    }

    const field = this.field();
    this.utilsService.readFileAsText(files[0]).subscribe((csv) => {
      input.value = "";
      this.saveOptionsThen(field, () => {
        this.httpService.requestLoadAdminFieldOptions(field.id, csv, replace).subscribe((updated: Field) => {
          this.optionsSearch = "";
          this.optionsPage = 1;
          this.applyOptions(field, updated);
        });
      });
    });
  }

  resetOptions(): void {
    const field = this.field();
    const modalRef = this.modalService.open(DeleteConfirmationComponent, {backdrop: 'static', keyboard: false});
    modalRef.componentInstance.confirmFunction = () => {
      this.httpService.requestResetAdminFieldOptions(field.id).subscribe((updated: Field) => {
        this.optionsSearch = "";
        this.optionsPage = 1;
        this.applyOptions(field, updated);
      });
    };
  }

  moveOptionUp(idx: number): void {
    this.swapOption(idx, -1);
  }

  moveOptionDown(idx: number): void {
    this.swapOption(idx, 1);
  }

  addOptionHintDialog(option: Option) {
    this.openOptionHintDialog(option).subscribe();

  }

  openOptionHintDialog(arg: Option): Observable<string> {
    return new Observable((observer) => {
      const modalRef = this.modalService.open(AddOptionHintComponent, {backdrop: 'static', keyboard: false});
      modalRef.componentInstance.arg = arg;

      modalRef.componentInstance.confirmFunction = () => {
        observer.complete()
      };
    });
  }

  private swapOption(index: number, n: number): void {
    const target = index + n;
    if (target < 0 || target >= this.field().options.length) {
      return;
    }

    const tmp = this.field().options[target];

    this.field().options[target] = this.field().options[index];
    this.field().options[target].order = target;

    this.field().options[index] = tmp;
    this.field().options[index].order = index;
  }

  flipBlockSubmission(option: Option): void {
    option.block_submission = !option.block_submission;
  }

  triggerReceiverDialog(option: Option): void {
    this.openTriggerReceiverDialog(option).subscribe();

  }

  openTriggerReceiverDialog(arg: Option): Observable<string> {
    return new Observable((observer) => {
      const modalRef = this.modalService.open(TriggerReceiverComponent, {backdrop: 'static', keyboard: false});
      modalRef.componentInstance.arg = arg;

      modalRef.componentInstance.confirmFunction = () => {
        observer.complete()
      };
    });
  }

  assignScorePointsDialog(option: Option) {
    this.openAssignScorePointsDialog(option).subscribe();
  }

  openAssignScorePointsDialog(arg: Option): Observable<string> {
    return new Observable((observer) => {
      const modalRef = this.modalService.open(AssignScorePointsComponent, {backdrop: 'static', keyboard: false});
      modalRef.componentInstance.arg = arg;

      modalRef.componentInstance.confirmFunction = () => {
        observer.complete()
      };
    });
  }

  toggleAddQuestionFromTemplate() {
    this.showAddQuestionFromTemplate = !this.showAddQuestionFromTemplate;
    this.showAddQuestion = false;
  }

  toggleAddQuestion() {
    this.showAddQuestion = !this.showAddQuestion;
    this.showAddQuestionFromTemplate = false;
  }

  isCustomValidation(field: Step | Field): boolean {
    return field?.attrs?.input_validation?.value === 'custom';
  }

  // A question deleted inside a group leaves the list of the group, as the ones of a step leave theirs
  onDelete(id: string) {
    this.field().children = (this.field().children as Field[]).filter(child => child.id !== id);
    this.onUpdate();
  }

  onUpdate() {
    this.children = [...this.field().children];
    this.updated.emit();
  }
}
