import {Injectable, inject} from "@angular/core";
import {HttpClient, HttpHeaders, HttpResponse} from "@angular/common/http";
import {Observable} from "rxjs";
import {tap} from "rxjs/operators";
import {PasswordRecoveryResponseModel} from "@app/models/authentication/password-recovery-response-model";
import {Router} from "@angular/router";
import {tenantResolverModel} from "@app/models/resolvers/tenant-resolver-model";
import {nodeResolverModel} from "@app/models/resolvers/node-resolver-model";
import {networkResolverModel} from "@app/models/resolvers/network-resolver-model";
import {FileResource} from "@app/models/component-model/file-resources";
import {TlsConfig} from "@app/models/component-model/tls-confiq";
import {Answers} from "@app/models/receiver/receiver-tip-data";
import {NewQuestionare} from "@app/models/admin/new-questionare";
import {Step, questionnaireResolverModel} from "@app/models/resolvers/questionnaire-model";
import {NewUser} from "@app/models/admin/new-user";
import {userResolverModel} from "@app/models/resolvers/user-resolver-model";
import {NewContext} from "@app/models/admin/new-context";
import {NewStep} from "@app/models/admin/new-step";
import {NewField} from "@app/models/admin/new-field";
import {FieldTemplate} from "@app/models/admin/field-Template";
import {Field, fieldtemplatesResolverModel} from "@app/models/resolvers/field-template-model";
import {contextResolverModel} from "@app/models/resolvers/context-resolver-model";
import {Root, Status, Substatus} from "@app/models/app/public-model";
import {notificationResolverModel} from "@app/models/resolvers/notification-resolver-model";
import {Session, SessionRefresh} from "@app/models/authentication/session";
import {Comment} from "@app/models/app/shared-public-model";
import {preferenceResolverModel} from "@app/models/resolvers/preference-resolver-model";
import {TokenResponse} from "@app/models/authentication/token-response";
import {tipsResolverModel} from "@app/models/resolvers/tips-resolver-model";
import {redirectResolverModel} from "@app/models/resolvers/redirect-resolver-model";
import {WbTipData} from "@app/models/whistleblower/wb-tip-data";
import {auditlogResolverModel} from "@app/models/resolvers/auditlog-resolver-model";
import {jobResolverModel} from "@app/models/resolvers/job-resolver-model";
import {rtipResolverModel} from "@app/models/resolvers/rtips-resolver-model";
import {IarData} from "@app/models/receiver/iar-data";
import {statusResolverModel} from "@app/models/resolvers/status-resolver-model";
import {statisticsResolverModel} from "@app/models/resolvers/statistics-resolver-model";
import {RedactionData} from "@app/models/component-model/redaction";
import {FlowFile} from "@flowjs/flow.js";


@Injectable({
  providedIn: "root"
})
export class HttpService {
  private httpClient = inject(HttpClient);
  private router = inject(Router);


  getPublicResource(): Observable<HttpResponse<Root>> {
    return this.httpClient.get<Root>("api/public", {observe: "response"});
  }

  getPublicContextResource(id: string): Observable<{ context: any, questionnaires: any[] }> {
    return this.httpClient.get<{ context: any, questionnaires: any[] }>("api/public/contexts/" + id);
  }

  requestAuthTokenLogin(param: string): Observable<Session> {
    return this.httpClient.post<Session>("api/auth/tokenauth", param);
  }

  requestGeneralLogin(param: string,header: HttpHeaders): Observable<Session> {
    return this.httpClient.post<Session>("api/auth/authentication", param,{headers: header});
  }

  requestAuthType(param: string): Observable<any> {
    return this.httpClient.post<any>("api/auth/type", param);
  }

  requestWhistleBlowerLogin(param: string, header: HttpHeaders): Observable<Session> {
    return this.httpClient.post<Session>("api/auth/receiptauth", param, {headers: header});
  }

  requestRefreshUserSession(param: SessionRefresh): Observable<Session> {
    return this.httpClient.post<Session>("api/auth/session", param);
  }

  requestDeleteUserSession(): Observable<Session> {
    return this.httpClient.delete<Session>("api/auth/session");
  }

  requestUpdateTenant(url: string, data: tenantResolverModel): Observable<tenantResolverModel> {
    return this.httpClient.put<tenantResolverModel>(url, data);
  }

