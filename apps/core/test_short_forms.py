# SPDX-License-Identifier: AGPL-3.0-or-later
"""The short forms for a new letting and a new property."""
from datetime import date
from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image

from apps.leases.models import Lease, LeaseDocument, Party
from apps.properties.models import Property

pytestmark = pytest.mark.django_db
NEW = "/leases/new/"


@pytest.fixture
def ann(make_user):
    return make_user("ann", "Surveyors", first_name="Ann", is_staff=True)


@pytest.fixture
def unit(ann):
    return Property.objects.create(reference="U-1", name="Unit 1", property_type="unit", managing_surveyor=ann,
                                   occupation="vacant", vacant_since=date(2026, 1, 1))


def pdf(name="lease.pdf"):
    return SimpleUploadedFile(name, b"%PDF-1.4\n%%EOF", content_type="application/pdf")


def photo(name):
    out = BytesIO()
    Image.new("RGB", (400, 600), "white").save(out, "JPEG")
    return SimpleUploadedFile(name, out.getvalue(), content_type="image/jpeg")


def answers(unit, **changes):
    return {k: v for k, v in {
        "premises": unit.pk, "who": "new", "new_name": "Brook  Joinery Ltd", "new_type": "company",
        "new_email": "office@brook.example", "reference": "DL-0042", "agreement_type": "lease", "status": "current",
        "term_start": "2026-12-25", "term_end": "2036-12-24", "security_of_tenure": "contracted_out",
        "annual_rent": "12000", "rent_frequency": "quarter_days", "vat": "yes", "review_basis": "om_up",
        "review_interval_years": "5", "repairing": "iri", "repair_details": "Tenant decorates every 5 years",
        "insurance": "landlord_recharged", "service_charge": "yes", "rates": "tenant",
        "agreement_file": pdf(), **changes}.items() if v is not None}


def errors(resp):
    assert resp.status_code == 200
    return resp.context["form"].errors


def test_one_page_records_the_letting(client, ann, unit):
    client.force_login(ann)
    page = client.get(f"{NEW}?property={unit.pk}").content.decode()
    assert f'<option value="{unit.pk}" selected>' in page
    resp = client.post(NEW, answers(unit, break_date="2031-12-25", break_by="tenant", break_notice="6"), follow=True)
    lease = Lease.objects.get(reference="DL-0042")
    assert lease.counterparty.name == "Brook Joinery Ltd" and lease.counterparty.email == "office@brook.example"
    assert list(lease.properties.all()) == [unit] and lease.direction == "out"
    assert (lease.repairing, lease.insurance, lease.repair_details) == (
        "iri", "landlord_recharged", "Tenant decorates every 5 years")
    assert lease.vat_chargeable and lease.service_charge_payable and lease.rates_excluded
    assert lease.next_review_date == date(2031, 12, 25)
    assert lease.breaks.get().notice_deadline == date(2031, 6, 25)
    assert lease.rent_schedule.get().annual_rent == 12000
    assert lease.events.count() >= 3
    assert {e.assigned_to for e in lease.events.all()} == {ann}
    doc = lease.documents.get()
    assert doc.document_type == LeaseDocument.DocumentType.LEASE and not doc.shared_with_tenant
    unit.refresh_from_db()
    assert unit.occupation == "let" and unit.vacant_since is None
    assert "Tenant decorates every 5 years" in resp.content.decode()


def test_liabilities_and_the_copy_must_be_answered(client, ann, unit):
    client.force_login(ann)
    blank = dict.fromkeys(("repairing", "insurance", "service_charge", "rates", "vat", "agreement_file"))
    found = errors(client.post(NEW, answers(unit, **blank)))
    assert set(blank) <= set(found) and not Lease.objects.exists() and not Party.objects.exists()
    resp = client.post(NEW, answers(unit, repairing="unknown", insurance="unknown", agreement_file=None,
                                    no_copy="on"), follow=True)
    lease = Lease.objects.get()
    assert (lease.repairing, lease.insurance) == ("", "") and not lease.documents.exists()
    assert "No copy of the agreement is held yet" in resp.content.decode()


