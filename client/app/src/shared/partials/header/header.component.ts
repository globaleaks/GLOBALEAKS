import {Component, TemplateRef, inject, input} from "@angular/core";
import {AppConfigService} from "@app/services/root/app-config.service";
import {AppDataService} from "@app/app-data.service";
import {ThemeService} from "@app/shared/theme/theme.service";
import {UtilsService} from "@app/shared/services/utils.service";

import {UserComponent} from "./template/user/user.component";
import {TranslatePipe} from "@ngx-translate/core";

@Component({
    selector: "src-header",
    templateUrl: "./header.component.html",
    standalone: true,
    imports: [UserComponent, TranslatePipe]
})
export class HeaderComponent {
  appConfig = inject(AppConfigService);
  appDataService = inject(AppDataService);
  protected themeService = inject(ThemeService);
  protected utilsService = inject(UtilsService);

  // The sections of the role, which on a phone open from the menu of the session
  readonly navItems = input<TemplateRef<unknown> | null>(null);
}