  authorizeIdentity(url: string, data: { reply: string, reply_motivation: string }): Observable<{
    reply: string,
    reply_motivation: string
  }> {
    return this.httpClient.put<{ reply: string, reply_motivation: string }>(url, data);
  }

  requestOperations(data: { operation: string, args: Record<string, string> }, header?: HttpHeaders): Observable<{
    operation: string,
    args: Record<string, string>
  }> {
    const options = {headers: header};
    return this.httpClient.put<{
      operation: string,
      args: Record<string, string>
    }>("api/user/operations", data, options);
  }

  requestOperationsRecovery(data: {
    operation: string,
    args: Record<string, string>
  }, confirmation: string): Observable<any> {
    const headers = {"X-Confirmation": confirmation};
    return this.httpClient.put<any>("api/user/operations", data, {headers});
  }

  updatePreferenceResource(data: string): Observable<preferenceResolverModel> {
    return this.httpClient.put<preferenceResolverModel>("api/user/preferences", data);
  }

  requestChangePassword(param: string): Observable<PasswordRecoveryResponseModel> {
    return this.httpClient.put<PasswordRecoveryResponseModel>("api/user/reset/password", param);
  }

  requestToken(param: string): Observable<TokenResponse> {
    return this.httpClient.post<TokenResponse>("api/auth/token", param);
  }

  requestResetLogin(param: string): Observable<void> {
    return this.httpClient.post<void>("api/user/reset/password", param);
  }

  requestSignup(param: string): Observable<void> {
    return this.httpClient.post<void>("api/signup", param);
  }

  requestWizard(param: string): Observable<void> {
    return this.httpClient.post<void>("api/wizard", param);
  }

  requestSignupToken(token: string): Observable<TokenResponse> {
    return this.httpClient.post<TokenResponse>("api/signup/" + token, {});
  }

  requestTenantSwitch(url: string): Observable<{ redirect: string }> {
    return this.httpClient.get<{ redirect: string }>(url);
  }

  requestReportSubmission(param: string): Observable<{ receipt: string }> {
    return this.httpClient.post<{ receipt: string }>("api/whistleblower/submission", param);
  }

  requestSupport(param: string): Observable<void> {
    return this.httpClient.post<void>("api/support", param);
  }

  requestNewComment(param: string): Observable<Comment> {
    return this.httpClient.post<Comment>("api/whistleblower/wbtip/comments", param);
  }

  requestUserPreferenceResource(): Observable<preferenceResolverModel> {
    return this.httpClient.get<preferenceResolverModel>("api/user/preferences");
  }

  requestNodeResource(): Observable<nodeResolverModel> {
    return this.httpClient.get<nodeResolverModel>("api/admin/node");
  }

  updateNodeResource(data: nodeResolverModel): Observable<nodeResolverModel> {
    return this.httpClient.put<nodeResolverModel>("api/admin/node", data);
  }

  requestUsersResource(): Observable<userResolverModel[]> {
    return this.httpClient.get<userResolverModel[]>("api/admin/users");
  }

  requestContextsResource(): Observable<contextResolverModel> {
    return this.httpClient.get<contextResolverModel>("api/admin/contexts");
  }

  requestTenantsResource(): Observable<tenantResolverModel> {
    return this.httpClient.get<tenantResolverModel>("api/admin/tenants");
  }

  requestQuestionnairesResource(): Observable<questionnaireResolverModel[]> {
    return this.httpClient.get<questionnaireResolverModel[]>("api/admin/questionnaires");
  }

  requestTipResource(): Observable<tipsResolverModel> {
    return this.httpClient.get<tipsResolverModel>("api/admin/auditlog/tips");
  }

  requestNotificationsResource(): Observable<notificationResolverModel> {
    return this.httpClient.get<notificationResolverModel>("api/admin/notification");
  }

  requestNetworkResource(): Observable<networkResolverModel> {
    return this.httpClient.get<networkResolverModel>("api/admin/network");
  }

  requestUpdateNetworkResource(param: networkResolverModel): Observable<networkResolverModel> {
    return this.httpClient.put<networkResolverModel>("api/admin/network", param);
  }

  requestTlsConfigResource(): Observable<TlsConfig> {
    return this.httpClient.get<TlsConfig>("api/admin/config/tls");
  }

  requestDeleteTlsConfigResource(): Observable<TlsConfig> {
    return this.httpClient.delete<TlsConfig>("api/admin/config/tls");
  }

