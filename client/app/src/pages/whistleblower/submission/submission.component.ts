import {Component, OnInit, inject, viewChild, viewChildren} from "@angular/core";
import {RenderSchedulerService} from "@app/shared/services/render-scheduler.service";
import {ActivatedRoute} from '@angular/router';
import {AppDataService} from "@app/app-data.service";
import {WhistleblowerLoginResolver} from "@app/shared/resolvers/whistleblower-login.resolver";
import {FieldUtilitiesService} from "@app/shared/services/field-utilities.service";
import {SubmissionService} from "@app/services/helper/submission.service";
import {UtilsService} from "@app/shared/services/utils.service";
import {AuthenticationService} from "@app/services/helper/authentication.service";
import {NgForm, FormsModule} from "@angular/forms";
import {AppConfigService} from "@app/services/root/app-config.service";
import {Context, Questionnaire, Receiver} from "@app/models/app/public-model";
import {Answers} from "@app/models/receiver/receiver-tip-data";
import Flow from "@flowjs/flow.js";
import {TitleService} from "@app/shared/services/title.service";
import {Router} from "@angular/router";
import {WhistleblowerSubmissionService} from "@app/pages/whistleblower/whistleblower-submission.service";
import {ContextSelectionComponent} from "../context-selection/context-selection.component";
import {ReceiverSelectionComponent} from "../receiver-selection/receiver-selection.component";
import {NgFormChangeDirective} from "@app/shared/directive/ng-form-change.directive";
import {MarkdownComponent} from "ngx-markdown";
import {FormComponent} from "../form/form.component";
import {RFilesUploadStatusComponent} from "@app/shared/partials/rfiles-upload-status/r-files-upload-status.component";
import {TranslatePipe} from "@ngx-translate/core";
import {StripHtmlPipe} from "@app/shared/pipes/strip-html.pipe";
import {OrderByPipe} from "@app/shared/pipes/order-by.pipe";
import {HttpService} from "@app/shared/services/http.service";
import {CryptoService} from "@app/shared/services/crypto.service";
import {firstValueFrom} from "rxjs";

@Component({
    selector: "src-submission",
    templateUrl: "./submission.component.html",
    providers: [SubmissionService],
    standalone: true,
    imports: [ContextSelectionComponent, FormsModule, ReceiverSelectionComponent, NgFormChangeDirective, MarkdownComponent, FormComponent, RFilesUploadStatusComponent, TranslatePipe, StripHtmlPipe, OrderByPipe]
})
export class SubmissionComponent implements OnInit {
  private renderScheduler = inject(RenderSchedulerService);
  private route = inject(ActivatedRoute);
  protected whistleblowerSubmissionService = inject(WhistleblowerSubmissionService);
  private titleService = inject(TitleService);
  private router = inject(Router);
  private appConfigService = inject(AppConfigService);
  private whistleblowerLoginResolver = inject(WhistleblowerLoginResolver);
  protected authenticationService = inject(AuthenticationService);
  protected appDataService = inject(AppDataService);
  private utilsService = inject(UtilsService);
  private fieldUtilitiesService = inject(FieldUtilitiesService);
  private httpService = inject(HttpService);
  private cryptoService = inject(CryptoService);
  submission = inject(SubmissionService);

  public readonly submissionForm = viewChild<NgForm>("submissionForm");
  readonly stepForms = viewChildren<NgForm>("stepForm");
  _navigation = -1;
  answers: Answers = {};
  context: Context | undefined = undefined;
  receiversOrderPredicate: string;
  validate: boolean[] = [];
  score = 0;
  done: boolean;
  uploads: Record<string, any> = {};
  questionnaire: Questionnaire;
  selectable_contexts: Context[];
  show_steps_navigation_bar = false;
  receivedData: Flow[];
  hasNextStepValue: boolean;
  hasPreviousStepValue: boolean;
  areReceiversSelectedValue: boolean;

  constructor() {
    this.selectable_contexts = [];
    this.receivedData = this.submission.getSharedData();

    this.appConfigService.setPage("submissionpage");
    this.whistleblowerLoginResolver.resolve()
    this.resetForm();
  }

  ngOnInit(): void {
    this.route.queryParamMap.subscribe(params => {
      this.appDataService.context_id = params.get('context') || this.appDataService.context_id;
      this.initializeSubmission();
    });
  }

  firstStepIndex() {
    return this.submission.context.allow_recipients_selection ? -1 : 0;
  };

  prepareSubmission(context: any) {
    this.done = false;
    this.answers = {};
    this.uploads = {};

    this.context = context;
    this.questionnaire = context.questionnaire;
    this.submission.create(context.id);
    this.fieldUtilitiesService.onAnswersUpdate(this);
    this.utilsService.scrollToTop();

    this.show_steps_navigation_bar = this.context?.allow_recipients_selection || this.questionnaire.steps.length > 1;
    this.receiversOrderPredicate = this.submission.context.show_receivers_in_alphabetical_order ? "name" : "";

    if (this.context?.allow_recipients_selection) {
      this.navigation = -1;
    } else {
      this.navigation = 0;
    }
  }

  selectable() {
    if (this.submission.context.maximum_selectable_receivers === 0) {
      return true;
    }
    return Object.keys(this.submission.selected_receivers).length < this.submission.context.maximum_selectable_receivers;
  };

  switchSelection(receiver: Receiver) {
    if (receiver.forcefully_selected) {
      return;
    }

    if (this.submission.selected_receivers[receiver.id]) {
      delete this.submission.selected_receivers[receiver.id];
    } else if (this.selectable()) {
      this.submission.selected_receivers[receiver.id] = true;
    }
  };

