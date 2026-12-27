# Procurement and information governance pack

Documents a council needs when it assesses, buys support for, or goes live with PHAEMA. Each is written for a council
hosting PHAEMA itself or through a supplier; the parts in **[square brackets]** are for the council to complete.

| Document | Who uses it | What it is |
| --- | --- | --- |
| [Technical assurance summary](assurance-summary.md) | IT security, procurement | One page: architecture, intended deployment, data separation, core security controls, what has and has not been assured |
| [Responsibility matrix](responsibility-matrix.md) | IT, procurement, hosting supplier | Who does what between the PHAEMA project, the council, the host and council IT, for identity, network, patching, backups, monitoring, incidents and retention, with points for a hosting contract |
| [Assurance-status register](assurance-register.md) | IT security, risk owners | Every known limitation and assurance gap, with status, owner, mitigation and milestone; closed items stay listed |
| [Hosting schedule](hosting-schedule.md) | Procurement, legal, hosting supplier | A template schedule for a hosting contract: location, security, updates, backups and recovery, availability, support, incidents and exit, with suggested values |
| [Data lifecycle](data-lifecycle.md) | Data protection officer, records manager, IT | Who owns the data, where it is held, getting it out, what is deleted automatically and what by people, backups and copies, individuals' requests, and leaving PHAEMA |
| [How PHAEMA is run](../../GOVERNANCE.md) | Procurement, IT, risk owners | Who maintains PHAEMA, how decisions are made, and what a council keeps if the maintainer stops |
| [Service definition](service-definition.md) | Procurement, IT | One page of facts in the order G-Cloud listings use: what PHAEMA does, hosting, security, accessibility, data export and exit, licence and support |
| [Accessibility statement](accessibility-statement.md) | Digital or web team | A statement in the GOV.UK model format, to publish once the council has checked PHAEMA on its own installation, and a second one for the tenant portal, which the public use |
| [Data protection impact assessment](dpia-template.md) | Data protection officer | A DPIA with the processing PHAEMA does already described, for the council to complete and sign, with an annex for the tenant portal and emails to tenants |
| [Record of processing](record-of-processing.md) | Data protection officer | Article 30 entries for the processing PHAEMA supports |
| [Retention schedule](retention-schedule.md) | Records manager | Suggested retention periods for PHAEMA's records, to align with the council's own schedule |
| [Security answers](security-answers.md) | IT security | Short answers to the questions council security questionnaires usually ask |
| [PHAEMA and local government reorganisation](local-government-reorganisation.md) | LGR digital and estates leads, procurement, IT security | When PHAEMA fits in a reorganisation, its answers to the contract baseline in MHCLG's LGR Digital and Cyber Playbook, how it maps to the Cyber Assessment Framework, and merging or splitting estates |
| [PHAEMA and the corporate landlord model](corporate-landlord-model.md) | Heads of estates or property, service and finance leads | How PHAEMA supports a council that holds its buildings centrally with services as occupiers: each part of the model mapped to PHAEMA, nine set-up steps, day-to-day running, who does what, and what stays in other systems |

**If the council switches on the tenant portal or emailing demands**, complete Annex A of the DPIA, the tenant portal
rows of the record of processing and retention schedule, and the second accessibility statement. Emails to tenants
then go through GOV.UK Notify as a processor, under the agreement the council accepts with Notify. Before opening the
portal to all tenants, the council should run a pilot with a few tenants and commission a penetration test of
`/tenant/` and an independent accessibility audit.

These are templates, not legal advice. Each council's data protection officer decides the lawful bases, retention
periods and risks for its own use. The [SECURITY.md](../../SECURITY.md) policy and the
[technical manual](https://phaema.co.uk/docs/technical-manual.html) hold the technical detail behind the answers.

Three technical guides sit beside the pack: [backup and recovery](../backups.md), for whoever runs the server; the
[API change policy](../api-changes.md), for anyone connecting another system; and the
[integration catalogue](../integrations.md), listing every connection PHAEMA makes or offers, with its direction,
authentication, data and limits.

[Document control](document-control.md) lists every document with its dates, audience and the PHAEMA release it
describes.