  requestRedirectsResource(): Observable<redirectResolverModel[]> {
    return this.httpClient.get<redirectResolverModel[]>("api/admin/redirects");
  }

  requestPostRedirectsResource(param: { path1: string, path2: string }): Observable<redirectResolverModel> {
    return this.httpClient.post<redirectResolverModel>("api/admin/redirects", param);
  }

  requestDeleteRedirectsResource(id: string): Observable<redirectResolverModel> {
    return this.httpClient.delete<redirectResolverModel>("api/admin/redirects/" + id);
  }

  requestUpdateTlsConfigFilesResource(name: string, header: HttpHeaders, data: FileResource): Observable<void> {
    return this.httpClient.put<void>("api/admin/config/tls/files/" + name, data, {headers: header});
  }

  requestDeleteTlsConfigFilesResource(name: string): Observable<void> {
    return this.httpClient.delete<void>("api/admin/config/tls/files/" + name);
  }

  requestAdminAcmeResource(param: object, header: HttpHeaders): Observable<void> {
    return this.httpClient.post<void>("api/admin/config/acme/run", param, {headers: header});
  }

  requestCSRContentResource(name: string, param: FileResource): Observable<void> {
    return this.httpClient.post<void>("api/admin/config/tls/files/" + name, param);
  }

  requestCSRDirectContentResource(param: {
    country: string;
    province: string;
    city: string;
    company: string;
    department: string;
    email: string
  }): Observable<any> {
    return this.httpClient.post("api/admin/config/csr/gen", param);
  }

  downloadCSRFile(): Observable<Blob> {
    const url = "api/admin/config/tls/files/csr";
    return this.httpClient.get(url, {responseType: "blob"});
  }

  disableTLSConfig(tls: TlsConfig, header: HttpHeaders): Observable<TlsConfig> {
    const url = "api/admin/config/tls";
    return this.httpClient.put<TlsConfig>(url, tls, {headers: header});
  }

  enableTLSConfig(tls: TlsConfig, header: HttpHeaders): Observable<TlsConfig> {
    const url = "api/admin/config/tls";
    return this.httpClient.post<TlsConfig>(url, tls, {headers: header});
  }

  whistleBlowerTip(): Observable<WbTipData> {
    return this.httpClient.get<WbTipData>("api/whistleblower/wbtip");
  }

  whistleBlowerTipUpdate(param: { cmd: string, answers: Answers }): Observable<void> {
    return this.httpClient.post<void>("api/whistleblower/wbtip/fillform", param);
  }

  whistleBlowerIdentityUpdate(param: { identity_field_id: string, identity_field_answers: Answers }): Observable<void> {
    return this.httpClient.post<void>("api/whistleblower/wbtip/identity", param);
  }

  requestAdminFieldTemplateResource(): Observable<fieldtemplatesResolverModel[]> {
    return this.httpClient.get<fieldtemplatesResolverModel[]>("api/admin/fieldtemplates");
  }

  requestUpdateAdminNodeResource(data: nodeResolverModel): Observable<nodeResolverModel> {
    return this.httpClient.put<nodeResolverModel>("api/admin/node", data);
  }

  requestAdminL10NResource(lang: string): Observable<Record<string, string>> {
    return this.httpClient.get<Record<string, string>>("api/admin/l10n/" + lang);
  }

  requestUpdateAdminL10NResource(data: Record<string, string>, lang: string): Observable<Record<string, string>> {
    return this.httpClient.put<Record<string, string>>("api/admin/l10n/" + lang, data);
  }

  requestDefaultL10NResource(lang: string): Observable<Record<string, string>> {
    return this.httpClient.get<Record<string, string>>("/data/l10n/" + lang + ".json");
  }

  requestAdminAuditLogResource(): Observable<auditlogResolverModel> {
    return this.httpClient.get<auditlogResolverModel>("api/admin/auditlog");
  }

  addQuestionnaire(param: NewQuestionare): Observable<questionnaireResolverModel> {
    return this.httpClient.post<questionnaireResolverModel>("api/admin/questionnaires", param);
  }

  requestDeleteAdminQuestionnaire(id: string): Observable<questionnaireResolverModel> {
    return this.httpClient.delete<questionnaireResolverModel>("api/admin/questionnaires/" + id);
  }

