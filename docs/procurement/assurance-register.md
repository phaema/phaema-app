# Assurance-status register

Every limitation and assurance gap in PHAEMA that a council should know about before it relies on it, with how far
each control has been assured, who owns the next step, what reduces the risk meanwhile, and when it is planned. It
replaces the "known issues" table that used to be in the technical manual. Items stay on this page when they are
closed, so councils can see what changed.

**Updated:** 27 December 2026, for release 1.0.0-beta.5. **Owner:** the PHAEMA maintainer (stuart@phaema.co.uk). Reviewed at
each release.

## How far each item is assured

| Status | Meaning |
| --- | --- |
| **Not yet available** | PHAEMA does not do this yet |
| **Implemented** | Built, but not checked by an automated test, or only partly |
| **Tested** | Built and checked by the automated tests that run on every change |
| **Independently assessed** | Checked by someone outside the project, such as a penetration tester or an accessibility auditor |

Nothing in PHAEMA is yet **independently assessed**. Owners are the **Developer** (the PHAEMA project), the
**Council**, the **Host** and **Council IT**, as in the [responsibility matrix](responsibility-matrix.md).

## Open items

| ID | Item | Status | Owner | Mitigation meanwhile | Milestone |
| --- | --- | --- | --- | --- | --- |
| R01 | Independent penetration test (CREST or CHECK), covering staff pages, API, tenant and contractor portals | Not yet available | Developer, with funding from a pilot council or partner | Secure design, automated security testing on every change (CodeQL, Ruff security rules, dependency check) and a weekly OWASP ZAP scan of the running application as each role, open code. The developer's own reviews of the whole application on 21 and 22 December 2026 found access and approval faults, all fixed in 1.0.0-beta.3; they do not replace an independent test. Use test or copied data only | Before 1.0; before any live use |
| R02 | Independent accessibility audit against WCAG 2.2 AA | Not yet available | Developer, with funding | Built on the GOV.UK Design System; template statement in this pack, which cannot yet be published as conformant | Before 1.0 |
| R03 | Single sign-on with a live council's Microsoft Entra ID, including conditional access | Tested (against a stand-in sign-in service) | Developer and a pilot council's IT | PHAEMA accounts with two-step sign-in work without it | Beta pilot |
| R04 | Microsoft 365 email and shared calendar with a live council tenant | Tested (against a stand-in service) | Developer and a pilot council's IT | Ordinary SMTP email and the private calendar feed | Beta pilot |
| R05 | Off-server encrypted backup copies | Not yet available in PHAEMA (host's task) | Host | Nightly backups on the server, 14 days kept; `restore-test` gives evidence a backup restores; [backup and recovery](../backups.md) says what the host must add; the [hosting schedule](hosting-schedule.md) sets the host's duties | Each installation, before live use |
| R06 | Recovery point and time objectives | Not yet available (set by the hosting) | Council and Host | The health check raises a backup older than a day and a restore test older than its limit | Each installation, in the hosting contract |
| R07 | Audit log protected against database administrators | Implemented (protected against change through the application; tested) | Host and Council IT | Restrict and log access to the database server; keep backups and the server's own logs | Not planned: a limit of any application log |
| R08 | Test matrix of which changes are audited | Implemented (change log across all main records; not every record type has its own audit test) | Developer | Change log covers bulk changes and the database refuses edits to it | Before 1.0 |
| R10 | API governance: versioning, deprecation and change notice | Implemented (OpenAPI description, scoped expiring tokens, tested); [API change policy](../api-changes.md) written; every change is tested against the [agreed description](../api-contract.json) of what other systems rely on, so a removed, renamed or tightened part cannot be merged unnoticed (a change of meaning still needs a person to spot it); version in the address (`/api/v1/`) not built | Developer | Release notes say when the API changes | Before 1.0 |
| R11 | File store, chat and GIS connectors (SharePoint, Teams, ArcGIS) | Not yet available | Developer, led by pilot councils | Documents are stored in PHAEMA; open data and Government Property Data Standard exports | Roadmap |
| R13 | Welsh interface reviewed by a qualified translator | Implemented (complete draft) | Developer, with a translator | English is always available; the draft is marked as such | Before 1.0 |
| R14 | Support: a second maintainer or a support partner | Not yet available | Developer | Open code under AGPL; a council keeps its code, database and files and can hand them to any supplier | Before 1.0 |
| R15 | Release support periods after 1.0 | Implemented for alpha and beta (SECURITY.md); 12 months from 1.0 intended, not yet confirmed | Developer | Previous minor version gets critical and high fixes for three months | Before 1.0 |
| R18 | AI assistant (experimental): tests against prompt injection and of how accurate its answers are, and templates for a council's DPIA and transparency record | Not yet available (sign-in, permissions and limits are built and tested) | Developer, with a pilot council | Switched off unless both the installer and an administrator turn it on; read only; individuals' names and free text withheld by default; every request logged. Use demonstration data only | Before any council uses it with real records |
| R19 | Pillow 13.0.0, the library that handles photos, has a published vulnerability (CVE-2026-137940, in its ImageMath part) and the fixed version is not yet out | Not yet available (waiting for Pillow 13.1.0) | Developer | PHAEMA does not use ImageMath, and accepts only JPEG and PNG photos | The next release after 13.1.0 is published; `./phaema.sh refresh` also fetches it |

## Closed items

| ID | Item | Status | Closed by |
| --- | --- | --- | --- |
| C01 | Sign-in throttling, security log and alerts | Tested | #148 (1 December 2026) |
| C02 | Refusing to start a public site with unsafe settings (weak database password, insecure cookies, portal codes on screen) | Tested | #148 |
| C03 | Backup restore test command and a restore job in CI | Tested | #148 |
| C04 | Health checks and hourly alert emails | Tested | #148 |
| C05 | CI on PostgreSQL 17 | Tested | #148 |
| C06 | `.env` settings not reaching Docker installations | Tested | #148 |
| C07 | Releases since 0.9.0 not tagged; no support periods published | Implemented | Release 0.10.0 and SECURITY.md (2 December 2026) |
| C08 | Image built on an old GDAL, giving a warning at start | Tested (CI image job) | #153, Debian 13 (3 December 2026) |
| C09 | No way to tell which version is running | Tested | #154: footer and Help, "About this installation" |
| C10 | Performance at county and unitary scale not known | Tested (large-estate trial, report published) | #139 (1 December 2026) |
| C11 | Sign-in and forms failing behind an HTTPS proxy | Tested | November 2026 |
| C12 | Written method for moving from another system (was R09) | Implemented: the toolkit (preview, column matching, trial run, control totals, exception report, sign-off) is tested; the method, with a migration log, is in [docs/migration.md](../migration.md) | December 2026 |
| C13 | Hosting schedule for a supplier contract (was R12) | Implemented: [hosting schedule](hosting-schedule.md) template; standard questionnaire answers are the [security answers](security-answers.md) | December 2026 |
| C14 | Files left on disk when a record with documents was deleted (was R16) | Tested: a stored file is removed when the last record using it is deleted or given another file; `./phaema.sh orphan-files` lists, and with `--delete` removes, files left from before | December 2026 |
| C15 | `./phaema.sh update` followed a branch, not the latest release (was R17) | Tested by hand: live sites go to the newest release tag and never back to an older one; test sites follow `main` | December 2026 |

To report a security problem, see [SECURITY.md](../../SECURITY.md).
