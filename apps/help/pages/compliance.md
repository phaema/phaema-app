title: Compliance and building information
section: Key dates
order: 7
summary: Statutory certificates and their expiry, remedial actions, Golden Thread screening, building documents and open data.
---
# Compliance and building information

The compliance module keeps the certificates each building needs, warns before they expire, tracks the actions
they call for, and holds the building's information (the "Golden Thread") for the life of the building. It is on
unless an administrator switches it off in **Module settings**. Find it under **Buildings**, **Compliance** in the
menu, and on each property page.

## Setting up a property

On a property's compliance page, select **Choose the certificates this property needs** and tick those that
apply, for example:

| Certificate | Usually valid for |
|---|---|
| Fire risk assessment | 12 months (review) |
| Fire alarm inspection and service | 6 months |
| Emergency lighting test | 12 months |
| Gas safety record | 12 months |
| Electrical installation condition report (EICR) | 5 years |
| Legionella risk assessment | 2 years |
| Asbestos register and management plan review | 12 months |
| Lift thorough examination | 6 months |
| Energy Performance Certificate (EPC) | 10 years |
| Display Energy Certificate (DEC) | 12 months (10 years for buildings of 1,000 m² or less) |
| Minimum energy efficiency exemption | 5 years |

Administrators can change the periods, or add their own certificate types, under **Administration**, **Compliance
types**. Check them against the council's own policies and risk assessments.

PHAEMA suggests who holds each certificate. A tenant on full repairing terms of the whole property holds its own
certificates and the council keeps a copy; otherwise the council holds them. Change it for any certificate.

The register can be filtered by certificate, who holds it, **building or estate** (including its units and parts)
and **managing surveyor**; the figures at the top follow the filters.

## Recording a certificate

Select **Record a certificate**, choose which, and enter the date, the result and the PDF. PHAEMA works out the
expiry from the usual period, or enter the date on the certificate. For an EPC or DEC, enter the rating.

![The compliance register](/static/help/compliance.jpg)
*The register, worst first.*


| Status | Means |
|---|---|
| Valid | In date, nothing outstanding |
| Actions open | In date, with remedial actions still to do |
| Expires soon | Expires within 60 days: book the next inspection |
| Expired, Missing or Unsatisfactory | Shown red on the dashboard and the compliance page |

### Certificates tenants provide

Where a certificate is the tenant's to arrange (**Tenant (council keeps a copy)**), tenants with a
[tenant portal](tenant-portal.md) account with facilities rights see it on their agreement page, with its status and
expiry, and can **send a new one**: the date, the result, who carried it out, the certificate number and the file.
It is recorded at once, marked **Sent in the tenant portal** and **Waiting to be checked**; the managing surveyor (or
an administrator) sees **Certificate from a tenant to check** on their dashboard and chooses **Mark as checked** on
this page once they have looked at it.

PHAEMA emails those tenants, through GOV.UK Notify, when such a certificate is missing, has run out or runs out in
the next 30 days, at most once every 30 days for each certificate, with a link to send the new one. The daily tasks
send these reminders.

### Remedial actions

Type any actions from the certificate or assessment, one per line, with a priority: high (7 days), medium (30
days) or low (90 days). Each is tracked until marked **Done**. With [maintenance](maintenance.md) switched on,
**Raise a repair job** turns an action into a job for a contractor.

## Energy certificates

**Energy certificates**, linked from the top of the compliance page, brings together two checks. Both are for an
officer to confirm, not legal decisions.

**Lettings and the minimum energy efficiency standards.** Every current lease or tenancy at will the council grants
of a building or unit is checked against its EPC: the unit's own, or else its building's. Leases of 99 years or
more, and of six months or less, are left out, as the regulations exclude them.

| Standing | Means |
|---|---|
| Below E | Rated F or G with no exemption in date: the letting breaks the standard. Shown on the dashboard |
| No EPC recorded | Check whether one is needed, and record it |
| EPC expired | A new EPC is needed before the next letting or marketing |
| Below B, over 1,000 m² | Meets E now, but the government plans a minimum of B from 2031 for let buildings over 1,000 m² (an interim response, not yet law). The floor area is that of the property the EPC is for |
| Exemption registered | Rated F or G, with an exemption in date |
| Meets the standard | Nothing to do |

To record an exemption registered on the PRS Exemptions Register, add **Minimum energy efficiency exemption** to the
property's certificates and record it with the date it was registered; it lasts five years. Record it on the unit,
or on the building if it covers the whole building.

**Display Energy Certificates.** Buildings over 250 m² that the council occupies wholly or partly are listed with
their DEC: missing, expired, expiring within 60 days or valid, with the rating. A DEC is needed where the building is
also frequently visited by the public, which PHAEMA cannot tell: buildings with no DEC set are listed for an officer
to check. A DEC lasts a year for buildings over 1,000 m², and ten years for smaller ones; set the expiry date from the
certificate.

Both lists follow the building and surveyor filters and download to Excel or CSV.

## Golden Thread tiers

PHAEMA keeps building information to three tiers:

![A building's compliance page](/static/help/compliance-property.jpg)
*A building's certificates, actions and Golden Thread information.*


| Tier | For |
|---|---|
| A, statutory | Higher-risk buildings in England (at least 18 metres or at least 7 storeys, with at least two residential units) and buildings in scope in Wales |
| B, best practice | Other buildings under the Fire Safety Order: kept to the same principles |
| C, minimal | Land and simple assets: title, plans and inspection history |

Use **Screen this building** to record the country, height, storeys and number of homes, and the responsible
person under the Fire Safety Order. PHAEMA suggests the tier; an officer confirms it, and PHAEMA records who and
when. For tier A buildings, record the accountable person. The Welsh regime is still being brought in, so PHAEMA
flags Welsh buildings with homes for an officer to check rather than deciding.

## Building information

**Add a document or a new version** keeps plans, fire safety information, health and safety files, operation
and maintenance manuals, surveys and other documents by category. A new version supersedes the old one, which
is kept in the history: building information is never deleted.

## Open data

When an administrator ticks **Publish open data** in **Module settings**, PHAEMA publishes, without signing in, at
`/open-data/`:

- **Land and assets**: every property, as the Local Government Transparency Code requires;
- **Property available**: vacant lettable property.

Each is available as CSV, JSON and GeoJSON (for maps), under the Open Government Licence. Properties marked
**Exclude from open data**, and anything that is part of them, never appear. Link to the page from the council's
website.

## Reports

The **Compliance** ready-made reports cover certificates expired, certificates expiring in 60 days, remedial
actions overdue, and EPCs rated F or G, which are below the minimum standard for letting.

## Worked example

**DM-N04 Northfield Leisure Centre** needs ten certificates. The register shows its air conditioning inspection
(TM44) as **missing** and its emergency lighting test as **expired**. The fire risk assessment is in date but has
an action open (clear the escape route behind the sports hall), and one done (the plant room door closer). Its
Golden Thread screening is tier B, with the leisure trust as responsible person day to day. **DM-N01-U04**, a vacant
unit, has an EPC rated G, so a new letting case for it shows a minimum energy efficiency warning.
