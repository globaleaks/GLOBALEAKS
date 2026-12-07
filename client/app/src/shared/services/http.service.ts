import {Injectable, inject} from "@angular/core";
import {HttpClient, HttpHeaders, HttpResponse} from "@angular/common/http";
import {Observable} from "rxjs";
import {tap} from "rxjs/operators";
import {PasswordRecoveryResponseModel} from "@app/models/authentication/password-recovery-response-model";
import {Router} from "@angular/router";
import {exchangeConfig, exchangeModel} from "@app/models/admin/exchange";
import {tenantResolverModel} from "@app/models/resolvers/tenant-resolver-model";
import {nodeResolverModel} from "@app/models/resolvers/node-resolver-model";
import {networkResolverModel} from "@app/models/resolvers/network-resolver-model";
import {FileResource} from "@app/models/component-model/file-resources";
import {TlsConfig} from "@app/models/component-model/tls-confiq";
import {Answers, RequestableQuestionnaire} from "@app/models/receiver/receiver-tip-data";
import {NewQuestionare} from "@app/models/admin/new-questionare";
import {Step, questionnaireResolverModel} from "@app/models/resolvers/questionnaire-model";
import {NewUser, NewUserProfile} from "@app/models/admin/new-user";
import {User, UserProfile } from "@app/models/resolvers/user-resolver-model";
import {NewContext} from "@app/models/admin/new-context";
import {NewStep} from "@app/models/admin/new-step";
import {NewField} from "@app/models/admin/new-field";
import {FieldTemplate} from "@app/models/admin/field-Template";
import {Backup} from "@app/models/admin/backup";
import {Field, fieldtemplatesResolverModel} from "@app/models/resolvers/field-template-model";
import {contextResolverModel} from "@app/models/resolvers/context-resolver-model";
import {Root, Status, Substatus} from "@app/models/app/public-model";
import {
  notificationSettingsResolverModel,
  notificationTemplatesResolverModel,
  smtpResolverModel
} from "@app/models/resolvers/notification-resolver-model";
import {Session, SessionRefresh} from "@app/models/authentication/session";
import {Comment} from "@app/models/app/shared-public-model";
import {preferenceResolverModel} from "@app/models/resolvers/preference-resolver-model";
import {TokenResponse} from "@app/models/authentication/token-response";
import {tipsResolverModel} from "@app/models/resolvers/tips-resolver-model";
import {redirectResolverModel} from "@app/models/resolvers/redirect-resolver-model";
import {WbTipData} from "@app/models/whistleblower/wb-tip-data";
import {auditlogResolverModel} from "@app/models/resolvers/auditlog-resolver-model";
import {Selectables} from "@app/models/app/selectables";
import {rtipResolverModel} from "@app/models/resolvers/rtips-resolver-model";
import {IarData} from "@app/models/receiver/iar-data";
import {statusResolverModel} from "@app/models/resolvers/status-resolver-model";
import {statisticsResolverModel} from "@app/models/resolvers/statistics-resolver-model";
import {metricCatalogResolverModel} from "@app/models/resolvers/metric-catalog-resolver-model";
import {statisticalTemplateResolverModel} from "@app/models/resolvers/statistical-template-resolver-model";
import {statisticalReportResolverModel} from "@app/models/resolvers/statistical-report-resolver-model";
import {RedactionData} from "@app/models/component-model/redaction";
import {FlowFile} from "@flowjs/flow.js";
import {
  CreatedSupportRequest,
  NewSupportMessage,
  NewSupportRequest,
  SupportMessage,
  SupportRequest,
  SupportRequestStatusUpdate
} from "@app/models/app/support";


@Injectable({
  providedIn: "root"
})
export class HttpService {
  private readonly httpClient = inject(HttpClient);
  private readonly router = inject(Router);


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

