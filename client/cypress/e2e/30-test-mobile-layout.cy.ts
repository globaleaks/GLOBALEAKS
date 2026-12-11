import * as pages from "../support/pages";

describe("pages on a phone and on a tablet", () => {
  const checkWidth = () => {
    for (const viewport of ["iphone-6", "ipad-2"] as const) {
      cy.viewport(viewport);
      cy.waitForPageIdle();
      cy.wait(200);
      cy.window().should((win) => {
        expect(win.document.documentElement.scrollWidth, "width of the page").to.be.at.most(win.innerWidth);
      });
    }
  };

  const checkPages = (urls: string[]) => {
    for (const url of urls) {
      cy.visit(url);
      checkWidth();
    }
  };

  it("should fit the public pages", () => {
    checkPages(["/#/", "/#/submission"]);
  });

  it("should fit the report of the whistleblower", () => {
    pages.WhistleblowerPage.performSubmission(1).then((receipt) => {
      cy.login_whistleblower(String(receipt));
      cy.get("#TipInfoBox").should("be.visible");
      checkWidth();
    });
  });

  it("should fit the pages of the recipient", () => {
    cy.login_receiver();
    cy.visit("/#/recipient/reports");
    cy.get("#tip-0").first().click();
    cy.get("#TipInfoBox").should("be.visible");
    checkWidth();
    checkPages(["/#/recipient/reports", "/#/recipient/preferences"]);
    cy.get("button.nav-link.auditlog").click();
    checkWidth();
    cy.logout();
  });

  it("should fit the pages of the administrator", () => {
    cy.login_admin();
    checkPages(["/#/admin/home", "/#/admin/settings", "/#/admin/users", "/#/admin/channels", "/#/admin/questionnaires",
      "/#/admin/notifications", "/#/admin/network", "/#/admin/sites", "/#/admin/casemanagement", "/#/admin/statistics",
      "/#/admin/sites?tab=exchanges", "/#/admin/network?tab=url_redirects", "/#/admin/support", "/#/admin/auditlog"]);
    for (const tab of ["users", "reports", "scheduled_jobs"]) {
      cy.get(`[data-cy=${tab}]`).click();
      checkWidth();
    }
    cy.logout();
  });

  it("should fit the requests of the custodian", () => {
    cy.login_custodian();
    checkPages(["/#/custodian/requests"]);
    cy.logout();
  });

  it("should fit the statistics of the analyst", () => {
    cy.login_analyst();
    checkPages(["/#/analyst/statistics", "/#/analyst/statistics?tab=statistical_reports"]);
    cy.logout();
  });
});