  selectContext(context: Context) {
    this.prepareSubmission(context);
  }

  initializeSubmission() {
    this.selectable_contexts = this.appDataService.public.contexts.filter(context => !context.hidden);

    if (this.appDataService.context_id) {
      // A context identifier addresses a specific context, possibly one that is
      // hidden from the public listing. Resolve it on demand: knowledge of the
      // identifier is the capability granting access to such contexts.
      this.appConfigService.loadContext(this.appDataService.context_id).subscribe(context => {
        if (context) {
          this.prepareSubmission(context);
        }
      });
    } else if (this.selectable_contexts.length === 1) {
      this.prepareSubmission(this.selectable_contexts[0]);
    }
  }

  private updateStatusVariables(): void {
    this.hasPreviousStepValue = this.hasPreviousStep();
    this.hasNextStepValue = this.hasNextStep();
    this.areReceiversSelectedValue = this.areReceiversSelected();
  }

  get navigation(): any {
    return this._navigation;
  }

  set navigation(value: any) {
    if (this._navigation !== value) {
      this._navigation = value;
      this.handleNavigationChange();
    }
  }

  private handleNavigationChange(): void {
    this.updateStatusVariables();
  }

  goToStep(step: number) {
    this.navigation = step;
    this.utilsService.scrollToTop();
  }

  hasPreviousStep() {
    if (typeof this.context === "undefined") {
      return false;
    }

    return this.navigation > this.firstStepIndex();
  };

  areReceiversSelected() {
    return Object.keys(this.submission.selected_receivers).length > 0 || Object.keys(this.submission.override_receivers).length > 0;
  };

  hasNextStep() {
    return this.navigation < this.lastStepIndex();
  }

  lastStepIndex() {
    let last_enabled = 0;
    if (this.questionnaire) {

      for (let i = 0; i < this.questionnaire.steps.length; i++) {
        if (this.fieldUtilitiesService.isFieldTriggered(null, this.questionnaire.steps[i], this.answers, this.submission.submission.identity_provided, false)) {
          last_enabled = i;
        }
      }

    }
    return last_enabled;
  };

  uploading() {
    return this.done && this.utilsService.isUploading(this.uploads);
  }

  calculateEstimatedTime() {
    let timeRemaining = 0;
    if (this.uploads && this.done) {
      for (const key in this.uploads) {
        if (this.uploads[key] && this.uploads[key].flowJs) {
          timeRemaining += this.uploads[key].flowJs.timeRemaining();
        }
      }
    }

    if (!isFinite(timeRemaining)) {
      timeRemaining = 0;
    }
    return timeRemaining;
  }

  calculateProgress() {
    let progress = 0;
    if (this.uploads && this.done) {
      for (const key in this.uploads) {
        if (this.uploads[key] && this.uploads[key].flowJs) {
          progress += this.uploads[key].flowJs.progress();
        }
      }
    }
    if (!isFinite(progress)) {
      progress = 0;
    }
    return progress;
  }

  displaySubmissionErrors() {
    if (!this.validate[this.navigation]) {
      return false;
    }

    this.updateStatusVariables();

    if (!(this.hasPreviousStepValue || !this.hasNextStepValue) && !this.areReceiversSelectedValue) {
      return true;
    }

    return false
  }

  displayErrors() {
    this.updateStatusVariables();

    return this.validate[this.navigation];
  }

  completeSubmission() {
    this.receivedData = this.submission.getSharedData();
    if (this.receivedData !== null && this.receivedData !== undefined && this.receivedData.length > 0) {
       this.receivedData.forEach((item: Flow)=> {
        item.upload();
       });
    }

   this.fieldUtilitiesService.onAnswersUpdate(this);

    if (!this.runValidation()) {
      this.utilsService.scrollToTop();
      return;
    }

    this.submission.submission.answers = this.answers;

    this.utilsService.resumeFileUploads(this.uploads);
    this.done = true;

    const intervalId = setInterval(() => {
      // Upload progress is polled outside change detection: render it.
      this.renderScheduler.schedule();

      if (this.uploading()) {
        return;
      }

      clearInterval(intervalId);

      void this.finalizeSubmission();
    }, 1000);
  }

  private async finalizeSubmission() {
    const receipt = this.cryptoService.generateReceipt();

    const res = await firstValueFrom(this.httpService.requestAuthType(JSON.stringify({'username': "" /* whistleblower */ })));

    if (res.type == 'key') {
      this.appDataService.updateShowLoadingPanel(true);
      this.submission.submission.receipt = await this.cryptoService.hashArgon2(receipt, res.salt);
      this.appDataService.updateShowLoadingPanel(false);
    } else {
      this.submission.submission.receipt = receipt;
    }

    this.authenticationService.session.receipt = receipt;

    this.submission.submit().subscribe({
      next: () => {
        this.router.navigate(["/"]).then();
        this.titleService.setPage("receiptpage");
      }
    });
  }

  runValidation() {
    this.validate[this.navigation] = true;
    this.areReceiversSelectedValue = this.areReceiversSelected();

    if (this.submission.context.allow_recipients_selection && !this.areReceiversSelectedValue) {
      this.navigation = -1;
    }

    return !(!this.areReceiversSelectedValue || !this.whistleblowerSubmissionService.checkForInvalidFields(this));
  }

  resetForm() {
    const submissionForm = this.submissionForm();
    if (submissionForm) {
      submissionForm.reset();
    }
  }

  onFormChange() {
    this.fieldUtilitiesService.onAnswersUpdate(this);
  }

  notifyFileUpload(uploads: any) {
    if (uploads) {
      this.uploads = uploads;
      this.fieldUtilitiesService.onAnswersUpdate(this);
    }
  }
}
