# PHAEMA and local government reorganisation

For councils planning the digital, data and cyber side of local government reorganisation (LGR), and for the teams
that will run the new council's estate. It follows the questions in MHCLG's
[LGR Digital and Cyber Playbook](https://www.localdigital.gov.uk/playbook/): when to change systems, what to record
in the contract baseline, and how a system supports the Cyber Assessment Framework (CAF) for local government.

PHAEMA is in beta (1.0.0-beta.4). It is not yet for live use: an independent penetration test and accessibility
audit come first (see the [assurance register](assurance-register.md)).

## When PHAEMA fits in

The playbook treats vesting day as a "minimum viable council": safe, legal and operational, with line-of-business
systems left as they are at first, and the work of bringing systems together following in the months after. PHAEMA
fits that pattern: it can be piloted in the shadow year and adopted as existing contracts end, rather than
changed on vesting day. When and how a new council adopts it still depends on its own procurement, data governance and
readiness.

| Phase | What a council can do with PHAEMA |
| --- | --- |
| Before the decision, and in the shadow authority | Try PHAEMA as a pilot council on a copy of each predecessor council's records, using the migration toolkit's trial runs and control totals. Nothing changes in the systems the councils use day to day |
| Vesting day | Keep the existing estates systems running. PHAEMA does not need to be in place on day one |
| After vesting day | Bring the predecessor councils' estates records into one PHAEMA as their estates contracts come up for renewal, or sooner if the new council chooses. Each import is a trial run first, checked against the old system's totals and signed off by a second administrator |

Because PHAEMA has no licence, adopting it does not depend on a contract end date lining up, and the new council can
run it alongside the old systems for as long as it needs to.

## Bringing two estates together, or splitting one

- **Merging.** Plan the import with the migration toolkit, one predecessor council at a time, with a trial run and
  control totals for each. Give each council's property and lease references a prefix before importing (for example
  `NW-` and `SE-`) so that references from different councils cannot clash, and use UPRNs to spot the same property
  held by both. The toolkit warns when a new property has the same address as one already in PHAEMA.
- **Splitting.** Where a council's estate is divided between new authorities, record each property's successor
  council as its portfolio, then download that part from the property list filtered by portfolio (Excel or CSV),
  and use the report builder for the related records. Splitting has not yet been tried on a real estate. The Government Property Data Standard export covers the whole estate, and a full database copy can be
  given to each successor where the data sharing agreement allows. Check what each successor receives before
  vesting day.

## PHAEMA in the contract baseline

The playbook asks councils to baseline every system's contract. For PHAEMA the answers are:

| Baseline field | PHAEMA |
| --- | --- |
| Supplier | None for the software: PHAEMA is open source. If a hosting or support supplier is used, its contract is baselined in the usual way (the [hosting schedule](hosting-schedule.md) is a template) |
| Service or system | Estate management: property register, leases and key dates, cases, projects, and optional rents, service charges, maintenance, compliance, valuation and space modules |
| Contract start and end, notice periods, break clauses | None for the software. Any hosting or support contract sets its own |
| Contract value and licence commitments | No licence fee, now or later. Costs are hosting, setting up, bringing records across, training and any support bought ([what adoption costs](https://phaema.co.uk/#councils-costs)) |
| Procurement route | None needed for the software. Hosting or support is bought through the council's usual route |
| Hosting arrangements | On the council's own servers or with a UK or EU hosting supplier it chooses |
| Integration dependencies | Listed in the [integration catalogue](../integrations.md); all optional except email |
| Data ownership and export rights | The council owns all data. Every list exports to Excel and CSV, the whole estate to the Government Property Data Standard layout, and the database can be dumped in full ([data lifecycle](data-lifecycle.md)) |
| Data residency | Wherever the council installs PHAEMA; the project holds no council data |
| Assignment, novation and change of control | Nothing to novate for the software: the AGPL licence lets any council use PHAEMA without anyone's permission, so the new authority simply carries on using it. A hosting contract may need novating in the usual way |
| Owner and contract manager | The council's estates lead and IT lead; there is no software supplier to manage |
| Cyber assurance status | See [security answers](security-answers.md), the [assurance register](assurance-register.md) and the CAF table below. Independent penetration test planned before 1.0 |
| Incident notification | Vulnerabilities in the software are fixed and announced by the project (targets in [SECURITY.md](../../SECURITY.md)). Incidents on an installation are handled by the host and council IT ([responsibility matrix](responsibility-matrix.md)) |
| Software version | Numbered releases with notes; security fixes for the current release, and critical fixes for the previous one for three months ([SECURITY.md](../../SECURITY.md)) |
| Access method and network dependencies | A web browser over HTTPS; sign-in with PHAEMA accounts and two-step sign-in, or the council's single sign-on |

## The Cyber Assessment Framework

The CAF assesses an organisation, not a product, so most of it belongs to the council and its host. This table shows
what PHAEMA provides towards each CAF principle, what the council or host does, and what is not yet in place.

| CAF principle | What PHAEMA provides | Council or host | Not yet in place |
| --- | --- | --- | --- |
| A1 Governance | A [governance page](../../GOVERNANCE.md), security policy and published roadmap | Owns the risk and decides on live use | A second maintainer or support partner (R14) |
| A2 Risk management | An [assurance register](assurance-register.md) listing every known gap with its owner and milestone | Records its own risk decisions for vesting day and after | |
| A3 Asset management | A list of every connection PHAEMA makes ([integration catalogue](../integrations.md)) and numbered releases | Records PHAEMA and its server in the council's application register | |
| A4 Supply chain | Open code anyone can review; dependency and code scanning on every change | Assures any hosting or support supplier | Independent penetration test (before 1.0) |
| B1 Service protection policies | Documented controls in [SECURITY.md](../../SECURITY.md) and the technical manual | Applies its own policies | |
| B2 Identity and access control | Two-step sign-in (required for administrators by default), single sign-on, limits on password guessing, roles and access areas checked on the server, end dates for outside users, one-step hand-over for leavers, scoped API tokens | Runs the identity provider, conditional access and access reviews | Single sign-on proved on a live council tenant |
| B3 Data security | HTTPS only with HSTS; files served only to people who can open the record; a change log the application cannot alter; nightly backups | Encrypts disks and off-server backup copies; sets retention | |
| B4 System security | Content Security Policy and other browser protections; upload checks; template language that cannot run code; automatic operating system updates from the installer | Keeps the server, Docker and database up to date | |
| B5 Resilient networks and systems | One-command restore and a restore test; hourly health checks | Sets recovery objectives; keeps copies off the server | |
| B6 Staff awareness and training | E-learning and manuals for each kind of job | Trains staff | |
| C1 Security monitoring | A security log of sign-ins and pauses (kept a year); health-check alert emails | Watches alerts; forwards logs to its security monitoring if wanted | |
| C2 Proactive security event discovery | Weekly OWASP ZAP scan of the running application by the project | Commissions its own testing of its installation | |
| D1 Response and recovery planning | A [backup and recovery guide](../backups.md) and a responsibility matrix for incidents | Owns incident response and breach reporting | |
| D2 Lessons learned | Fixes and their notes in the changelog | Reviews incidents | |

Questions about using PHAEMA in a reorganisation: [stuart@phaema.co.uk](mailto:stuart@phaema.co.uk).
