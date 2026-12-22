# SPDX-License-Identifier: AGPL-3.0-or-later
"""Records a person cannot open on their own pages stay closed everywhere else: the change log and its download, the
dashboard, Edit records, letters and energy works (security review of 21 December 2026)."""
from datetime import date, timedelta

import pytest
from django.contrib import admin
from django.contrib.auth.models import Group, User
from django.core.management import call_command
from django.test import Client
from django.urls import reverse

from apps.cases.models import Case, CaseNote, CaseType
from apps.core import access
from apps.core.models import AccessArea, AuditEntry, ModuleSettings
from apps.leases.models import Lease, Party
from apps.projects.models import BudgetLine, Project, ProjectMember, ProjectNote, ProjectProperty, ProjectType
from apps.properties.models import Property

pytestmark = [pytest.mark.django_db, pytest.mark.own_areas]


def _person(username, role, areas=()):
    user = User.objects.create_user(username, password="a-long-test-password")
    user.groups.add(Group.objects.get(name=role))
    user.access_areas.set(AccessArea.objects.filter(code__in=areas))
    return User.objects.get(pk=user.pk)


def _get(user, url, **params):
    client = Client()
    client.force_login(user)
    return client.get(url, params)


def _all_modules_on():
    settings = ModuleSettings.load()
    for flag in access.FLAGS.values():
        setattr(settings, flag, True)
    settings.save()


@pytest.fixture
def people():
    _all_modules_on()
    return {"viewer": _person("vera", "Viewers"), "surveyor": _person("sam", "Surveyors"),
            "lead": _person("lee", "Surveyors"), "member": _person("mo", "Contributors"),
            "finance": _person("fin", "Viewers", ["finance"]), "admin": _person("ada", "Administrators")}


@pytest.fixture
def secret(people):
    """A confidential project with a note and a budget line, and a confidential note on a case."""
    project = Project.objects.create(name="Secret site", project_type=ProjectType.objects.first(), confidential=True,
                                     lead=people["lead"], site_address="1 Hidden Lane")
    ProjectMember.objects.create(project=project, user=people["member"])
    note = ProjectNote.objects.create(project=project, text="Vendor will take a million")
    BudgetLine.objects.create(project=project, category="land", description="Hush money")
    prop = Property.objects.create(reference="P1", name="Hall", property_type="building")
    case = Case.objects.create(case_type=CaseType.objects.first(), title="Dispute", property=prop, owner=people["lead"])
    private = CaseNote.objects.create(case=case, text="Settle at any price", confidential=True)
    CaseNote.objects.create(case=case, text="An ordinary note")
    return {"project": project, "note": note, "case": case, "private": private, "prop": prop}


def _log(user):
    return " | ".join(access.audit_visible(user, AuditEntry.objects.all()).values_list("object_repr", flat=True))


def test_change_log_leaves_out_confidential_records(people, secret):
    for who in ("viewer", "surveyor", "finance"):
        text = _log(people[who])
        assert "An ordinary note" in text
        for hidden in ("Secret site", "Vendor will take", "Hush money", "Settle at any price"):
            assert hidden not in text, (who, hidden)
    for who in ("lead", "admin"):
        for shown in ("Secret site", "Vendor will take", "Hush money", "Settle at any price"):
            assert shown in _log(people[who]), (who, shown)
    member = _log(people["member"])
    assert "Vendor will take" in member and "Settle at any price" not in member


@pytest.mark.parametrize("url", ["/changes/", "/changes/?format=csv", "/?view=estate"])
def test_change_log_pages_and_download(people, secret, url):
    def body(user):
        return _get(user, url).content.decode()

    assert "Settle at any price" not in body(people["viewer"]) and "Secret site" not in body(people["viewer"])
    assert "Settle at any price" in body(people["admin"])


