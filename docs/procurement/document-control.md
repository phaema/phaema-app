# Document control

Which version of each PHAEMA document a council is reading, which release of PHAEMA it describes, who owns it, when
it was last reviewed and when it is next due. The full change history of every document is its history on GitHub
(the "History" button on each file), which records every change, who made it and why.

**Owner of all documents:** the PHAEMA maintainer (stuart@phaema.co.uk). **Describes:** PHAEMA
[1.0.0-beta.5](https://github.com/phaema/phaema-app/releases/tag/V1.0.0-beta.5) (tag `V1.0.0-beta.5`). **Reviewed:**
all documents below on 25 December 2026, except the accessibility statement (27 November 2026), which a council completes
after its own check, and the API change policy, written on 27 December 2026. **Next review:** at each release, and whenever a change to PHAEMA makes a document wrong.

A document taken from a release (the files at the tag, or the release's source zip) describes exactly that release.
A document read on `main` describes the latest development work, which may include changes not yet released.

## Procurement and information governance pack

| Document | First published | Last changed | Audience |
| --- | --- | --- | --- |
| [Pack index](README.md) | 26 November 2026 | 27 December 2026 | Everyone |
| [Technical assurance summary](assurance-summary.md) | 3 December 2026 | 25 December 2026 | IT security, procurement |
| [Responsibility matrix](responsibility-matrix.md) | 3 December 2026 | 22 December 2026 | IT, procurement, hosting supplier |
| [Assurance-status register](assurance-register.md) | 3 December 2026 | 27 December 2026 | IT security, risk owners |
| [Hosting schedule](hosting-schedule.md) | 3 December 2026 | 22 December 2026 | Procurement, legal, hosting supplier |
| [Data lifecycle](data-lifecycle.md) | 3 December 2026 | 4 December 2026 | Data protection officer, records manager |
| [Service definition](service-definition.md) | 26 November 2026 | 25 December 2026 | Procurement, IT |
| [Security answers](security-answers.md) | 26 November 2026 | 24 December 2026 | IT security |
| [Data protection impact assessment](dpia-template.md) | 26 November 2026 | 24 December 2026 | Data protection officer |
| [Record of processing](record-of-processing.md) | 26 November 2026 | 23 December 2026 | Data protection officer |
| [Retention schedule](retention-schedule.md) | 26 November 2026 | 17 December 2026 | Records manager |
| [Accessibility statement](accessibility-statement.md) | 26 November 2026 | 27 November 2026 | Digital or web team |
| [PHAEMA and local government reorganisation](local-government-reorganisation.md) | 16 December 2026 | 25 December 2026 | LGR digital and estates leads, procurement, IT security |
| [PHAEMA and the corporate landlord model](corporate-landlord-model.md) | 20 December 2026 | 25 December 2026 | Heads of estates or property, service and finance leads |
| This page | 3 December 2026 | 27 December 2026 | Everyone |

## Technical guides

| Document | First published | Last changed | Audience |
| --- | --- | --- | --- |
| [How PHAEMA is run (GOVERNANCE.md)](../../GOVERNANCE.md) | 8 December 2026 | 9 December 2026 | Procurement, IT, anyone assessing the project |
| [Security policy (SECURITY.md)](../../SECURITY.md) | 10 November 2026 | 25 December 2026 | Security researchers, IT security |
| [Backup and recovery](../backups.md) | 3 December 2026 | 22 December 2026 | Whoever runs the server |
| [Integration catalogue](../integrations.md) | 3 December 2026 | 27 December 2026 | IT, security, information governance |
| [API change policy](../api-changes.md) | 27 December 2026 | 27 December 2026 | IT, suppliers connecting other systems |
| [Moving to PHAEMA from another system](../migration.md) | 3 December 2026 | 3 December 2026 | Whoever leads a migration |
| [Making a release, and updating](../releasing.md) | 26 November 2026 | 27 December 2026 | Maintainers, whoever runs the server |

## Manuals

The user manual, technical manual and test programme are published on [phaema.co.uk](https://phaema.co.uk/docs/)
as web pages and A4 PDFs. Each is issued for one release: it says at the top which release it describes, and is reissued
when the next release comes out. What changed between releases is in [CHANGELOG.md](../../CHANGELOG.md), not in the
manuals. Changes made on `main` after a release are normally written into the manuals when they are reissued for the
next one; where one is added sooner, the manual says so at the top.

## Keeping this page right

When a document changes, update its "Last changed" date here in the same pull request. At each release, check every
document against the release, update "Describes" and "Reviewed" at the top, and add any new document to the tables.
