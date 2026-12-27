# PHAEMA roadmap

PHAEMA is in beta (1.0.0-beta.6, released 27 December 2026). The first eight weeks built the core (below); the features agreed for the beta follow it, and all are built. The main aim of the beta is to find a pilot council. 1.0 is the first version a council runs live, after an independent security test.

## The first eight weeks

| Week | Deliverables | Status |
|---|---|---|
| 1 | Repository, licences, automated tests; Mac setup; data model; property register | Done |
| 2 | Map with HM Land Registry INSPIRE polygon import; spreadsheet import; leases and licences | Done |
| 3 | Lease event engine, reminders and dashboard; rent schedules | Done |
| 3½ | Usability release: user manual and in-app help; colour themes including dark and high contrast; Excel/CSV export of every list; report builder; import of parties, leases and breaks | Done |
| 4 | Rent ledger: demand runs, VAT, receipts and allocation, arrears, statements, finance export. Mid-point review | Done (review with Stuart) |
| 5 | Service charge ledger: budgets, apportionment, on-account demands, year-end reconciliation | Done |
| 6a | Case management engine (phase 1): case types, stages, tasks, targets, automatic lease event cases, emails, documents, fees, Contributor role | Done |
| 6 | Maintenance: components, planned schedules, reactive jobs and works orders, contractors, recharges from lease repairing terms | Done |
| 7 | Compliance certificates; documents; Transparency Code open data export; Golden Thread tiers; example records; import of contractors and components | Done |
| 8 | Testing, fixes, IONOS deployment scripts, installation guide, manual pages for the new modules, demo script | |
| 7a | Asset valuation: CIPFA classes and bases set by finance, valuation records with Red Book fields, the rolling programme run as cases, impairment prompts, year-end schedule for finance | Done |
| 7b | Document template library: letters and notices pre-filled from cases, exported to Word | Done |

## Since the first eight weeks