def test_change_page_of_a_confidential_record_is_not_found(people, secret):
    for record in (secret["private"], secret["note"], secret["project"]):
        entry = AuditEntry.objects.filter(object_id=str(record.pk), action="create",
                                          content_type__model=record._meta.model_name).get()
        url = reverse("change", args=[entry.pk])
        assert _get(people["viewer"], url).status_code == 404
        assert _get(people["admin"], url).status_code == 200


def test_records_stay_hidden_after_they_are_deleted(people, secret):
    secret["private"].delete()
    secret["note"].delete()
    assert "Settle at any price" not in _log(people["viewer"])
    assert "Vendor will take" not in _log(people["viewer"])
    assert "Vendor will take" in _log(people["lead"])  # still the project's lead
    secret["project"].delete()
    assert "Secret site" not in _log(people["viewer"]) and "Vendor will take" not in _log(people["lead"])
    assert "Secret site" in _log(people["admin"])


def test_open_projects_show_but_their_budgets_need_the_budget_rule(people):
    project = Project.objects.create(name="Open site", project_type=ProjectType.objects.first(), confidential=False,
                                     lead=people["lead"])
    line = BudgetLine.objects.create(project=project, category="works", description="Roof money")
    note = ProjectNote.objects.create(project=project, text="Public note")
    note.delete()
    line.delete()
    viewer = _log(people["viewer"])
    assert "Open site" in viewer and "Public note" in viewer and "Roof money" not in viewer
    assert "Roof money" in _log(people["finance"]) and "Roof money" in _log(people["lead"])


def test_a_change_naming_a_confidential_project_does_not_name_it(people, secret):
    case = secret["case"]
    case.project = secret["project"]
    case.save()
    entry = AuditEntry.objects.filter(object_id=str(case.pk), content_type__model="case", action="update").latest("pk")
    url = reverse("change", args=[entry.pk])
    text = _get(people["viewer"], url).content.decode()
    assert "A confidential project" in text and "Secret site" not in text
    assert "Secret site" in _get(people["admin"], url).content.decode()


def test_portal_messages_are_in_the_log_only_for_staff_who_answer_them(people):
    from apps.portal.models import PortalMessage

    tenant = Party.objects.create(name="Tenant Ltd", party_type="company")
    lease = Lease.objects.create(reference="L1", counterparty=tenant, term_start=date(2020, 1, 1))
    PortalMessage.objects.create(lease=lease, direction="in", text="We cannot pay")
    seen = {who: access.audit_visible(people[who], AuditEntry.objects.filter(content_type__app_label="portal")).count()
            for who in ("viewer", "surveyor", "admin")}
    assert seen["viewer"] == 0 and seen["surveyor"] and seen["admin"]


def _module_pages():
    return [(model, reverse(f"admin:{model._meta.app_label}_{model._meta.model_name}_changelist"))
            for model in admin.site._registry if model._meta.app_label in access.APP_MODULES]


def test_manage_data_follows_access_areas(people):
    """Every page of every optional module, so a page added later without the rule fails here."""
    everything = AccessArea.objects.create(name="Everything", code="all", modules=[m for m, _ in AccessArea.MODULES])
    full = _person("fay", "Surveyors")
    full.access_areas.add(everything)
    full = User.objects.get(pk=full.pk)
    pages = _module_pages()
    assert {m._meta.app_label for m, _url in pages} == set(access.APP_MODULES)
    for model, url in pages:
        assert _get(people["surveyor"], url).status_code == 403, model
        assert _get(people["surveyor"], url.rstrip("/") + "/add/").status_code == 403, model
        assert _get(full, url).status_code == 200, model
        assert _get(people["admin"], url).status_code == 200, model


def test_manage_data_closes_with_the_module(people):
    area = AccessArea.objects.create(name="Vals", code="vals", modules=["valuations"])
    people["surveyor"].access_areas.add(area)
    user = User.objects.get(pk=people["surveyor"].pk)
    url = reverse("admin:valuations_valuation_changelist")
    assert _get(user, url).status_code == 200
    settings = ModuleSettings.load()
    settings.valuation_enabled = False
    settings.save()
    assert _get(user, url).status_code == 403
    assert _get(people["admin"], url).status_code == 200  # so it can be set up before it is switched on


