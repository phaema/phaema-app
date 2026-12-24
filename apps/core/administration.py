# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Administration page, and what Edit records (the Django admin) lists.

The admin holds two kinds of record: how PHAEMA runs (people, settings, the council's own lists, logs) and the
everyday records of the estate. Administrators find the first on the Administration page and the second under Edit
records. This arranges links only: who may open or change each kind is decided in roles.py, access.py and each admin
class, and every address stays the same."""
from django.contrib import admin
from django.shortcuts import render
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from . import access
from .models import ModuleSettings
from .roles import administrators_only, is_administrator

PEOPLE, SETTINGS, LISTS, CHECKS = "people", "settings", "lists", "checks"

SECTIONS = {
    PEOPLE: _("People and access"),
    SETTINGS: _("Council settings"),
    LISTS: _("Lists and templates"),
    CHECKS: _("Checks and records"),
}

# Each kind of record on the Administration page: its section and what it is for, in the order shown.
ON_PAGE = {
    "auth.user": (PEOPLE, _("Add people, set their role, reset a password or two-step sign-in.")),
    "core.accessarea": (PEOPLE, _("Which modules each group of people can open.")),
    "core.surveyorlevel": (PEOPLE, _("Name the three levels of surveyor, and choose who can download and share reports.")),
    "auth.group": (PEOPLE, _("PHAEMA's four roles, to read only.")),
    "connectors.ssogroupmapping": (PEOPLE, _("Give roles and access areas from the council's sign-in groups.")),
    "core.cover": (PEOPLE, _("Everyone covering for someone else, now and in the past.")),
    "core.accountrequest": (PEOPLE, _("Approve requests for an account on a public test site.")),
    "core.modulesettings": (SETTINGS, _("Switch modules on; letters, rent invoices, maps, security, single sign-on, "
                                        "Microsoft 365 and reminders.")),
    "valuations.valuationsettings": (SETTINGS, _("Year end, thresholds, valuation cycle and the index for insurance figures.")),
    "energy.energysettings": (SETTINGS, _("Baseline year, tenant-paid buildings, and what departments see and send.")),
    "ai.aiapp": (SETTINGS, _("Apps allowed to connect to the AI assistant.")),
    "cases.casetype": (LISTS, _("Stages, approvals, fees, checklists and target times for each kind of case.")),
    "documents.documenttemplate": (LISTS, _("Wording of letters and notices.")),
    "projects.projecttype": (LISTS, _("Kinds of project and the names of their phases.")),
    "properties.portfolio": (LISTS, _("The council's portfolios, who manages each one and the departments it serves.")),
    "properties.propertyuse": (LISTS, _("What properties are used for.")),
    "properties.purposecategory": (LISTS, _("Why the council holds property, in more detail.")),
    "properties.assetstrategyoption": (LISTS, _("The strategies a property can be given, such as retain or dispose.")),
    "strategy.healthquestion": (LISTS, _("Questions in the yearly asset management health check.")),
    "leases.indexseries": (LISTS, _("CPI, RPI and other indices used for rent reviews.")),
    "ledger.baserate": (LISTS, _("Used for interest on late rent.")),
    "ledger.chasestage": (LISTS, _("When overdue rent is chased, and with which letter.")),
    "servicecharges.costheading": (LISTS, _("Headings for service charge budgets and spending.")),
    "compliance.compliancetype": (LISTS, _("Kinds of certificate and inspection, and how often they are due.")),
    "valuations.assetclass": (LISTS, _("Valuation bases and cycles for the accounts.")),
    "valuations.valuer": (LISTS, _("Internal and external valuers.")),
    "valuations.indexpoint": (LISTS, _("Figures used to update valuations and reinstatement costs between reviews.")),
    "space.costline": (LISTS, _("Kinds of running cost shared between departments.")),
    "space.usemeasure": (LISTS, _("How public use is counted, such as visits.")),
    "energy.fuel": (LISTS, _("Fuels and utilities, and their units.")),
    "energy.factorset": (LISTS, _("The government's conversion factors for each year.")),
    "core.securityevent": (CHECKS, _("Sign-ins refused, codes paused and other security events.")),
    "core.auditentry": (CHECKS, _("Every change recorded, as stored. Changes, in the menu, is easier to read.")),
    "core.outgoingemail": (CHECKS, _("Emails PHAEMA has sent to tenants, and any that failed.")),
    "core.textcopy": (CHECKS, _("Scanned documents being read, and any that could not be.")),
    "core.apitoken": (CHECKS, _("Keys that let other systems connect. Make and cancel them here.")),
    "ai.connection": (CHECKS, _("Who has connected the AI assistant.")),
    "ai.toolcall": (CHECKS, _("What the AI assistant was asked for.")),
}

# Everyday records: these stay under Edit records. A test checks that every kind of record is in one list or the other.
RECORDS = {
    "cases": ("case", "sitevisit"),
    "compliance": ("action", "buildingdocument", "buildingsafety", "certificate", "requirement"),
    "energy": ("carbontarget", "energymeasure", "meter"),
    "leases": ("lease", "leaseevent", "party"),
    "maintenance": ("component", "contract", "contractor", "job", "plannedtask"),
    "portal": ("contactchange", "portalaccount"),
    "properties": ("assetstrategy", "inspireparcel", "property", "suitabilityassessment", "title"),
    "servicecharges": ("schedule", "scheduleyear"),
    "space": ("buildingcost", "costsharing", "headcount", "occupancycount", "occupation", "occupier", "space",
              "usefigure", "yearlyconfirmation"),
    "strategy": ("estatestrategy", "healthcheck", "objective"),
    "valuations": ("auditreview", "classification", "reinstatementcost", "valuation"),
}

# Edit records follows the order of the main menu.
APP_ORDER = ("properties", "leases", "cases", "portal", "ledger", "servicecharges", "valuations", "maintenance",
             "compliance", "space", "energy", "strategy")


def _label(entry):
    return entry["model"]._meta.label_lower


def _in_reach(app_list):
    return {_label(entry): entry for app in app_list for entry in app["models"]}


def on_administration_page(request):
    """Whether the admin page being shown is for something listed on the Administration page."""
    match = request.resolver_match
    name = (match.url_name or "") if match and match.app_name == "admin" else ""
    return any(name.startswith(label.replace(".", "_") + "_") for label in ON_PAGE)


def sections(app_list, link=lambda entry: entry["admin_url"]):
    """The Administration page's sections, with the entries this administrator can open."""
    reach = _in_reach(app_list)
    out = []
    for key, title in SECTIONS.items():
        rows = [{**reach[label], "description": text, "admin_url": link(reach[label])}
                for label, (section, text) in ON_PAGE.items() if section == key and label in reach]
        out.append({"key": key, "name": title, "rows": rows})
    return out


def arrange(request, app_list):
    """What the admin's front page and side menu list. An administrator working on something from the Administration
    page sees that page's sections; otherwise everyone sees the records they can change, or with ?all=1 every record
    they can open. People who are not administrators have no Administration page, so nothing is left out for them."""
    admin_user = is_administrator(request.user)
    if admin_user and on_administration_page(request):
        return [{"name": s["name"], "app_label": f"administration-{s['key']}", "has_module_perms": True,
                 "app_url": f"{reverse('administration')}#{s['key']}", "models": s["rows"]}
                for s in sections(app_list) if s["rows"]]
    everything = bool(request.GET.get("all"))
    out = []
    for app in app_list:
        models = [m for m in app["models"] if not (admin_user and _label(m) in ON_PAGE)
                  and (everything or m["perms"].get("change") or m["perms"].get("add"))]
        if models:
            out.append({**app, "models": models})
    order = {label: n for n, label in enumerate(APP_ORDER)}
    return sorted(out, key=lambda app: order.get(app["app_label"], len(order)))


@administrators_only
def administration(request):
    off = {app for app, module in access.APP_MODULES.items() if not access.switched_on(module)}

    def link(entry):
        if _label(entry) == "core.modulesettings":  # there is only one, so open it rather than a list of one
            return reverse("admin:core_modulesettings_change", args=[ModuleSettings.load().pk])
        return entry["admin_url"]

    found = {s["key"]: s for s in sections(admin.site.everything(request), link)}
    for section in found.values():
        for row in section["rows"]:
            row["off"] = row["model"]._meta.app_label in off
    found[PEOPLE]["rows"][1:1] = [
        {"name": _("Hand over work"), "admin_url": reverse("hand-over"),
         "description": _("Move a leaver's properties, cases and tasks to colleagues in one step.")},
        {"name": _("Arrange cover"), "admin_url": reverse("cover"),
         "description": _("Let someone see another person's patch while they are away.")}]
    found[SETTINGS]["rows"][1:1] = [
        {"name": _("Microsoft 365"), "admin_url": reverse("microsoft-365"),
         "description": _("Check the connection, send a test email and update the shared calendar.")}]
    return render(request, "core/administration.html", {"sections": found.values()})