  requestUpdateAdminQuestionnaire(id: string, param: questionnaireResolverModel): Observable<questionnaireResolverModel> {
    return this.httpClient.put<questionnaireResolverModel>("api/admin/questionnaires/" + id, param);
  }

  requestJobResource(): Observable<jobResolverModel> {
    return this.httpClient.get<jobResolverModel>("api/admin/auditlog/jobs");
  }

  receiverTipResource(): Observable<rtipResolverModel[]> {
    return this.httpClient.get<rtipResolverModel[]>("api/recipient/rtips");
  }

  requestStatisticsResource(): Observable<statisticsResolverModel> {
    return this.httpClient.get<statisticsResolverModel>("api/analyst/stats");
  }

  iarResource(): Observable<IarData[]> {
    return this.httpClient.get<IarData[]>("api/custodian/iars");
  }

  receiverTip(id: string | null): Observable<rtipResolverModel[]> {
    return this.httpClient.get<rtipResolverModel[]>("api/recipient/rtips/" + id);
  }

  rTipsRequestNewComment(param: string, id: string): Observable<Comment> {
    return this.httpClient.post<Comment>(`api/recipient/rtips/${id}/comments`, param);
  }

  requestStatusesResource(): Observable<statusResolverModel> {
    return this.httpClient.get<statusResolverModel>("api/admin/statuses");
  }

  addSubmissionStatus(param: { label: string, order: number }): Observable<statusResolverModel> {
    return this.httpClient.post<statusResolverModel>("api/admin/statuses", param);
  }

  fetchTenant(): Observable<tenantResolverModel[]> {
    return this.httpClient.get<tenantResolverModel[]>("api/admin/tenants");
  }

  addTenant(param: {
    name: string,
    active: boolean,
    mode: string,
    subdomain: string
  }): Observable<tenantResolverModel> {
    return this.httpClient.post<tenantResolverModel>("api/admin/tenants", param);
  }

  accessIdentity(id: string): Observable<void> {
    return this.httpClient.post<void>(`api/recipient/rtips/${id}/iars`, {"request_motivation": ""});
  }

  requestAddAdminUser(param: NewUser): Observable<userResolverModel> {
    return this.httpClient.post<userResolverModel>("api/admin/users", param);
  }

  requestUpdateAdminUser(id: string, param: userResolverModel): Observable<userResolverModel> {
    return this.httpClient.put<userResolverModel>("api/admin/users/" + id, param);
  }

  requestAddAdminContext(param: NewContext): Observable<contextResolverModel> {
    return this.httpClient.post<contextResolverModel>("api/admin/contexts", param);
  }

  requestAddAdminQuestionnaireStep(param: NewStep): Observable<Step> {
    return this.httpClient.post<Step>("api/admin/steps", param);
  }

  requestUpdateAdminQuestionnaireStep(id: string, param: Step): Observable<Step> {
    return this.httpClient.put<Step>("api/admin/steps/" + id, param);
  }

  requestDeleteAdminQuestionareStep(id: string): Observable<Step> {
    return this.httpClient.delete<Step>("api/admin/steps/" + id);
  }

  requestAddAdminQuestionnaireField(param: NewField): Observable<Field> {
    return this.httpClient.post<Field>("api/admin/fields", param);
  }

  requestAddAdminQuestionnaireFieldTemplate(param: FieldTemplate): Observable<FieldTemplate> {
    return this.httpClient.post<FieldTemplate>("api/admin/fieldtemplates", param);
  }

  requestUpdateAdminQuestionnaireField(id: string, param: Step | Field): Observable<Field> {
    return this.httpClient.put<Field>("api/admin/fields/" + id, param);
  }

  requestDeleteAdminQuestionareField(id: string): Observable<Field> {
    return this.httpClient.delete<Field>("api/admin/fields/" + id);
  }

  // The options of a question as a CSV: added to the ones of the question, or replacing them
  requestLoadAdminFieldOptions(id: string, csv: string, replace: boolean): Observable<Field> {
    const url = "api/admin/fields/" + id + "/options";
    const headers = new HttpHeaders({"Content-Type": "text/csv"});
    return replace ? this.httpClient.put<Field>(url, csv, {headers}) : this.httpClient.post<Field>(url, csv, {headers});
  }

  requestResetAdminFieldOptions(id: string): Observable<Field> {
    return this.httpClient.delete<Field>("api/admin/fields/" + id + "/options");
  }

