# SPDX-License-Identifier: AGPL-3.0-or-later
"""A fictional county-sized estate for performance trials (make_large_estate).

Everything is invented and marked "Large estate trial". Records are written in bulk, so the usual save() logic,
audit entries and reference numbering are skipped where they would make building the estate take hours; lease
events are made the normal way (workflow.sync_events) because so much of PHAEMA reads them. Files are tiny
placeholders, so it is the number of documents that is tested, not disk space.

At scale 1 (a county or unitary council):
    8,000 properties (1,600 sites, 2,400 buildings, 4,000 units) with boundaries across a 60 by 40 km county
    2,500 parties and 3,000 leases and licences, with up to 10 years of quarterly charges and receipts
    5,000 cases, 20,000 maintenance jobs, 4,800 planned tasks, 200 contractors
    7,200 compliance requirements with three certificates each, 1,500 condition surveys with 10 findings each
    about 50,000 documents and photos
    200 staff: 5 administrators, 120 surveyors, 40 contributors and 35 viewers, spread across the access areas
"""
import random
from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.gis.geos import MultiPolygon, Polygon
from django.db import transaction

MARK = "Large estate trial"
SIZES = {"sites": 1600, "buildings": 2400, "units": 4000, "parties": 2500, "leases": 3000, "cases": 5000,
         "jobs": 20000, "contractors": 200, "surveys": 1500, "staff": 200}
WORDS = ("Ash", "Beech", "Cedar", "Elm", "Hazel", "Larch", "Maple", "Oak", "Rowan", "Willow", "Alder", "Holly",
         "Birch", "Yew", "Poplar", "Lime")
PLACES = ("Market", "Mill", "Station", "Church", "Bridge", "Castle", "Park", "Green", "Quay", "Abbey", "Forge",
          "Wharf", "Meadow", "Orchard", "Granary", "Tannery")
KINDS_OF_SITE = ("Business Park", "Depot", "Industrial Estate", "Civic Centre", "Retail Parade", "Community Hub",
                 "Leisure Centre", "Farm", "Car Park", "Workshops")
TRADES = ("Roofing", "Electrical", "Plumbing", "Building", "Fire safety", "Lifts", "Grounds", "Decorating")


def _jpeg():
    from PIL import Image

    out = BytesIO()
    Image.new("RGB", (64, 48), (120, 140, 110)).save(out, "JPEG", quality=60)
    return out.getvalue()


