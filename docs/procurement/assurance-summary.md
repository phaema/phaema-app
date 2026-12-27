# Technical assurance summary

One page for a council's IT, security or procurement lead deciding whether PHAEMA can be trialled or piloted. It
says what PHAEMA is, how it is meant to be run, what protects the data, and what has and has not been assured. Every
claim here is backed by the code, the tests or a document named in it; where evidence does not yet exist, it says so.
The [assurance-status register](assurance-register.md) has the detail behind the last two sections.

**Version:** 1.0.0-beta.6, released 27 December 2026. **Status:** suitable for evaluation and trials with test or
copied data. **Not yet suitable for live estate management**, until the independent tests in the register are done.

## What it is and how it is built

| | |
| --- | --- |
| Application | Python and Django 5.2 (long-term support), server-rendered pages on the GOV.UK Design System, which work without JavaScript for most tasks |
| Database | PostgreSQL with PostGIS (tested on PostgreSQL 17), holding all records and the change log |
| Files | Uploaded and generated documents on the server's disk, served only through PHAEMA's access checks |
| Background work | A scheduler container runs reminders, housekeeping, backups and the health check |
| Packaging | One Docker image (Debian 13), started with Docker Compose: web, scheduler, database and the Caddy web server |
| Code and licence | Open source, AGPL-3.0, at github.com/phaema/phaema-app, with a read-only mirror at gitlab.com/phaema1/phaema-app. No licence fee |

## Intended deployment

PHAEMA is software, not a hosted service. **One installation serves one council**: there is no shared, multi-council
service, so one council's data is never in another's database. A council runs it on its own server, in its own cloud
tenancy (UK or EU region), or through a hosting supplier it contracts. The installer (`deploy/install-server.sh`)
sets up a single Linux server with HTTPS, a firewall, automatic security updates and nightly backups. Availability,
recovery times and off-server backup copies are set by whoever hosts it (see the
[responsibility matrix](responsibility-matrix.md)).

## Data separation and flows

- Within the council, access is by **role** (administrator, surveyor, contributor, viewer) and **access area**
  (ledger, service charges, valuations, compliance, maintenance), checked on the server for every page, download,
  report and API call. Outside users have an access end date.
- The council also sets three **levels of surveyor**, which decide who can download reports and lists, change agreements,
  record outcomes, share with tenants, and order or approve works up to a set amount.
- Three groups outside the estates team sign in to separate areas: **tenants** (`/tenant/`, if switched on),
  **contractors** (`/contractor/`, if switched on) and **department property liaisons**. Each sees only its own
  agreements, orders or buildings, and none can reach staff pages, the admin or the API.
- **Nothing is sent to the PHAEMA project.** Data leaves the installation only where the council switches it on:
  emails through its own mail server or Microsoft 365 mailbox, emails to tenants and contractors through GOV.UK
  Notify, map tiles loaded by the user's browser (no personal data), and exports people choose to download.

## Core security controls

| Control | What PHAEMA does |
| --- | --- |
| Sign-in | Passwords of 12+ characters, two-step sign-in (required for administrators by default), or single sign-on through OpenID Connect (Microsoft Entra ID and others) |
| Repeated wrong passwords or two-step codes | Paused per account, and for passwords per connection too; each pause is recorded in a security log and raised by the health check |
| API | Scoped, expiring API tokens stored as hashes; password sign-in to the API off by default |
| Browser protection | Content-Security-Policy (only PHAEMA's own scripts), HSTS, secure cookies, no framing |
| Audit | A change log the database refuses to alter or delete through the application |
| Unsafe settings | A public site will not start with a weak database password, insecure cookies or portal codes shown on screen |
| Backups | Nightly database and files backup, 14 days kept; `./phaema.sh restore-test` restores into a separate database and records the result |
| Monitoring | `./phaema.sh health --alert` (hourly) checks the database, housekeeping, disk, backup age, restore tests, refused emails, whether the mail server can be used, and sign-in pauses, and emails administrators |
| Development | Every change runs the full test suite with a coverage minimum, CodeQL, Ruff security rules, a dependency vulnerability check, a restore test and an image build check |

## Assurance status

| Area | Status |
| --- | --- |
| Security controls above | Implemented and tested automatically on every change |
| Independent penetration test (CREST or CHECK) | **Not yet done.** Needed before live use |
| Independent accessibility audit (WCAG 2.2 AA) | **Not yet done.** Needed before the accessibility statement can be published as conformant |
| Single sign-on with a live council tenant | **Not yet done.** Tested against a stand-in sign-in service only |
| Restore from backup | Implemented and tested in CI; each council should record its own restore test |
| Large-estate performance | Trialled at county and unitary scale; report published |
| Welsh interface | Complete as a draft, awaiting review by a qualified translator |
| Certification (Cyber Essentials Plus, ISO 27001) | Belongs to whoever hosts PHAEMA, normally the council |

## Known limitations

- Beta software from a volunteer-run project. Help for early adopters comes from the maintainer; paid support and
  hosting partners are being arranged.
- The audit log is protected against change through the application, not against someone with administrator rights
  over the database server.
- Backups stay on the server unless the host copies them off it.
- The AI assistant is experimental, switched off by default and for demonstration data only.
- Documents are stored in PHAEMA, not in SharePoint or another file store.

The full list, with owner, mitigation and milestone for each, is the [assurance-status register](assurance-register.md).
Questions, or to arrange a security review or pilot: stuart@phaema.co.uk.