  requestUpdateAdminContext(param: contextResolverModel, id: string): Observable<contextResolverModel> {
    return this.httpClient.put<contextResolverModel>("api/admin/contexts/" + id, param);
  }

  requestDeleteStatus(url: string): Observable<Status> {
    return this.httpClient.delete<Status>(url);
  }

  requestUpdateStatus(url: string, param: Substatus | Status): Observable<Status> {
    const headers = {"content-type": "application/json"};
    return this.httpClient.put<Status>(url, param, {headers});
  }

  requestUpdateAdminNotification(notification: notificationResolverModel): Observable<notificationResolverModel> {
    return this.httpClient.put<notificationResolverModel>("api/admin/notification", notification);
  }

  requestCreateRedaction(content:RedactionData): Observable<RedactionData> {
    return this.httpClient.post<RedactionData>("api/recipient/redactions", content);
  }

  requestUpdateRedaction(data:RedactionData): Observable<RedactionData> {
    return this.httpClient.put<RedactionData>("api/recipient/redactions/"+ data.id, data);
  }

  runOperation(url: string, operation: string, args: any, refresh: boolean) {

    const data = {
      operation: operation,
      args: args
    };

    const request = this.httpClient.put(url, data);

    if (!refresh) {
      return request;
    }

    // Reload the current route once the operation has succeeded, so the
    // page shows the state the operation produced.
    return request.pipe(tap(() => {
      const currentUrl = this.router.url;
      this.router.navigateByUrl("routing", {skipLocationChange: true, replaceUrl: true}).then(() => {
        this.router.navigate([currentUrl]).then();
      });
    }));
  }

  tipOperation = (operation: string, args: any, tipId: string) => {
    const req = {
      "operation": operation,
      "args": args
    };
    return this.httpClient.put("api/recipient/rtips/" + tipId, req);
  };

  requestDeleteReceiverTip(id: string): Observable<unknown> {
    return this.httpClient.delete("api/recipient/rtips/" + id);
  }

  requestIdentityAccess(id: string, request_motivation: string): Observable<unknown> {
    return this.httpClient.post("api/recipient/rtips/" + id + "/iars", {"request_motivation": request_motivation});
  }

  requestWhistleblowerOperations(data: { operation: string, args: Record<string, string> }): Observable<unknown> {
    return this.httpClient.put('api/whistleblower/operations', data);
  }

  requestRunOperation(api: string, operation: string, args: object, headers?: HttpHeaders): Observable<unknown> {
    return this.httpClient.put(api, {"operation": operation, "args": args}, {headers});
  }

  requestBlobResource(url: string, headers: HttpHeaders | Record<string, string>): Observable<Blob> {
    return this.httpClient.get(url, {headers: headers, responseType: "blob"});
  }

  requestDeleteResource(url: string, headers?: HttpHeaders): Observable<void> {
    return this.httpClient.delete<void>(url, {headers});
  }

  requestAdminFilesResource(): Observable<FlowFile[]> {
    return this.httpClient.get<FlowFile[]>("api/admin/files");
  }

  requestImportAdminQuestionnaire(data: string): Observable<unknown> {
    return this.httpClient.post("api/admin/questionnaires?multilang=1", data);
  }

  requestImportAdminFieldTemplate(data: string): Observable<unknown> {
    return this.httpClient.post("api/admin/fieldtemplates?multilang=1", data);
  }

  requestDuplicateAdminQuestionnaire(param: { questionnaire_id: string, new_name: string }): Observable<unknown> {
    return this.httpClient.post("api/admin/questionnaires/duplicate", param);
  }

  requestReorderAdminContexts(param: { operation: string, args: { ids: string[] } }): Observable<unknown> {
    return this.httpClient.put("api/admin/contexts", param);
  }

  requestReorderAdminQuestionnaireSteps(param: { operation: string, args: { ids: string[], questionnaire_id: string } }): Observable<unknown> {
    return this.httpClient.put("api/admin/steps", param);
  }

  requestAddAdminSubstatus(statusId: string, param: { label: string, order: number, tip_timetolive: number }): Observable<Substatus> {
    return this.httpClient.post<Substatus>(`api/admin/statuses/${statusId}/substatuses`, param);
  }

  requestReorderAdminSubstatuses(statusId: string, param: { operation: string, args: { ids: string[] } }): Observable<unknown> {
    return this.httpClient.put(`api/admin/statuses/${statusId}/substatuses`, param);
  }

}
