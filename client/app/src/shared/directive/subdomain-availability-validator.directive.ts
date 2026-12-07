import {Directive, inject} from "@angular/core";
import {AbstractControl, AsyncValidator, NG_ASYNC_VALIDATORS, ValidationErrors} from "@angular/forms";
import {Observable, of, timer} from "rxjs";
import {catchError, map, switchMap} from "rxjs/operators";
import {HttpService} from "@app/shared/services/http.service";

@Directive({
    selector: "[srcSubdomainAvailabilityValidator]",
    providers: [{
            provide: NG_ASYNC_VALIDATORS,
            useExisting: SubdomainAvailabilityValidatorDirective,
            multi: true
        }],
    standalone: true
})
export class SubdomainAvailabilityValidatorDirective implements AsyncValidator {
  private readonly httpService = inject(HttpService);

  validate(control: AbstractControl): Observable<ValidationErrors | null> {
    if (!control.value) {
      return of(null);
    }

    return timer(300).pipe(
      switchMap(() => this.httpService.requestSignupSubdomainCheck(JSON.stringify({subdomain: control.value}))),
      map((response) => response.available ? null : {subdomainAvailabilityValidator: true}),
      catchError(() => of(null))
    );
  }
}
