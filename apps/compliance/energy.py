# SPDX-License-Identifier: AGPL-3.0-or-later
"""Energy certificates across the estate: premises the council lets against the minimum energy efficiency standards
(Energy Efficiency (Private Rented Property) (England and Wales) Regulations 2015), and Display Energy Certificates
for the buildings the council occupies (Energy Performance of Buildings (England and Wales) Regulations 2012).

These are checks for an officer, not legal decisions: exemptions, the kind of tenancy and whether a building is
frequently visited by the public all need a person to confirm."""
from collections import namedtuple
from datetime import date
from decimal import Decimal

from django.db.models import Prefetch, Q

from apps.leases.models import Lease
from apps.properties.models import Property

from .models import Certificate, Requirement

BANDS = "ABCDEFG"
MINIMUM_NOW = "E"           # in force for every non-domestic letting since 1 April 2023
MINIMUM_PLANNED = "B"       # planned from 2031 for let buildings over 1,000 m² (interim government response, 2026)
PLANNED_FROM_YEAR = 2031
LARGE_SQM = Decimal("1000")
DEC_SQM = Decimal("250")
EXEMPTION_CODE = "mees_exemption"
BUILDINGS = (Property.PropertyType.BUILDING, Property.PropertyType.UNIT)

# status: (code, label, colour, order: worst first)
NO_EPC = ("no_epc", "No EPC recorded", "orange", 1)
BELOW_NOW = ("below_now", "Below E", "red", 0)
EXEMPT = ("exempt", "Exemption registered", "grey", 4)
EXPIRED = ("expired", "EPC expired", "orange", 2)
BELOW_PLANNED = ("below_planned", "Below B, over 1,000 m²", "orange", 3)
MEETS = ("meets", "Meets the standard", "green", 5)

Premises = namedtuple("Premises", "property epc_property certificate band area status exemption")
Letting = namedtuple("Letting", "lease premises status")
DecRow = namedtuple("DecRow", "building area requirement certificate band status")


def band(rating):
    """The EPC or DEC band from a rating as written on the certificate: "C", "c", "A+", "B (45)"."""
    letter = (rating or "").strip().upper()[:1]
    return letter if letter in BANDS else ""


def _area(prop):
    return prop.gia_sqm or prop.nia_sqm


def _latest(code):
    """The latest certificate of a kind for each property, from one query."""
    latest = {}
    for cert in (Certificate.objects.filter(requirement__kind__code=code, requirement__active=True)
                 .select_related("requirement__property").defer("requirement__property__boundary").order_by("requirement__property_id", "-issued_on", "-pk")):
        latest.setdefault(cert.requirement.property_id, cert)
    return latest


def _parents():
    """{property id: id of what it is part of}, from one query. Following each letting's parents one at a time took
    twenty seconds on a county's estate."""
    return dict(Property.objects.filter(parent__isnull=False).order_by().values_list("pk", "parent_id"))


def _nearest(prop, latest, parents):
    """The property's own certificate, or else the nearest one above it (a unit's building)."""
    pk, seen = prop.pk, set()
    while pk is not None and pk not in seen:  # stops even if bad data made a loop
        if pk in latest:
            return (prop if pk == prop.pk else latest[pk].requirement.property), latest[pk]
        seen.add(pk)
        pk = parents.get(pk)
    return None, None


def _in_scope(lease):
    """Leave out tenancies the regulations exclude: terms of 99 years or more, and of six months or less."""
    if lease.term_start and lease.term_end:
        days = (lease.term_end - lease.term_start).days
        if days >= 99 * 365 or days <= 183:
            return False
    return True


def premises_status(prop, epcs, exemptions, today, parents):
    epc_property, cert = _nearest(prop, epcs, parents)
    subject = epc_property or prop
    area = _area(subject)
    exemption = None
    _p, ex = _nearest(prop, exemptions, parents)
    if ex is not None and ex.expires_on and ex.expires_on >= today:
        exemption = ex
    if cert is None:
        return Premises(prop, None, None, "", area, NO_EPC, exemption)
    letter = band(cert.rating)
    if letter and letter > MINIMUM_NOW:
        return Premises(prop, epc_property, cert, letter, area, EXEMPT if exemption else BELOW_NOW, exemption)
    if cert.expires_on and cert.expires_on < today:
        return Premises(prop, epc_property, cert, letter, area, EXPIRED, exemption)
    if letter and letter > MINIMUM_PLANNED and area and area > LARGE_SQM:
        return Premises(prop, epc_property, cert, letter, area, BELOW_PLANNED, exemption)
    return Premises(prop, epc_property, cert, letter, area, MEETS, exemption)


def lettings(today=None):
    """Every current lease the council grants of a building or unit, with the EPC standing of each part of the
    premises, worst first."""
    today = today or date.today()
    epcs, exemptions, parents = _latest("epc"), _latest(EXEMPTION_CODE), _parents()
    rows = []
    leases = (Lease.objects.filter(direction=Lease.Direction.OUT, status__in=("current", "holding_over"),
                                   agreement_type__in=(Lease.AgreementType.LEASE, Lease.AgreementType.TENANCY_AT_WILL))
              .select_related("counterparty")
              .prefetch_related(Prefetch("properties", Property.objects.defer("boundary"))).order_by("reference"))
    for lease in leases:
        if not _in_scope(lease):
            continue
        parts = [premises_status(p, epcs, exemptions, today, parents) for p in lease.properties.all()
                 if p.property_type in BUILDINGS]
        if not parts:
            continue
        rows.append(Letting(lease, parts, min((p.status for p in parts), key=lambda s: s[3])))
    rows.sort(key=lambda r: (r.status[3], r.lease.reference))
    return rows


def below_minimum(today=None):
    """Lettings below E with no exemption in date: the dashboard figure."""
    return [r for r in lettings(today) if r.status == BELOW_NOW]


def dec_buildings(today=None):
    """Buildings over 250 m² the council occupies: wholly, or partly where the building is held for operational or
    community use. With their DEC, worst first. Whether each is frequently visited by the public, and so needs a
    DEC, is for an officer to confirm."""
    today = today or date.today()
    reqs = {r.property_id: r for r in Requirement.objects.filter(kind__code="dec", active=True)}
    decs = _latest("dec")
    rows = []
    occupied = Q(occupation=Property.Occupation.COUNCIL) | Q(
        occupation=Property.Occupation.PART_LET, holding_purpose__in=(Property.HoldingPurpose.OPERATIONAL,
                                                                     Property.HoldingPurpose.COMMUNITY))
    buildings = Property.objects.filter(occupied, property_type=Property.PropertyType.BUILDING,
                                        disposed_on__isnull=True).defer("boundary").order_by("reference")
    for b in buildings:
        area = _area(b)
        if not area or area <= DEC_SQM:
            continue
        req, cert = reqs.get(b.pk), decs.get(b.pk)
        if req is None:
            status = ("none", "No DEC requirement set", "grey", 3)
        elif cert is None:
            status = ("missing", "Missing", "red", 0)
        elif cert.expires_on < today:
            status = ("expired", "Expired", "red", 1)
        elif (cert.expires_on - today).days <= 60:
            status = ("soon", "Expires soon", "orange", 2)
        else:
            status = ("valid", "Valid", "green", 4)
        rows.append(DecRow(b, area, req, cert, band(cert.rating) if cert else "", status))
    rows.sort(key=lambda r: (r.status[3], r.building.reference))
    return rows