| Release | Deliverables | Status |
|---|---|---|
| November 2026 | Projects; estates strategy (Asset Challenge, suitability, objectives and action plans, board report); space and costing; site visit sheets; IPMS floor areas; outside users and access areas; single sign-on; scanned documents read by OCR; rents payable | Done |
| 25 November 2026 | Security: limits on wrong passwords (web, admin and API), shorter sessions, refusing to start without a secret key, tighter single sign-on linking; credit notes and service charge credits fixed; dependency and code scanning in CI | Done |
| 25 November 2026 | Index-linked rent reviews; dealings register; credit control, payment plans and interest on late rent; rent deposit account; void marketing and agent instructions; ITZA and rent per m² Zone A | Done |
| 26 November 2026 | IFRS 16 data pack for finance on the leases the council holds | Done |
| 26 November 2026 | Content Security Policy, HSTS and other browser protections; audit trail locked in the database; Ruff linting and a coverage floor in CI; changelog and release process; procurement and information governance pack; Welsh (Cymraeg) interface as a draft for review | Done |
| 26 November 2026 | Scoped API tokens: read only or read and change, limited to parts of the API, end dates, cancelling, named in the change log; password sign-in to the API off by default | Done |
| 26 November 2026 | Letter templates limited to merge fields, if, for and formatting filters; API description builds without warnings | Done |
| 26 November 2026 | External review fixes: file access by record, API model checks, bulk changes in the change log | Done |
| 27 November 2026 | Departments see their own buildings: property liaisons record headcount for the managing surveyor to check | Done |
| 27 November 2026 | Emailing demands through GOV.UK Notify; tenant portal in three phases (account, demands and documents; repairs, requests, service charges and certificates; messages, insurance, deposit and payment plans); repair reports and requests shared by tenants and departments; procurement pack sections for the portal | Done |
| 28 November to 1 December 2026 | Migration toolkit (trial runs, control totals, sign-off, saved column matching, documents in bulk); condition surveys and backlog maintenance; contractor portal; Microsoft 365 email and shared calendar; large-estate trial at county and unitary scale with performance fixes; user manual rewritten for readability; operational assurance (sign-in security log, live-settings checks, health checks and alerts, restore tests, PostgreSQL 17 in CI) | Done |
| 2 December 2026 | Departments' remaining stages: occupancy counts and public use figures, building safety at a glance, the yearly April check, and costs to the department behind a council switch | Done |
| Before live use of the tenant portal | Pilot with a few tenants; CREST penetration test of `/tenant/`; independent accessibility audit | Planned |
| 2 December 2026 | Release 0.10.0 published, the last alpha release before beta, with a security support policy | Done |
| 3 to 4 December 2026 | Welsh draft brought up to date; assurance documents for councils (assurance summary, responsibility matrix, assurance-status register, hosting schedule, data lifecycle, backup and recovery, integration catalogue, migration method, document control); updates go to the newest release; files removed with their records | Done |
| 5 December 2026 | Release 1.0.0-beta.1 published, the first beta; read-only mirror of the code on [GitLab](https://gitlab.com/phaema1/phaema-app) | Done |
| 17 December 2026 | Release 1.0.0-beta.2 published: demonstration data fix, weekly OWASP ZAP scan, e-learning page protections, and the AI assistant's first two stages, switched off | Done |
| 19 December 2026 | Reinstatement costs for buildings insurance: a figure for each building or unit, indexed each year, full assessments flagged when due, a schedule for the insurer and each recharged lease's share | Done |
| 20 December 2026 | Energy certificates: lettings checked against the minimum energy efficiency standards (E now, B planned from 2031 for let buildings over 1,000 m²), exemptions, and Display Energy Certificates for council-occupied buildings; the first stage of energy and carbon | Done |
| 20 December 2026 | Energy and carbon, first part: meters, energy and water use from bills and readings, emissions by scope with the government's conversion factors (imported each year), building and estate figures year by year against a baseline | Done |
| 20 December 2026 | Energy and carbon: importing meters and supplier or bureau files with trial runs and control totals, an Excel download of each property's figures, energy per person, and a dashboard panel | Done |
| 21 December 2026 | Energy and carbon: carbon targets with progress, energy-saving works with checked savings, energy in the annual health check | Done |
| 21 December 2026 | Energy and carbon: Welsh net zero return and LGA tool exports; departments see their buildings' energy and send meter readings for the managing surveyor to check | Done |
| 21 to 22 December 2026 | Two security reviews of the whole application by the developer, and every fault found fixed; monthly security updates for the parts under PHAEMA | Done |
| 22 to 23 December 2026 | Usability audit and its fixes: one search box, an Administration page, one page to add a letting or a property, first pages for finance officers and tenants, clearer forms and errors, faster dashboards | Done |
| 23 December 2026 | Release 1.0.0-beta.3 published, with energy and carbon as the sixteenth module and a sixth e-learning course | Done |
| 23 to 24 December 2026 | Three levels of surveyor with rights the council sets, portfolio managers with a page and report for each portfolio, and giving out a team's work; release 1.0.0-beta.4 | Done |
| 24 to 25 December 2026 | Security review and fixes; works orders go up to someone who can approve the amount; release 1.0.0-beta.5 | Done |
| 27 December 2026 | One bad email address no longer stops the hourly housekeeping; API change policy, and a check for changes that would break a connected system; release 1.0.0-beta.6 | Done |
| Beta | Find a pilot council; beta checklist (single sign-on and Microsoft 365 on a real account, a clean install by someone following only the guide, a finance officer's check); Welsh reviewed by a qualified translator | In progress |
| Before 1.0 | A live council; CREST penetration test; independent accessibility audit; single sign-on on a live council tenant; a second maintainer or support partner | Planned |
| With a pilot council | Optional AI assistant for staff (see below) | First two stages in testing, switched off |

## Future work

### Assurance before live use

What councils' procurement and IT security teams will ask for before the first live use. See [SECURITY.md](../SECURITY.md).

- **Done:** two-step sign-in (authenticator app, recovery codes, required for administrators by default); security policy and reporting route; limits on repeated wrong passwords; dependency and code scanning on every pull request; Content Security Policy, HSTS and other browser protections; the audit trail locked in the database; a [changelog](../CHANGELOG.md) and [release process](releasing.md); scoped API tokens.
- **Next:** independent penetration test (CREST or CHECK); the first numbered release.
- **Done:** a [procurement and information governance pack](procurement/README.md): service definition, security answers, and templates for the accessibility statement, DPIA, record of processing and retention schedule.
- **With pilot councils:** independent WCAG 2.2 AA accessibility audit; a retention tool that lists and removes records past their date; published case studies.

### Connectors: an optional module

Integrations with other systems are one optional module in the main repository, not a fork. PHAEMA connects through open standards rather than particular products, so the same module serves councils on Microsoft 365, Nextcloud, openDesk, Google Workspace or their own systems. Full review: "PHAEMA integrations: market review and plan" (November 2026).

- **Off by default.** Nothing connects to an outside service until an administrator enters its details and switches it on in Module settings.
- **Each connector switches on separately**, and providers are configurations: sign-in is written once for OpenID Connect, with Microsoft Entra, Keycloak or Google as settings; chat works with Teams, Matrix or Nextcloud Talk; documents with SharePoint or Nextcloud.
- **Nothing depends on it.** Email, PHAEMA passwords and documents stored in PHAEMA stay the defaults and keep working when a connector is off or the outside service is down.
- **Security.** Keys and secrets are set by the installer, never stored in the database; each connector asks only for the permissions it needs; actions through a connector go in the change log. PHAEMA stays on UK hosting.
- **Self-contained code** in its own app (`apps/connectors`), tested with each connector on and off.

### Planned connectors, in priority order

1. **Single sign-on (OpenID Connect): built**, see [the set-up guide](single-sign-on.md); still to be proved against a council's live tenant. Staff sign in with their council account (Microsoft Entra ID, Keycloak, openDesk, Google). Groups map to roles and access areas; two-factor and password rules come from the provider; people disabled there can no longer sign in, and any open PHAEMA session ends within the session limit (10 hours, or 2 hours without use); one local administrator is kept as a backup sign-in.
2. **Ordnance Survey and EPC lookups.** OS Places address search and UPRN when adding a property (free to councils under the Public Sector Geospatial Agreement), OS NGD building footprints, vector map tiles; energy ratings and certificate expiry from the EPC register by UPRN.
3. **Map layers for GIS.** OGC API Features and WFS layers of properties, leases, projects and proposed sites, following access areas and confidentiality, for QGIS, ArcGIS, Cadcorp, MapInfo, GeoServer and Lizmap; read-only PostGIS views for internal GIS teams.
4. **GOV.UK Notify: email built.** Demands with "pay now" links, tenant portal invitations and codes, reply notices and certificate reminders go by email through Notify once a council adds its key. Still to come: arrears reminders and key-date letters by text or post, and emails in Welsh and English.
5. **Chat notifications and approvals.** Reminders, approvals waiting and missed milestones sent to Teams, Matrix (Element, Tchap) or Nextcloud Talk; approve cases and works orders from Teams.
6. **Documents.** Case and project documents kept in the council's SharePoint or Nextcloud, with PHAEMA holding the link; letters edited in the browser with Word online or Collabora; OpenDocument (.odt) output alongside Word.
7. **As councils ask:** filing email to a case or project from any mailbox (IMAP); calendar entries added directly (CalDAV or Outlook), beyond the existing calendar feed; planning constraints on maps; Companies House checks on tenant companies; FixMyStreet Pro reports into maintenance; links to Open Digital Planning (BOPS) applications.

### AI assistant: planned, with a pilot council

Staff ask questions in plain English ("which leases have a break in the next 18 months?", "which buildings have overdue fire risk assessments?") and get an answer worked out from PHAEMA's records, with links to the records used. The assistant can also draft letters, case notes and report text from the council's templates, saved as drafts for a person to check and approve. It is being built in stages, each switched off until an installation chooses it. The first two stages, read-only questions and each person signing in as themselves, are in PHAEMA for testing on demonstration data ([AI assistant](ai-assistant.md)); it will be finished and tried with a pilot council's IT and information governance teams before any council uses it with real records.

- **The council chooses the AI.** PHAEMA adds a Model Context Protocol (MCP) server, a standard interface with a fixed list of tools. Councils connect Microsoft 365 Copilot through Copilot Studio, or run an open-weight model on their own server with an optional add-on and an "Ask PHAEMA" page. No PHAEMA data goes to an AI service the council has not chosen.
- **Off by default**, like every connector, and only for council staff an administrator gives the AI permission to.
- **The protections are in PHAEMA, not the AI.** Every request runs as the person asking, with their roles and access areas; tools only read, or save drafts; nothing is sent or changed without a person's approval; row limits, rate limits and a log of every request.
- **Personal data withheld by default.** Names and contact details are replaced by references before anything reaches the AI, until the council's DPIA covers its AI platform. Document contents and scanned lease text are not given to the AI in the first version.
- **Assurance:** a prompt-injection test set, an accuracy test set for each supported model, the AI endpoint in the penetration test, and templates for the DPIA and an Algorithmic Transparency Recording Standard record.

Built in stages: help and read-only questions, and sign-in for each person with their own account (both in testing), then the local-model page, then drafts, each signed off by the pilot council.

### Energy and carbon: built, with more to come with a pilot council

So that councils can monitor and reduce the energy and carbon of their buildings, with the figures held against the
same buildings, floor areas, occupiers and projects as the rest of the estate. An optional module, "Energy and
carbon", with its own access area. Built in December 2026:

- **Energy certificates:** lettings against the minimum energy efficiency standards, with exemptions, and Display
  Energy Certificates for council-occupied buildings.
- **Recording and reporting:** meters for electricity, gas, oil, heat networks, water and on-site generation;
  figures from bills, meter readings, or supplier and bureau files imported with trial runs and control totals;
  carbon worked out with the government's yearly conversion factors, by scope, location-based; energy and carbon
  per square metre and per person, year on year, for each building and the estate, with an Excel download; gaps
  in the data on the page and the dashboard.
- **Targets and action:** the council's targets with progress against a straight-line path; a register of
  energy-saving works with expected savings and the meters' year before and after; an energy and carbon section
  in the annual health check.
- **Returns:** a workbook laid out like the Welsh public sector net zero reporting template, and figures for the
  LGA's greenhouse gas accounting tool.
- **Departments:** their buildings' energy on their own page, and meter readings sent from a phone, if the council
  chooses.
- Let buildings where the tenant pays are a separate group, left out of the council's totals by default. No
  benchmark figures are shipped until their licences are checked.

**Later, with a pilot council:** benchmarks, weather correction, half-hourly and smart meter data, sharing energy
costs between occupiers by kWh, and comparison with the UK Net Zero Carbon Buildings Standard.

### Service level agreements with departments: planned, with a pilot council

For councils running a corporate landlord model, where services occupy buildings the council holds centrally (see
"PHAEMA and the corporate landlord model"). PHAEMA already records each department's buildings, repair reports,
space requests and the targets on repair jobs and cases; this adds the agreement and the report against it.

- **An agreement for each occupying department,** or one council-wide agreement with variations: which buildings it
  covers, what the corporate landlord provides, the standards, start date and review date.
- **Standards measured from records PHAEMA already keeps:** repair response and completion by priority, space
  request decisions within the case target, compliance certificates in date in the department's buildings, planned
  maintenance done when due, and replies to its yearly confirmation. A department can have its own repair targets
  where the agreement says so.
- **A report for each department,** by quarter and year: each standard met or missed, with the items behind it,
  shown on the corporate landlord's dashboard and, if the council chooses, on the department's own page; exported for
  review meetings.
- **Yearly review** of the agreement alongside the April confirmation, recorded with who agreed any change.
- Charging for property stays in the finance system, as now.

Designed and tested with a pilot council that runs, or is moving to, a corporate landlord model.

### Other later releases

Estate casework, live finance/legal/CRM connectors, imported desk booking and door counter figures, lifecycle planning, full Golden Thread information management (ISO 19650, COBie, IFC), review of the Welsh translation by a qualified translator (see [translating](translating.md)).