  requestAuthType(param: string, header?: HttpHeaders): Observable<any> {
    return this.httpClient.post<any>("api/auth/type", param, {headers: header});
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

  requestDeleteTenant(url: string, body: any): Observable<tenantResolverModel> {
    return this.httpClient.request<tenantResolverModel>('delete', url, { body });
  }

  requestAdminTenantStats(tenantId: number): Observable<{open_reports: number; total_reports: number; last_update: string}> {
    return this.httpClient.get<{open_reports: number; total_reports: number; last_update: string}>(`api/admin/tenants/${tenantId}/stats`);
  }

  requestExchanges(): Observable<exchangeModel[]> {
    return this.httpClient.get<exchangeModel[]>("api/admin/exchanges");
  }

  requestCreateExchange(data: Partial<exchangeModel>): Observable<exchangeModel> {
    return this.httpClient.post<exchangeModel>("api/admin/exchanges", data);
  }

  requestUpdateExchange(exchangeId: string, data: exchangeConfig): Observable<exchangeModel> {
    return this.httpClient.put<exchangeModel>(`api/admin/exchanges/${exchangeId}`, data);
  }

  requestDeleteExchange(exchangeId: string): Observable<void> {
    return this.httpClient.delete<void>(`api/admin/exchanges/${exchangeId}`);
  }

  requestUpdateTenant(url: string, data: tenantResolverModel): Observable<tenantResolverModel> {
    return this.httpClient.put<tenantResolverModel>(url, data);
  }

  requestDetachTenant(tid: number, headers?: HttpHeaders): Observable<void> {
    return this.httpClient.put<void>(`api/admin/tenants/${tid}/detach`, {}, {headers});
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

  requestSignup(param: string, headers?: HttpHeaders): Observable<void> {
    return this.httpClient.post<void>("api/signup", param, headers ? {headers} : {});
  }

  requestSignupSubdomainCheck(param: string): Observable<{available: boolean}> {
    return this.httpClient.post<{available: boolean}>("api/signup/subdomain", param);
  }

  requestSignupInvite(token: string): Observable<{organization_name: string; organization_email: string; expiration_date: string}> {
    return this.httpClient.get<{organization_name: string; organization_email: string; expiration_date: string}>("api/invites/" + token);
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

  requestSupport(param: NewSupportRequest, header?: HttpHeaders): Observable<CreatedSupportRequest> {
    return this.httpClient.post<CreatedSupportRequest>("api/support", param, {headers: header});
  }

  requestAdminSupport(): Observable<SupportRequest[]> {
    return this.httpClient.get<SupportRequest[]>("api/admin/support");
  }

  requestUpdateAdminSupport(id: string, param: SupportRequestStatusUpdate): Observable<SupportRequest> {
    return this.httpClient.put<SupportRequest>(`api/admin/support/${id}`, param);
  }

  requestReadAdminSupport(id: string): Observable<void> {
    return this.httpClient.put<void>(`api/admin/support/${id}/read`, {});
  }

  requestDeleteAdminSupport(id: string): Observable<void> {
    return this.httpClient.delete<void>(`api/admin/support/${id}`);
  }

  requestAdminSupportMessage(id: string, param: NewSupportMessage): Observable<SupportMessage> {
    return this.httpClient.post<SupportMessage>(`api/admin/support/${id}/message`, param);
  }

  requestUserSupport(): Observable<SupportRequest[]> {
    return this.httpClient.get<SupportRequest[]>("api/user/support");
  }

  requestUpdateUserSupport(id: string): Observable<SupportRequest> {
    return this.httpClient.put<SupportRequest>(`api/user/support/${id}`, {});
  }

  requestUserSupportMessage(id: string, param: NewSupportMessage): Observable<SupportMessage> {
    return this.httpClient.post<SupportMessage>(`api/user/support/${id}/message`, param);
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

  requestBackupsResource(): Observable<Backup[]> {
    return this.httpClient.get<Backup[]>("api/admin/backup/list");
  }

  requestUsersResource(): Observable<User[]> {
    return this.httpClient.get<User[]>("api/admin/users");
  }

  requestUserProfilesResource(): Observable<UserProfile[]> {
    return this.httpClient.get<UserProfile[]>("api/admin/users/profiles");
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

  requestAuditLogTipsResource(area: string): Observable<tipsResolverModel> {
    return this.httpClient.get<tipsResolverModel>(`api/${area}/auditlog/tips`);
  }

  requestNotificationTemplatesResource(): Observable<notificationTemplatesResolverModel> {
    return this.httpClient.get<notificationTemplatesResolverModel>("api/admin/notification/templates");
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

  requestSelectablesResource(): Observable<Selectables> {
    return this.httpClient.get<Selectables>("api/admin/selectables");
  }

  requestAuditLogResource(area: string): Observable<auditlogResolverModel> {
    return this.httpClient.get<auditlogResolverModel>(`api/${area}/auditlog`);
  }

  requestUserAuditLogResource(): Observable<auditlogResolverModel[]> {
    return this.httpClient.get<auditlogResolverModel[]>("api/user/auditlog");
  }

  requestRecipientTipQuestionnaires(tipId: string): Observable<RequestableQuestionnaire[]> {
    return this.httpClient.get<RequestableQuestionnaire[]>(`api/recipient/rtips/${tipId}/questionnaires`);
  }

  requestRecipientTipAuditLogResource(tipId: string): Observable<auditlogResolverModel[]> {
    return this.httpClient.get<auditlogResolverModel[]>(`api/recipient/rtips/${tipId}/auditlog`);
  }

  requestWhistleblowerTipAuditLogResource(): Observable<auditlogResolverModel[]> {
    return this.httpClient.get<auditlogResolverModel[]>("api/whistleblower/wbtip/auditlog");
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

  receiverTipResource(): Observable<rtipResolverModel[]> {
    return this.httpClient.get<rtipResolverModel[]>("api/recipient/rtips");
  }

  requestStatisticsResource(filters?: {
    context_id?: string,
    channel?: (string | number)[],
    date_from?: number | string,
    date_to?: number | string
  }): Observable<statisticsResolverModel> {
    const url = `api/analyst/stats`;
    return this.httpClient.post<statisticsResolverModel>(url, filters || {});
  }

  requestStatisticalTemplates(): Observable<statisticalTemplateResolverModel[]> {
    return this.httpClient.get<statisticalTemplateResolverModel[]>("api/analyst/templates");
  }

  requestStatisticalTemplate(id: string): Observable<statisticalTemplateResolverModel> {
    return this.httpClient.get<statisticalTemplateResolverModel>("api/analyst/templates/" + id);
  }

  requestCreateStatisticalTemplate(data: { label: string; data: Record<string, unknown> }): Observable<statisticalTemplateResolverModel> {
    return this.httpClient.post<statisticalTemplateResolverModel>("api/analyst/templates", data);
  }

  requestImportStatisticalTemplate(data: string): Observable<statisticalTemplateResolverModel> {
    return this.httpClient.post<statisticalTemplateResolverModel>("api/analyst/templates", data);
  }

  requestMetricCatalog(): Observable<metricCatalogResolverModel> {
    return this.httpClient.get<metricCatalogResolverModel>("api/analyst/metrics");
  }

  requestUpdateStatisticalTemplate(id: string, data: statisticalTemplateResolverModel): Observable<statisticalTemplateResolverModel> {
    return this.httpClient.put<statisticalTemplateResolverModel>("api/analyst/templates/" + id, data);
  }

  requestDeleteStatisticalTemplate(id: string): Observable<void> {
    return this.httpClient.delete<void>("api/analyst/templates/" + id);
  }

  requestStatisticalReports(): Observable<statisticalReportResolverModel[]> {
    return this.httpClient.get<statisticalReportResolverModel[]>("api/analyst/reports");
  }

  requestStatisticalReport(id: string): Observable<statisticalReportResolverModel> {
    return this.httpClient.get<statisticalReportResolverModel>("api/analyst/reports/" + id);
  }

  requestCreateStatisticalReport(data: { label: string; template_id: string; data: Record<string, unknown> }): Observable<statisticalReportResolverModel> {
    return this.httpClient.post<statisticalReportResolverModel>("api/analyst/reports", data);
  }

  requestUpdateStatisticalReport(id: string, data: statisticalReportResolverModel): Observable<statisticalReportResolverModel> {
    return this.httpClient.put<statisticalReportResolverModel>("api/analyst/reports/" + id, data);
  }

  requestDeleteStatisticalReport(id: string): Observable<void> {
    return this.httpClient.delete<void>("api/analyst/reports/" + id);
  }

  requestFilterOptions(): Observable<any> {
    return this.httpClient.get<any>('api/analyst/filter-options');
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
    subdomain: string
  }): Observable<tenantResolverModel> {
    return this.httpClient.post<tenantResolverModel>("api/admin/tenants", param);
  }

  // Admin invite: reuse signup flow on backend
  requestAdminInvite(param: any): Observable<any> {
    return this.httpClient.post<any>("api/admin/invites", param);
  }

  requestAdminInvites(): Observable<any[]> {
    return this.httpClient.get<any[]>("api/admin/invites");
  }

  requestDeleteAdminInvite(id: string): Observable<void> {
    return this.httpClient.delete<void>("api/admin/invites/" + id);
  }

  requestUpdateAdminInvite(id: string, action: "accept" | "deny"): Observable<any> {
    return this.httpClient.put<any>("api/admin/invites/" + id, {action});
  }

  accessIdentity(id: string): Observable<void> {
    return this.httpClient.post<void>(`api/recipient/rtips/${id}/iars`, {"request_motivation": ""});
  }

  requestAddAdminUser(param: NewUser): Observable<User> {
    return this.httpClient.post<User>("api/admin/users", param);
  }

  requestCloneAdminUser(param: { user_id: string, username: string, name: string, mail_address: string, send_activation_link: boolean, reports: boolean }): Observable<User> {
    return this.httpClient.post<User>("api/admin/users/clone", param);
  }

  requestUpdateAdminUser(id: string, param: User): Observable<User> {
    return this.httpClient.put<User>("api/admin/users/" + id, param);
  }

  requestDeleteAdminUser(id: string, body: any): Observable<User> {
    return this.httpClient.request<User>("delete", "api/admin/users/" + id, { body });
  }

  requestAdminUserStats(id: string): Observable<{total_reports: number; exclusive_reports: number; last_update: string}> {
    return this.httpClient.get<{total_reports: number; exclusive_reports: number; last_update: string}>("api/admin/users/" + id + "/stats");
  }

  requestAddAdminUserProfile(param: NewUserProfile): Observable<UserProfile> {
    return this.httpClient.post<UserProfile>("api/admin/users/profiles", param);
  }

  requestUpdateAdminUserProfile(id: string, param: UserProfile): Observable<UserProfile> {
    return this.httpClient.put<UserProfile>("api/admin/users/profiles/" + id, param);
  }

  requestDeleteAdminUserProfile(id: string): Observable<UserProfile> {
    return this.httpClient.delete<UserProfile>("api/admin/users/profiles/" + id);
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

  requestUpdateAdminNotificationSettings(settings: notificationSettingsResolverModel): Observable<notificationSettingsResolverModel> {
    return this.httpClient.put<notificationSettingsResolverModel>("api/admin/notification/settings", settings);
  }

  requestUpdateAdminNotificationTemplates(templates: notificationTemplatesResolverModel): Observable<notificationTemplatesResolverModel> {
    return this.httpClient.put<notificationTemplatesResolverModel>("api/admin/notification/templates", templates);
  }

  requestUpdateAdminSMTP(name: "smtp1" | "smtp2", smtp: smtpResolverModel): Observable<smtpResolverModel> {
    return this.httpClient.put<smtpResolverModel>(`api/admin/notification/${name}`, smtp);
  }

  requestResetAdminSMTP(name: "smtp1" | "smtp2"): Observable<smtpResolverModel> {
    return this.httpClient.delete<smtpResolverModel>(`api/admin/notification/${name}`);
  }

  requestCreateRedaction(content:RedactionData): Observable<RedactionData> {
    return this.httpClient.post<RedactionData>("api/recipient/redactions", content);
  }

  requestUpdateRedaction(data:RedactionData): Observable<RedactionData> {
    return this.httpClient.put<RedactionData>("api/recipient/redactions/"+ data.id, data);
  }

  requestRoleSwitch(role: string): Observable<{ redirect: string }> {
    return this.httpClient.get<{ redirect: string }>(`api/auth/roleauthswitch/${role}`);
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
      void this.router.navigateByUrl("routing", {skipLocationChange: true, replaceUrl: true}).then(() => {
        void this.router.navigate([currentUrl]);
      });
    }));
  }

  requestCommunicationOptions(tipId: string): Observable<any> {
    return this.httpClient.get("api/recipient/rtips/" + tipId + "/communication");
  }

  requestTransmitOptions(): Observable<any> {
    return this.httpClient.get("api/transmitter/transmissions/options");
  }

  requestTransmissions(): Observable<any> {
    return this.httpClient.get("api/transmitter/transmissions");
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

  requestDeleteResource(url: string, headers?: HttpHeaders, body?: unknown): Observable<void> {
    return this.httpClient.delete<void>(url, {headers, body});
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