def test_manage_data_change_log_and_emails(people, secret):
    log = reverse("admin:core_auditentry_changelist")
    assert "Settle at any price" not in _get(people["surveyor"], log).content.decode()
    assert "Settle at any price" in _get(people["admin"], log).content.decode()
    emails = reverse("admin:core_outgoingemail_changelist")
    assert _get(people["surveyor"], emails).status_code == 403
    assert _get(people["admin"], emails).status_code == 200


def test_manage_data_does_not_offer_or_lose_a_confidential_project(people, secret):
    assert "Secret site" not in _get(people["surveyor"], reverse("admin:cases_case_add")).content.decode()
    case = secret["case"]
    case.project = secret["project"]
    case.owner = people["surveyor"]
    case.save()
    secret["prop"].managing_surveyor = people["surveyor"]
    secret["prop"].save()
    page = _get(people["surveyor"], reverse("admin:cases_case_change", args=[case.pk]))
    assert page.status_code == 200 and "Secret site" not in page.content.decode()
    assert "Secret site" in _get(people["admin"], reverse("admin:cases_case_change", args=[case.pk])).content.decode()


def test_energy_works_do_not_name_a_confidential_project(people, secret):
    from apps.energy.models import EnergyMeasure

    ProjectProperty.objects.create(project=secret["project"], property=secret["prop"])
    work = EnergyMeasure.objects.create(property=secret["prop"], title="Heat pump", kind=EnergyMeasure.Kind.values[0],
                                        project=secret["project"], installed_on=date.today() - timedelta(days=30))
    officer = _person("eve", "Surveyors", ["energy"])
    page = reverse("energy:property", args=[secret["prop"].pk])
    for url in (page, reverse("energy:works") + "?format=csv"):
        assert "Heat pump" in _get(officer, url).content.decode()
        assert "Secret site" not in _get(officer, url).content.decode()
        assert "Secret site" in _get(people["admin"], url).content.decode()
    from apps.energy.views import MeasureForm

    form = MeasureForm({"kind": work.kind, "title": "Heat pump 2", "status": work.status}, instance=work,
                       prop=secret["prop"], user=officer)
    assert form.is_valid(), form.errors
    form.save()
    work.refresh_from_db()
    assert work.title == "Heat pump 2" and work.project == secret["project"]


def test_surveyors_have_every_modules_permissions_after_one_migrate():
    held = Group.objects.get(name="Surveyors").permissions.values_list("content_type__app_label", flat=True)
    assert set(access.APP_MODULES) <= set(held)


def test_letters_follow_the_ledger_and_valuation_rules():
    from apps.documents import merge
    from apps.valuations.models import Valuation

    call_command("load_demo_data", verbosity=0)
    from apps.ledger import billing

    lease = next(x for x in Lease.objects.all() if billing.account(x).overdue > 0)
    owed = f"{billing.account(lease).overdue:,.2f}"
    legal, finance = _person("leg", "Contributors"), _person("fia", "Contributors", ["finance"])
    url = reverse("documents:create", args=["arrears-reminder"])
    assert owed not in _get(legal, url, lease=lease.pk).content.decode()
    assert owed in _get(finance, url, lease=lease.pk).content.decode()
    assert merge.context(lease=lease)["arrears_overdue"] == ""

    valued = Valuation.objects.first()
    url = reverse("documents:create", args=["valuation-instruction"])
    assert _get(legal, url, valuation=valued.pk).status_code == 403
    assert _get(legal, url).status_code == 403  # the list of valuations to choose from
    assert _get(_person("val", "Contributors", ["valuation"]), url, valuation=valued.pk).status_code == 200
