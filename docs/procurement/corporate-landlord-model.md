# PHAEMA and the corporate landlord model

For councils that run, or are moving to, a corporate landlord model, and for the estates, finance and service leads
planning it. It sets out what the model needs from a property system, where each part is in PHAEMA, how to set it up
and what stays in other systems.

PHAEMA is in beta (1.0.0-beta.4). It is not yet for live use: an independent penetration test and accessibility
audit come first (see the [assurance register](assurance-register.md)).

## Summary

PHAEMA gives a council the one estate record, the departmental occupation and cost figures, and the request and
review routes that a corporate landlord model depends on. Under the model, the council holds every building centrally
and services become occupiers that ask the landlord for what they need.

In PHAEMA each council department is an occupier of space in council buildings. Estates staff hold the property
record, the leases, the maintenance and compliance programme and the asset strategy. Each department has a named
liaison who sees only its own buildings, keeps headcount and use figures up to date, reports repairs and asks for
space through a request that opens a case.

PHAEMA works out each department's share of running costs, with or without notional rent, so the council can see what
its property costs each service. It does not charge departments or hold budgets: the finance system stays the ledger.
Because PHAEMA is in beta, a council would pilot the model on a copy of its records first.

## What the corporate landlord model means for a council

Under a corporate landlord model, the council moves the ownership, management, maintenance and funding of its
buildings from service departments to one central property function. Services stop acting as owners and become
occupiers, who say what they need and receive it under an agreed level of service.

What usually moves to the corporate landlord:

- **The estate record and strategy:** one property register, the asset management plan, acquisitions and disposals.
- **Property budgets:** repairs and maintenance, rent and rates, utilities and similar running costs.
- **Building responsibilities:** planned and reactive maintenance, statutory compliance and fire safety, capital works
  and decarbonisation.
- **Decisions about space:** who occupies what, when space is shared, remodelled or released.

What stays with services: running the service, telling the landlord what space it needs, keeping it informed about how
the space is used, and reporting problems.