PDF = (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj "
       b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n")


class Builder:
    def __init__(self, scale=1.0, seed=2026, today=None, out=print, prefix="LE"):
        self.n = {k: max(1, int(v * scale)) for k, v in SIZES.items()}
        self.rng = random.Random(seed)  # noqa: S311 - invented test data, repeatable on purpose
        self.today = today or date.today()
        self.out = out
        self.media = Path(settings.MEDIA_ROOT)
        self.jpeg = _jpeg()
        self.files = 0
        self.p = prefix  # property references start <prefix>-, agreements <prefix>L-, so a second estate can be added

    def file(self, name, content):
        path = self.media / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        self.files += 1
        return name

    def uid(self):
        return "%032x" % self.rng.getrandbits(128)

    def date_between(self, start, end):
        return start + timedelta(days=self.rng.randrange(max(1, (end - start).days)))

    @transaction.atomic
    def build(self):
        self.staff()
        self.properties()
        self.leases()
        self.ledger()
        self.events()
        self.cases()
        self.maintenance()
        self.compliance()
        self.documents()
        self.out(f"Files written: {self.files:,}")

    # ------------------------------------------------------------ people

    def staff(self):
        from apps.core.models import AccessArea

        User = get_user_model()
        existing = User.objects.filter(username__startswith="trial.")
        if existing.exists():  # a second estate shares the first one's staff
            self.surveyors = list(existing.filter(groups__name="Surveyors").order_by("pk"))
            self.admins = list(existing.filter(groups__name="Administrators").order_by("pk"))
            return
        groups = {g.name: g for g in Group.objects.all()}
        areas = list(AccessArea.objects.all())
        split = [("Administrators", 0.025), ("Surveyors", 0.6), ("Contributors", 0.2), ("Viewers", 0.175)]
        total = max(20, self.n["staff"])  # enough for every role, even on a tiny estate
        made = []
        i = 0
        for role, share in split:
            for _k in range(max(1, round(total * share))):
                i += 1
                u = User(username=f"trial.{role.lower()[:-1]}{i:03d}", first_name=self.rng.choice(WORDS),
                         last_name=f"{self.rng.choice(PLACES)}son", email=f"trial{i:03d}@example.org",
                         is_staff=role in ("Administrators", "Surveyors"), is_superuser=role == "Administrators")
                u.set_unusable_password()
                made.append((u, role))
        User.objects.bulk_create([u for u, _r in made])
        users = {u.username: u for u in User.objects.filter(username__startswith="trial.")}
        Through = User.groups.through
        Through.objects.bulk_create([Through(user_id=users[u.username].pk, group_id=groups[r].pk) for u, r in made])
        self.surveyors = [users[u.username] for u, r in made if r == "Surveyors"]
        self.admins = [users[u.username] for u, r in made if r == "Administrators"]
        # Surveyors are in every area; contributors and viewers in one area each; a fifth of surveyors in none.
        Member = type(areas[0]).members.through if areas else None
        if Member:
            rows = []
            for j, s in enumerate(self.surveyors):
                if j % 5:
                    rows += [Member(accessarea_id=a.pk, user_id=s.pk) for a in areas]
            for u, r in made:
                if r in ("Contributors", "Viewers"):
                    rows.append(Member(accessarea_id=self.rng.choice(areas).pk, user_id=users[u.username].pk))
            Member.objects.bulk_create(rows)
        self.out(f"Staff: {len(made)}")

    # ------------------------------------------------------------ the estate

    def properties(self):
        from apps.properties.models import Property

        rng, rows = self.rng, []
        ox, oy = 420000, 230000  # a fictional county, 60 by 40 km
        n_sites = self.n["sites"]
        cols = int((n_sites * 1.5) ** 0.5) + 1
        site_rows = []
        for i in range(n_sites):
            x = ox + (i % cols) * (60000 // cols) + rng.randrange(200)
            y = oy + (i // cols) * (40000 // max(1, n_sites // cols)) + rng.randrange(200)
            kind = rng.choice(KINDS_OF_SITE)
            site_rows.append(Property(
                reference=f"{self.p}-{i + 1:05d}", name=f"{rng.choice(WORDS)} {rng.choice(PLACES)} {kind}",
                property_type="land" if kind == "Farm" else "site", tenure="freehold", occupation="part_let",
                boundary=MultiPolygon(Polygon(((x, y), (x + 180, y), (x + 180, y + 120), (x, y + 120), (x, y))), srid=27700),
                easting=x + 90, northing=y + 60, managing_surveyor=rng.choice(self.surveyors), notes=MARK))
        Property.objects.bulk_create(site_rows, batch_size=1000)
        mine = Property.objects.filter(reference__startswith=f"{self.p}-")
        sites = list(mine.filter(parent__isnull=True).order_by("pk"))
        for k in range(self.n["buildings"]):
            site = sites[k % len(sites)]
            x, y = site.easting - 80 + (k // len(sites)) * 60, site.northing - 50
            rows.append(Property(
                reference=f"{site.reference}-B{k // len(sites) + 1}", name=f"Block {k // len(sites) + 1}, {site.name}",
                property_type="building", parent=site, tenure="freehold", occupation="part_let",
                boundary=MultiPolygon(Polygon(((x, y), (x + 50, y), (x + 50, y + 40), (x, y + 40), (x, y))), srid=27700),
                easting=x + 25, northing=y + 20, managing_surveyor=site.managing_surveyor, built_year=rng.randrange(1890, 2020),
                notes=MARK))
        Property.objects.bulk_create(rows, batch_size=1000)
        self.buildings = list(mine.filter(property_type="building").order_by("pk"))
        rows = []
        for k in range(self.n["units"]):
            b = self.buildings[k % len(self.buildings)]
            rows.append(Property(
                reference=f"{b.reference}-U{k // len(self.buildings) + 1:02d}",
                name=f"Unit {k // len(self.buildings) + 1}, {b.name}", property_type="unit", parent=b,
                tenure="freehold", occupation="vacant", easting=b.easting, northing=b.northing,
                managing_surveyor=b.managing_surveyor, notes=MARK))
        Property.objects.bulk_create(rows, batch_size=1000)
        self.units = list(mine.filter(property_type="unit").order_by("pk"))
        self.sites = sites
        self.out(f"Properties: {len(sites) + len(self.buildings) + len(self.units):,}")

    def leases(self):
        from apps.leases.models import Lease, Party
        from apps.properties.models import Property

        rng = self.rng
        Party.objects.bulk_create([Party(
            name=f"{rng.choice(WORDS)} {rng.choice(PLACES)} {rng.choice(['Ltd', 'LLP', 'Trading', 'CIC'])} {i + 1}",
            party_type=rng.choice(["company", "company", "llp", "sole_trader", "charity"]),
            email=f"party{i + 1}@example.org", notes=f"{MARK} {self.p}") for i in range(self.n["parties"])],
            batch_size=1000)
        parties = list(Party.objects.filter(notes=f"{MARK} {self.p}"))
        let = rng.sample(self.units, min(self.n["leases"], len(self.units)))
        rows = []
        for i, unit in enumerate(let):
            start = self.date_between(self.today - timedelta(days=15 * 365), self.today - timedelta(days=30))
            years = rng.choice([3, 5, 10, 15, 20, 25])
            licence = i % 6 == 0
            rows.append(Lease(
                reference=f"{self.p}L-{i + 1:05d}", agreement_type="licence" if licence else "lease",
                counterparty=rng.choice(parties), term_start=start,
                term_end=start + timedelta(days=365 * (1 if licence else years) - 1),
                annual_rent=Decimal(rng.randrange(30, 900) * 100), rent_frequency="quarter_days",
                review_basis="none" if licence or years < 5 else "om_up",
                review_interval_years=None if licence or years < 5 else 5,
                next_review_date=None if licence or years < 5 else start + timedelta(days=365 * 5),
                security_of_tenure="na" if licence else "inside", premises_description=unit.name,
                notes=MARK))
        Lease.objects.bulk_create(rows, batch_size=1000)
        self.leases_ = list(Lease.objects.filter(reference__startswith=f"{self.p}L-").order_by("pk"))
        Link = Lease.properties.through
        Link.objects.bulk_create([Link(lease_id=lease.pk, property_id=unit.pk) for lease, unit in zip(
            self.leases_, let, strict=True)], batch_size=2000)
        Property.objects.filter(pk__in=[u.pk for u in let]).update(occupation="let")
        self.out(f"Parties: {len(parties):,}; agreements: {len(self.leases_):,}")

    def ledger(self):
        from apps.ledger.models import Charge, Receipt

        quarter_days = [(3, 25), (6, 24), (9, 29), (12, 25)]
        charges, ten_years = [], self.today - timedelta(days=3652)
        for lease in self.leases_:
            start = max(lease.term_start, ten_years)
            end = min(lease.term_end or self.today, self.today)
            for year in range(start.year, end.year + 1):
                for q, (m, d) in enumerate(quarter_days):
                    due = date(year, m, d)
                    if due < start or due > end:
                        continue
                    nxt = date(year + (q == 3), quarter_days[(q + 1) % 4][0], quarter_days[(q + 1) % 4][1])
                    net = (lease.annual_rent / 4).quantize(Decimal("0.01"))
                    charges.append(Charge(lease=lease, description=f"Rent {due:%d %b %Y} to {nxt - timedelta(days=1):%d %b %Y}",
                                          period_start=due, period_end=nxt - timedelta(days=1),
                                          issue_date=due - timedelta(days=21), due_date=due, net=net, gross=net))
        Charge.objects.bulk_create(charges, batch_size=5000)
        receipts, behind = [], set(self.rng.sample([lease.pk for lease in self.leases_], len(self.leases_) // 8))
        latest = {}
        mine = Charge.objects.filter(lease__in=self.leases_).only("pk", "lease_id", "due_date", "gross")
        for c in mine.order_by("due_date"):
            latest[c.lease_id] = c
        for c in mine.iterator():
            if c.lease_id in behind and latest[c.lease_id].pk == c.pk:
                continue  # an eighth of tenants owe the latest quarter
            receipts.append(Receipt(lease_id=c.lease_id, received_on=c.due_date + timedelta(days=c.pk % 9),
                                    amount=c.gross, payment_reference=f"{self.p}-RCPT-{c.pk:07d}", notes=MARK))
        Receipt.objects.bulk_create(receipts, batch_size=5000)
        self.out(f"Ledger: {len(charges):,} charges and {len(receipts):,} receipts")

    def events(self):
        from apps.leases.workflow import sync_events

        for lease in self.leases_:
            sync_events(lease, self.today)
        from apps.leases.models import LeaseEvent

        events = LeaseEvent.objects.filter(lease__in=self.leases_)
        # Give each open event to the managing surveyor of the leased property.
        for e in events.select_related("lease").prefetch_related("lease__properties"):
            prop = next(iter(e.lease.properties.all()), None)
            if prop and prop.managing_surveyor_id and not e.assigned_to_id:
                e.assigned_to_id = prop.managing_surveyor_id
        LeaseEvent.objects.bulk_update(list(events), ["assigned_to"], batch_size=2000)
        self.out(f"Lease events: {events.count():,}")

    def cases(self):
        from django.db.models import Max

        from apps.cases.models import Case, CaseType

        rng, types = self.rng, list(CaseType.objects.all())
        per_year = dict(Case.objects.values_list("year").annotate(n=Max("number")))
        rows = []
        for _k in range(self.n["cases"]):
            year = rng.choice([2019, 2020, 2021, 2022, 2023, 2024, 2025, 2025, 2026, 2026, 2026])
            per_year[year] = per_year.get(year, 0) + 1
            received = self.date_between(date(year, 1, 1), min(date(year, 12, 31), self.today))
            open_ = year == self.today.year or (year == self.today.year - 1 and rng.random() < 0.3)
            prop = rng.choice(self.units + self.buildings)
            rows.append(Case(
                year=year, number=per_year[year], case_type=rng.choice(types),
                title=f"{rng.choice(['Licence for', 'Enquiry about', 'Request for', 'Review of'])} {prop.name}",
                status="open" if open_ else "closed", stage="assessing" if open_ else "completing",
                owner=prop.managing_surveyor, received_on=received, target_date=received + timedelta(days=56),
                decision="none" if open_ else rng.choice(["approved", "conditions", "refused", "withdrawn"]),
                decision_on=None if open_ else received + timedelta(days=rng.randrange(10, 80)),
                closed_on=None if open_ else received + timedelta(days=90), property=prop, crm_reference=MARK))
        Case.objects.bulk_create(rows, batch_size=2000)
        self.out(f"Cases: {len(rows):,}")

    def maintenance(self):
        from apps.maintenance.models import ConditionSurvey, Contractor, Job, PlannedTask, SurveyItem

        rng = self.rng
        Contractor.objects.bulk_create([Contractor(
            name=f"{rng.choice(WORDS)} {rng.choice(TRADES)} {i + 1}", trades=rng.choice(TRADES),
            email=f"contractor{i + 1}@example.org", approved=True, notes=MARK) for i in range(self.n["contractors"])])
        contractors = list(Contractor.objects.filter(notes=MARK))
        from django.db.models import Max

        per_year = dict(Job.objects.values_list("year").annotate(n=Max("number")))
        jobs = []
        for _k in range(self.n["jobs"]):
            year = rng.choice([2020, 2021, 2022, 2023, 2024, 2025, 2026, 2026])
            per_year[year] = per_year.get(year, 0) + 1
            reported = self.date_between(date(year, 1, 1), min(date(year, 12, 31), self.today))
            done = year < self.today.year or rng.random() < 0.6
            b = rng.choice(self.buildings)
            jobs.append(Job(
                year=year, number=per_year[year], property=b, title=f"{rng.choice(TRADES)} repair",
                description=MARK, reported_on=reported, priority=rng.choice(["urgent", "routine", "routine", "planned"]),
                target_date=reported + timedelta(days=28), status="completed" if done else rng.choice(["reported", "ordered"]),
                owner=b.managing_surveyor, contractor=rng.choice(contractors),
                estimate=Decimal(rng.randrange(1, 80) * 50), completed_on=reported + timedelta(days=20) if done else None,
                actual_cost=Decimal(rng.randrange(1, 80) * 50) if done else None))
        Job.objects.bulk_create(jobs, batch_size=5000)
        PlannedTask.objects.bulk_create([PlannedTask(
            property=b, title=t, frequency_months=f, next_due=self.date_between(self.today, self.today + timedelta(days=365)))
            for b in self.buildings for t, f in (("Gutter clearance", 12), ("Roof inspection", 24))], batch_size=5000)
        surveyed = rng.sample(self.buildings, min(self.n["surveys"], len(self.buildings)))
        surveys = []
        for b in surveyed:
            on = self.date_between(self.today - timedelta(days=4 * 365), self.today)
            surveys.append(ConditionSurvey(
                property=b, kind="full", surveyed_on=on, surveyor=f"{rng.choice(WORDS)} {rng.choice(PLACES)} MRICS",
                overall_grade=rng.choice("ABBCCD"), next_due=on + timedelta(days=5 * 365), status="finished",
                finished_on=on, report=self.file(f"maintenance/surveys/{b.pk}/{self.uid()}.pdf", PDF), notes=MARK))
        ConditionSurvey.objects.bulk_create(surveys, batch_size=2000)
        elements = ["structure", "roof", "external", "internal", "mechanical", "electrical", "fire", "ext_works"]
        SurveyItem.objects.bulk_create([SurveyItem(
            survey=s, element=rng.choice(elements), description=f"{MARK} finding {k + 1}", grade=rng.choice("ABBCCD"),
            priority=rng.choice([1, 2, 2, 3, 3, 4]), estimated_cost=Decimal(rng.randrange(2, 400) * 100),
            due_year=self.today.year + rng.randrange(0, 6)) for s in ConditionSurvey.objects.filter(
                property__in=self.buildings)
            for k in range(10)], batch_size=5000)
        self.out(f"Jobs: {len(jobs):,}; surveys: {len(surveys):,}; contractors: {len(contractors)}")

    def compliance(self):
        from apps.compliance.models import Certificate, ComplianceType, Requirement

        kinds = {k.code: k for k in ComplianceType.objects.all()}
        chosen = [kinds[c] for c in ("fra", "gas", "eicr") if c in kinds]
        Requirement.objects.bulk_create([Requirement(property=b, kind=k) for b in self.buildings for k in chosen],
                                        batch_size=5000)
        certs = []
        for r in Requirement.objects.filter(property__in=self.buildings).select_related("kind"):
            months = r.kind.valid_months or 12
            issued = self.today - timedelta(days=self.rng.randrange(0, months * 30))
            for back in range(3):
                on = issued - timedelta(days=back * months * 30)
                certs.append(Certificate(
                    requirement=r, issued_on=on, expires_on=on + timedelta(days=months * 30), result="ok",
                    reference=f"{self.p}-CERT-{r.pk}-{back}", notes=MARK,
                    file=self.file(f"compliance/{r.property_id}/{self.uid()}.pdf", PDF)))
        Certificate.objects.bulk_create(certs, batch_size=5000)
        self.out(f"Certificates: {len(certs):,}")

    def documents(self):
        from apps.leases.models import LeaseDocument
        from apps.properties.models import PropertyPhoto, PropertyPlan

        types = ["lease", "counterpart", "licence_alter"]
        LeaseDocument.objects.bulk_create([LeaseDocument(
            lease=lease, document_type=t, description=f"{MARK} {t}", original_filename=f"{lease.reference}-{t}.pdf",
            review_date=self.today + timedelta(days=self.rng.randrange(30, 900)) if t == "lease" else None,
            file=self.file(f"leases/{lease.pk}/{self.uid()}.pdf", PDF)) for lease in self.leases_ for t in types],
            batch_size=5000)
        photos = []
        for p in self.sites + self.buildings:
            for k in range(3):
                photos.append(PropertyPhoto(property=p, caption=f"{MARK} {k + 1}", is_main=k == 0, order=k,
                                            image=self.file(f"photos/{p.pk}/{self.uid()}.jpg", self.jpeg)))
        PropertyPhoto.objects.bulk_create(photos, batch_size=5000)
        PropertyPlan.objects.bulk_create([PropertyPlan(
            property=b, title="Ground floor plan", original_filename="plan.pdf", notes=MARK,
            file=self.file(f"plans/{b.pk}/{self.uid()}.pdf", PDF)) for b in self.buildings], batch_size=5000)
        self.out(f"Lease documents: {len(self.leases_) * len(types):,}; photos: {len(photos):,}; plans: "
                 f"{len(self.buildings):,}")