def test_photos_of_the_pages_become_one_pdf(client, ann, unit):
    import pikepdf

    client.force_login(ann)
    resp = client.post(NEW, answers(unit, status="proposed", agreement_file=[photo("1.jpg"), photo("2.jpg")],
                                    schedule_file=pdf("schedule.pdf")))
    assert resp.status_code == 302
    docs = {d.document_type: d for d in Lease.objects.get().documents.all()}
    assert set(docs) == {"heads", "schedule"}  # proposed terms, so not the signed copy
    with pikepdf.open(docs["heads"].file) as made:
        assert len(made.pages) == 2
    unit.refresh_from_db()
    assert unit.occupation == "vacant"


@pytest.mark.parametrize("files", [
    [SimpleUploadedFile("lease.docx", b"PK\x03\x04")], [SimpleUploadedFile("lease.pdf", b"<html>")],
    [SimpleUploadedFile("page.jpg", b"not a photo")], [pdf(), photo("1.jpg")]])
def test_other_files_are_refused(client, ann, unit, files):
    client.force_login(ann)
    assert "agreement_file" in errors(client.post(NEW, answers(unit, agreement_file=files)))


@pytest.mark.parametrize(("changes", "field"), [
    ({"who": "held"}, "tenant"), ({"new_name": ""}, "new_name"), ({"new_name": "acme LTD"}, "new_name"),
    ({"annual_rent": ""}, "annual_rent"), ({"rent_frequency": "peppercorn"}, "rent_frequency"),
    ({"review_interval_years": ""}, "next_review_date"), ({"term_end": "2020-01-01"}, "term_end"),
    ({"break_notice": "6"}, "break_date"), ({"break_date": "2040-01-01", "break_by": "tenant"}, "break_date"),
    ({"term_start": ""}, "term_start"), ({"interest": ""}, None)])
def test_answers_that_do_not_fit(client, ann, unit, changes, field):
    Party.objects.create(name="Acme Ltd", party_type="company")
    client.force_login(ann)
    resp = client.post(NEW, answers(unit, **changes))
    if field is None:
        assert resp.status_code == 302
    else:
        assert field in errors(resp) and f'href="#id_{field}"' in resp.content.decode()


def test_peppercorn_existing_tenant_and_another_live_letting(client, ann, unit):
    acme = Party.objects.create(name="Acme Ltd", party_type="company")
    old = Lease.objects.create(reference="DL-0041", agreement_type="lease", counterparty=acme,
                               term_start=date(2016, 1, 1))
    old.properties.add(unit)
    client.force_login(ann)
    assert 'value="DL-0042"' in client.get(NEW).content.decode()  # the next reference
    resp = client.post(NEW, answers(unit, who="held", tenant=acme.pk, new_name=None, annual_rent="",
                                    rent_frequency="peppercorn", review_basis="none", review_interval_years=""),
                       follow=True)
    assert Lease.objects.get(reference="DL-0042").annual_rent == 0 and Party.objects.count() == 1
    assert "DL-0041, still live" in resp.content.decode()


def test_only_their_own_properties_and_only_those_who_may_add(client, ann, unit, make_user):
    theirs = Property.objects.create(reference="U-2", name="Unit 2", property_type="unit")
    client.force_login(ann)
    assert "premises" in errors(client.post(NEW, answers(theirs)))
    client.force_login(make_user("vic", "Viewers"))
    for url in (NEW, reverse("properties:new")):
        assert client.get(url).status_code == 403 and client.post(url, {}).status_code == 403
    client.logout()
    assert client.get(NEW).status_code == 302


def test_a_new_property(client, ann, unit, make_user):
    url = reverse("properties:new")
    client.force_login(ann)
    assert "managing_surveyor" not in client.get(url).context["form"].fields
    other = Property.objects.create(reference="E-9", name="Estate", property_type="estate")
    base = {"reference": "U-3", "name": "Kiosk", "property_type": "unit", "postcode": "ox49 5aa"}
    assert "parent" in errors(client.post(url, {**base, "parent": other.pk}))
    assert "vacant_since" in errors(client.post(url, {**base, "vacant_since": "2026-01-01"}))
    assert "reference" in errors(client.post(url, {**base, "reference": "U-1"}))
    assert client.post(url, {**base, "parent": unit.pk, "managing_surveyor": ""}).status_code == 302
    kiosk = Property.objects.get(reference="U-3")
    assert kiosk.managing_surveyor == ann and kiosk.parent == unit and kiosk.postcode == "OX49 5AA"
    client.force_login(make_user("adam", "Administrators"))
    assert client.post(url, {**base, "reference": "U-4", "managing_surveyor": ann.pk}).status_code == 302
    assert Property.objects.get(reference="U-4").managing_surveyor == ann