The Vale of Glamorgan is a current example. Its cabinet considered the proposals on 4 September 2025, with all
property budgets for repairs and maintenance, rent and rates and utilities moving to the new service, and the model
meant to be running from the 2026/27 financial year
([Vale of Glamorgan cabinet report](https://www.valeofglamorgan.gov.uk/Documents/_Committee%20Reports/Cabinet/2025/25-09-04/15-Corporate-Landlord-Report.pdf);
[staff page](https://www.valeofglamorgan.gov.uk/StaffnetPlus/en/Corporate-Landlord/Corporate-Landlord-Service.aspx)).
It describes its previous approach as highly devolved, and the new service as giving a better strategic overview of
the estate.

## How PHAEMA supports each part of the model

Every part of the model maps to something PHAEMA already does; the space and costing module is the part built for
departments as occupiers.

| Part of the model | What the corporate landlord needs | Where it is in PHAEMA |
| --- | --- | --- |
| One estate record | Every site, building, floor and unit in one place, with titles, areas and maps | Property register, with HM Land Registry titles, RICS and IPMS floor areas and maps |
| Services as occupiers | The council's structure, and who occupies which building, floor and room, from when | Space and costing: directorates, departments and teams as occupiers, occupations with dates and shares, and a stacking plan for each building |
| Outside partners | Shared buildings with the NHS, police or charities | Outside organisations as occupiers (the One Public Estate picture) |
| Use of space | Headcount, capacity and how full the space really is | Headcount, occupancy counts with 28-day average and peak, public use figures |
| Cost of property to each service | Running costs shared between occupiers, with notional rent shown separately | Building costs by cost line, shared by area, headcount or fixed percentages, with notional rent as its own line |
| Maintenance held centrally | Planned and reactive work, condition and backlog | Maintenance: planned programme, repair reports in one triage queue, jobs, condition surveys and backlog, contractor portal |
| Compliance held centrally | Certificates, remedial actions, fire safety and higher-risk buildings | Compliance: certificates and renewals, remedial actions, site hazards, Golden Thread tiers |
| Requests from services | A single way for services to ask for space or report problems | Space request and repair forms for each department's liaison, opening a case or a repair report |
| Strategy and challenge | Why each property is held, and whether to keep, invest in or release it | Estate strategy: holding purposes, asset strategy, the Asset Challenge, suitability, five-year pipeline, annual health check |
| Leases in and out | Space the council rents, and space it lets | Leases: council as tenant and as landlord, key dates, rent reviews and breaks |
| Valuations and insurance | Asset values for the accounts, and sums insured for the buildings it now holds | Valuation programme with Red Book records; reinstatement costs for buildings insurance (on `main`, in the next release) |

Modules marked optional in PHAEMA (space and costing, maintenance, compliance, valuation) are switched on in Module
settings, so a council can start with the register and occupations and add the rest.

## Setting up the model in PHAEMA

A council can set up the model in nine steps, starting with the estate record and ending with the yearly review.
Steps 1 to 4 build the picture of who occupies what; steps 5 to 8 move responsibilities to the corporate landlord;
step 9 keeps it under review.

1. **Bring the estate record across.** Import properties, leases and titles with the migration toolkit, running trial
   imports and checking control totals against the old system before an administrator signs off.
2. **Record why each property is held.** Give every property a holding purpose (operational, investment, community
   and so on) and an asset strategy, so the starting position is on record.
3. **Set up the council's structure as occupiers.** In Edit records, add directorates, departments and teams, each
   "part of" the level above, with its cost centre, head of service and property liaison. Add outside partners that
   share buildings.
4. **Record who occupies what.** For each operational building, add floors, rooms and shared space, then each
   occupier's share by percentage or area, from a date. The stacking plan and vacant space follow.
5. **Name a managing surveyor for each building.** That person receives the department's figures, repair reports and
   requests for the building, and answers them.
6. **Bring maintenance and compliance to the centre.** Set up each building's compliance requirements and the planned
   maintenance programme, and record condition surveys so the backlog is known.
7. **Enter building costs and choose how they are shared.** For each building and year, enter costs by cost line
   (rates, energy, cleaning, repairs, insurance) and notional rent from the valuer. Choose sharing by area, by
   headcount or by fixed percentages agreed with finance.
8. **Give departments their view.** Create accounts for the liaisons and read-only heads of service (single sign-on
   where the council uses it). Decide whether to switch on "Show departments their costs".
9. **Set up the review cycle.** Record the adopted estate strategy and action plan, plan the Asset Challenge for each
   property, and run the annual health check.

A council would normally do this first in a pilot, on a copy of its records for a few buildings, before moving the
whole estate.

## Running the model day to day

Once set up, the corporate landlord runs the estate from PHAEMA and departments deal with it through their liaison,
not by owning buildings. Everything a department sends reaches the building's managing surveyor, and the answer comes
back to the department's own page.

```mermaid
flowchart LR
    L["Department liaison<br/>headcount and occupancy counts<br/>repair reports<br/>space requests<br/>April confirmation"]
    S["Managing surveyor<br/>(corporate landlord team)<br/>each item arrives on their<br/>dashboard to check, answer<br/>or deal with"]
    F["Figures checked"]
    C["Space request case"]
    J["Repair job raised"]
    L -- sends --> S
    S --> F
    S --> C
    S --> J
    S -. "reply, progress and target shown on the department's own page" .-> L
```

The department sees its request on its own page from start to finish; it never changes the property record itself.

**What departments do through their liaison:**

- **Keep figures up to date:** headcount, occupancy counts taken on a phone, and public use figures. They count at
  once and the managing surveyor checks them.
- **Report a repair:** into the same triage queue as tenants' reports, with progress, target and reply shown back.
- **Ask for space:** a space request opens a case owned by the managing surveyor, with its stages and target.
- **See building safety:** each compliance requirement for their buildings and any open remedial actions, read only.
- **Confirm each April:** a yearly confirmation that their occupation and figures are right, or a note of what has
  changed.

**What the corporate landlord does:**

- Works through the dashboard: figures to check, repair reports, requests and changes reported by departments.
- Runs planned maintenance, repairs and compliance centrally, with contractors using the contractor portal.
- Updates building costs each year and shares them between occupiers.
- Reviews the estate: utilisation against capacity, the Asset Challenge, the five-year pipeline, and the annual health
  check with its board report.

**Costs to departments.** With costs on, the landlord sees each occupier's share of running costs, per square metre
and per person, with and without notional rent. If the council switches on "Show departments their costs", each
liaison sees their own department's share and the method used. PHAEMA shows these figures but does not charge
departments: any recharge or budget transfer is made in the finance system.

## Who does what

The corporate landlord team holds the PHAEMA roles that change records; departments are named on their occupier record
instead, which lets them see only their own buildings.

| Who | How they use PHAEMA | What they can do |
| --- | --- | --- |
| Head of the corporate landlord | Administrator | Sets up occupiers, modules and access; signs off imports; owns the estate strategy |
| Estates surveyors | Surveyor, managing surveyor for their buildings | Keep the record, leases and occupations; check departments' figures; answer requests and repair reports |
| Portfolio manager | Surveyor, named on the portfolio with the departments it serves | The departments' main contact in the estates team; sees and reports on the portfolio, while other surveyors manage the properties |
| Facilities and maintenance staff | Surveyor, with the Maintenance and compliance access area | Triage repairs, raise jobs, run planned maintenance and compliance |
| Finance | Viewer or surveyor, with the Finance access area | See building costs and each occupier's share; take figures into the finance system |
| Department property liaison | Named on the occupier (no PHAEMA role) | See their buildings; record headcount, counts and use; report repairs; ask for space; confirm each April |
| Head of service | Named as read only on the occupier | See their department's buildings, figures and, if switched on, costs |
| Contractors | Contractor portal | Accept jobs, add progress and photos, complete with cost and certificates |
| Outside partners in shared buildings | Outside users named on the occupier | The same view as a department liaison, until their access end date |

Every change is recorded in the change log under the person who made it, including figures entered by department
liaisons.

## What PHAEMA does not do

PHAEMA holds the estate, the occupations and the property work; money, staff and some building services stay in other
systems.

- **Budgets and recharges:** PHAEMA works out each department's share of costs but does not hold budgets, charge
  departments or post to the ledger. The finance system does that.
- **Service levels to departments:** cases and repair jobs carry targets, but there is no report of performance
  against an agreed level of service for each department yet. Service level agreements with departments are on the
  [roadmap](../roadmap.md), to be designed with a pilot council: an agreement for each department, standards measured
  from repairs, space requests, compliance and planned maintenance, and a quarterly report for each department.
- **Energy and carbon:** the optional module records each building's meters, energy use, emissions and energy-saving
  works, and departments can see their buildings' energy and send readings. Automatic half-hourly and smart meter data,
  and sharing energy costs by use, are not built (see the [roadmap](../roadmap.md)).
- **Capital accounting:** asset values come from the valuation programme; fixed asset accounting stays in the finance
  system.
- **Staff and structures:** moving posts into the corporate landlord is an HR matter; PHAEMA records only who uses it
  and their access.

## Next steps

PHAEMA has not yet had an independent security test, so a council's current systems stay live during a pilot. A
council thinking about a corporate landlord model could:

1. Try the space and occupiers pages on the test site at [demo.phaema.co.uk](https://demo.phaema.co.uk), where the
   demonstration shows departments sharing a civic centre, with costs to departments switched on.
2. Pick a few operational buildings with several occupying services for a pilot.
3. Talk through a pilot by emailing stuart@phaema.co.uk;
   [what a pilot involves](https://phaema.co.uk/#councils-pilot) is on the website.

## Sources

- Vale of Glamorgan Council,
  [Corporate Landlord cabinet report, 4 September 2025](https://www.valeofglamorgan.gov.uk/Documents/_Committee%20Reports/Cabinet/2025/25-09-04/15-Corporate-Landlord-Report.pdf)
- Vale of Glamorgan Council,
  [Corporate Landlord Service staff page](https://www.valeofglamorgan.gov.uk/StaffnetPlus/en/Corporate-Landlord/Corporate-Landlord-Service.aspx)
- PHAEMA help pages: [Space and occupiers](../../apps/help/pages/space.md),
  [Your buildings (for departments)](../../apps/help/pages/occupier-contacts.md),
  [Estate strategy](../../apps/help/pages/estate-strategy.md),
  [Asset valuation](../../apps/help/pages/valuations.md)
