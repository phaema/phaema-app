# Changelog

What changed in each PHAEMA release, for the people who run and use it. Numbers follow
[semantic versioning](https://semver.org/): while PHAEMA is below 1.0 (alpha and beta), a new release can include
changes that need action when updating, and these are listed under **Before updating**. Beta releases are numbered
1.0.0-beta.1, 1.0.0-beta.2 and so on; 1.0.0 is the first release a council runs live. How releases are made is in
[docs/releasing.md](docs/releasing.md).

Run `python manage.py migrate` after every update; the installer's update script does this for you.

## Unreleased

### Fixed
- A test site no longer warns that no backup has been recorded after each reset of its demonstration data.

## 1.0.0-beta.6 (27 December 2026)

The sixth beta fixes a fault found on the test site: one email address refused by the mail server stopped reminders and the
rest of the hourly housekeeping for everyone. **Update if PHAEMA sends email.** It also adds a policy on how the API changes.

### Before updating
- Take a backup first: `./phaema.sh backup`. There are no database changes.
- A few minutes after updating, run `./phaema.sh health`. If it names a staff address the mail server refuses, correct it in
  **Administration**, **Users**.

### Fixed
- One member of staff's address refused by the mail server no longer stops the hourly housekeeping. Everyone else gets their
  reminders, and stepped rents, planned jobs and the rest carry on. A refused address is tried again once a day, and
  `./phaema.sh health` names it.
- If one part of the housekeeping fails, the other parts still run, and the health check says which part failed.
- The Monday email about service charge deadlines goes once to each administrator, not every hour.
- The health check says when the mail server cannot be used. A mail server that does not answer is given up on after
  30 seconds (`EMAIL_TIMEOUT`).
- A test site does not try to email the demonstration's made-up people.

### API
- The API's description now lists the filters on properties: type, purpose, portfolio, occupation and UPRN. They already
  worked, but were not written down.

### For developers
- Every change is checked for anything that would break a connected system: the API, map layers, open data, finance export
  and health check. `python manage.py api_contract` shows what has changed.

### Documentation
- An [API change policy](docs/api-changes.md): what can change in the API and other interfaces, and how much notice councils and
  suppliers get.
- The user manual, technical manual and test programme are reissued for this release.

## 1.0.0-beta.5 (25 December 2026)

The fifth beta fixes the faults found in a security review of the fourth. None let anyone in without an account; they let
surveyors do more than their rights allow. **Update as soon as you can.** Works orders now also go to someone who can approve
the amount.

### Before updating
- Take a backup first: `./phaema.sh backup`. The database changes are applied by themselves when PHAEMA starts.
- **Set who can approve large works orders.** Under **Administration**, **Surveyor levels**, fill in **Approve orders, up to** for
  the level of whoever approves them, such as the head of estates. Until then a surveyor can approve only up to the amount they
  can order without approval, and larger orders go to the administrators.

### Changed
- A works order goes to someone who can approve its amount. Each surveyor level has **Approve orders, up to**. An order above a
  supervisor's amount goes to the next supervisor up, or to the administrators if nobody in the line can approve it. The job's
  page says who will be asked. Before, a supervisor could approve an order of any size.

### Security
- A repair's estimate and final cost cannot be less than zero.
- In Edit records, surveyors add certificates, requirements, components, planned tasks, asset strategies, spaces, events and
  similar records only to properties they manage and agreements on them, and cannot move a record to someone else's.
- In Edit records, surveyors no longer close a rent review, break, option or expiry, or change the date of an event PHAEMA made
  from the agreement. Record what happened on the event's own page, as before.
- Lists you type in to find a name show the name as plain text.
- The AI assistant, where it is switched on, is refused to people whose level does not let them download.

### Documentation
- The user manual, technical manual and test programme are reissued for this release.
- Merging councils and the corporate landlord model are now pages on the website, made from the procurement pack's documents.
- The website tour's page on portfolio managers explains how they link the estates team to the council's departments. The page on
  zoning shops (ITZA) is removed.

## 1.0.0-beta.4 (24 December 2026)

The fourth beta. It lets a council give surveyors different rights by level, for example junior and senior, and name a
portfolio manager as each portfolio's main contact for the departments it serves.

### Before updating
- Take a backup first: `./phaema.sh backup`. The database changes are applied by themselves when PHAEMA starts.
- Every surveyor starts at the second level, which can do what surveyors could before. Nothing changes until an
  administrator gives someone another level or changes the ticks under **Administration**, **Surveyor levels**.
- **If a finance officer is in both the Estates and Finance access areas, untick Estates on their user record**, or their
  My work no longer shows the rent and service charge tasks.
- Surveyors outside the Finance access area no longer see every rent the council pays under Rents payable. Give the Finance
  access area to anyone who needs them all.

### Added
- Three levels of surveyor, for example junior, surveyor and senior. The council chooses the names and what each level can
  do, under **Administration**, **Surveyor levels**: download reports and lists; share a report with everyone; add agreements
  and change their terms; record the outcomes of rent reviews, breaks, options and expiries; share documents with tenants
  and give them portal accounts; give out their team's work; and order works up to a limit without approval. The first level
  starts without any of these, and its works orders need a supervisor's approval. Each person's level is on their user record.
- Portfolio managers. An administrator can name a portfolio manager, a deputy and the departments served for each portfolio
  (**Administration**, **Portfolios**). They report on the portfolio and are the departments' contact in the estates team, and
  see its rent and service charges if they are in the Estates access area, while other surveyors manage the properties. It gives
  no rights to change anything. Each portfolio has its own page, with a report in Word and Excel.
- Give out work. A surveyor at a level that allows it (the third, to begin with) can pass open cases, tasks, events and
  repairs between themselves and the people they supervise, from My work.
- A setting for whether contributors and viewers can download reports and lists (**Module settings**, **Security**). On, as before.

### Changed
- My work shows the finance officer's rent and service charge tasks only to people who are not in the Estates access area.
  Before, a head of estates or a new surveyor in both Estates and Finance, managing no properties, was shown them.
- Rents payable, and its Excel download, show every rent the council pays only to people in the Finance access area and
  administrators. Surveyors see those on properties managed by them, by people they supervise and by anyone they are
  covering for. Before, everyone with a role saw them all.
- The menu on the Edit records pages starts on a line of its own, so the header is less crowded.

### Documentation
- The user manual, technical manual and test programme are reissued for this release. The user manual has new pictures.
- The training courses have a new surveyor module, **Levels, team work and portfolios**, and the administrator's course covers
  surveyor levels and portfolio managers. Every picture in the courses, the help pages and the website has been taken again.
- The website's features and tour, and the procurement pack, describe surveyor levels and portfolio managers.
- In the demonstration data Sam Hughes is at the third surveyor level and Tom Evans at the first, and the Housing Services
  liaison is now Grace Bennett, because she shared a name with a surveyor. Reload the demonstration data to see this.

## 1.0.0-beta.3 (23 December 2026)

The third beta. It fixes the faults found in two security reviews, adds energy and carbon as a sixteenth module, and makes
everyday work easier: one search box, an Administration page, and one page to add a letting or a property. **Install it
soon: it is a security release.**

### Before updating
- Take a backup first: `./phaema.sh backup`. The database changes are applied by themselves when PHAEMA starts.
- The update takes longer than usual, because it also fetches new versions of the parts under PHAEMA.
- On a server set up with the installer, run the install script again once, to add the monthly security updates.
- If a job copies the `backups` folder elsewhere, run it as the account that runs PHAEMA: other accounts can no longer
  read it.
- Surveyors who used Manage data for an optional module (for example compliance or valuations) need the access area that
  includes that module. Check **Administration**, **Users**.
- Works orders over the approval limit whose cost has since gone up need approving again before the job can be closed.
- Anyone using the AI assistant signs it in again after changing their password.
- **Manage data** is now **Edit records**, and settings, users and lists are under **Administration**. Tell your staff.
- Energy and carbon is off until an administrator switches it on in Module settings. Import the government's conversion
  factors before using its figures.


### Security
- Works orders: reopening a cancelled job no longer skips the approval limit or passes the job to a new contractor
  without a new works order. A closed job reopens as completed. A cost over the limit is approved before it is recharged
  or added to a service charge.
- A repair can be charged only to a tenant whose agreement covers the job's property, its building or part of it.
- Parties: for a tenant with a live agreement, only a surveyor who manages one of their properties, or an administrator,
  can change the email, phone and address.
- Tenant portal accounts: surveyors can give Facilities only if they can open the modules it shows.
- `./phaema.sh update` also fetches security updates for the parts under PHAEMA (Python, Django, the database, the web
  server). The new `./phaema.sh refresh` fetches them without a new release, after a backup, and goes back if PHAEMA does
  not start. The server installer runs it on the first Sunday of each month. On a server installed earlier, run the
  install script again to add it. The health check says when the parts were last updated.
- The web server moves to Caddy 2.11.
- Photos over 55 million pixels are refused, and only JPEG and PNG are accepted, as the pages say. Large photos use much
  less of the server's memory.
- Cases with confidential notes: only the owner or an administrator can change who owns the case. If it has no owner,
  the property's managing surveyor can take it on.
- Tenant portal accounts: surveyors add them only for tenants of properties they manage, and can give sight of the
  finances only if they can see that tenant's rent themselves.
- A tenant's change of contact for demands can be accepted only by the property's managing surveyor or an administrator.
- Changing or resetting a password signs the AI assistant out. The page then offers a new private calendar address.
- Portal sign-in codes work only in the browser that asked for them, and stop after 3 wrong tries. Someone else asking for
  codes no longer cancels a tenant's or contractor's code.
- The API answers a property filter that is not valid with a clear message.
- Works orders: an approval now covers the amount approved. A higher estimate or final cost needs approving again, also
  after the order was issued, and the job cannot be closed until then. An order needs an estimate unless it is an
  emergency. Nobody can approve an order they asked for. A job's status, estimate and costs are changed on its own page,
  no longer in Manage data.
- Cases: the person asking for approval chooses the decision they recommend, and only that decision (or Withdrawn) can
  be recorded. Approvals given before this update still allow any decision.
- Finance actions keep to the person's own patch: people who see only their patch cannot raise rent for the whole
  council, credit a charge outside it, or approve or reconcile a service charge they cannot open.
- Credit notes, recharges, interest, case fees and year-end reconciliations sent twice at the same moment are made once.
- A repair's cost can be added only to a service charge year that covers the property and date and is not reconciled.
- Wrong two-step codes are counted for the account across every sign-in. After 10 in 15 minutes (the same limits as
  for passwords) codes are paused, even the right one, and the pause is recorded as a security event.
- Backups can be read only by the account that runs PHAEMA on the server. If a job copies them elsewhere, it must run
  as that account.
- AI assistant: with personal data withheld, case titles, task descriptions and titles given to lease events are
  withheld too.
- Calendar feeds stop on the day after a person's access end date, not at the next housekeeping run.
- A photo with too many pixels gets a clear message.
- The workflow that updates the GitLab mirror uses a fixed version of its checkout step.
- Tenant portal: after an agreement is assigned, the new tenant sees nothing from the former tenant's time, including
  messages, requests, repair reports, charges, payments, the deposit and any balance left. Documents stop being shared
  until staff share them again, the former tenant's billing contact is cleared, and demand emails no longer mention
  the former tenant's arrears.
- Contractor portal: a firm sees only the notes, photos and documents it sent itself. When a job passes to another
  firm, the first firm's answer is cleared, the order needs approving again and a new works order must be issued.
- The change log, its download and the dashboard's recent changes no longer include confidential case notes, or
  confidential projects and their papers, for people who cannot open them. Project budgets, the space module and what
  tenants send through the portal follow the same access rules as their own pages.
- Manage data opens an optional module's records only for people whose access areas include the whole module. Before,
  any Surveyor could open them. Emails sent to tenants there need the rent ledger. Administrators are unaffected.
- Letters leave a blank for the rent balance when the person writing cannot see that rent account, and letters about a
  valuation need the valuation module.
- Energy-saving works no longer name a confidential project to people outside its team.
- Surveyors get the energy module's permissions as soon as PHAEMA is installed or updated, not at the next start.

### Added
- **Add a letting**: one page for a new lease or licence, with the tenant, term, rent, review, who repairs, insures and
  pays for what, and a copy of the agreement. Photos of the pages are joined into one PDF. The full form is still there.
- **Add a property**: one page with what every record needs, and **Add a part of this property**.
- Agreements: **who repairs and decorates what**, in words. Also in the import workbook, reports and letters.
- My work for finance officers: rent overdue, accounts to chase and the next step, charges to send to finance, when to raise
  the next rent, and service charge deadlines. It also lists cases a person is helping with, and leaves out panels about
  properties for people who manage none.
- Tenant portal: a tenant with one agreement goes straight to it, and reporting a repair, messages and requests come first.
- Text size, colours and style are behind one link under the menu.
- **Search PHAEMA**, a box on every page: properties, leases, tenants, cases, repair jobs and projects by name, address,
  postcode, phone number or reference. It shows only what the person can open.
- The lists' own searches find words in any order, references without their zeros and postcodes without their space.
- **Mine** and **Everyone's** on the lists of properties, leases, events, cases and jobs. The choice is remembered.
- Choosing a property, agreement or party in a form: type part of the name instead of scrolling through the list.
- **Administration**: one page, for administrators, for people and access, council settings, the council's lists and
  templates, and checks on how PHAEMA is running. **Manage data** is now **Edit records**, and lists the everyday records
  each person can change, in the order of the main menu; the lists they can only read are one link away. Nobody's
  permissions change, and existing addresses still work.
- The menu is shorter. Your password, two-step sign-in and signing out are under your name, and on a phone the menu opens
  from a button. The record editing pages have PHAEMA's colours and a menu back to the rest of PHAEMA.
- Reinstatement costs for buildings insurance (Asset valuation). Record the reinstatement cost of each building, or
  each unit, with the method, assessor and what it includes; it is brought up to date each year with an index, and a
  full assessment is flagged when due (every three years by default). A unit without its own figure takes a share of
  its building's figure by floor area. Download a schedule for the council's insurer, and each recharged lease's share
  of the sum insured for sharing out the premium. Existing insurance schedules can be imported. Buildings with no
  figure are listed.
- Energy certificates (Compliance): every current letting of a building or unit is checked against the minimum
  energy efficiency standards, using the unit's EPC or else its building's: below E, no EPC, EPC expired, and below B
  for let buildings over 1,000 m² ahead of the planned 2031 standard. Exemptions on the PRS Exemptions Register are
  recorded as a new certificate type. Display Energy Certificates for council-occupied buildings over 250 m² are
  listed by status and rating. Both download to Excel or CSV; the dashboard shows lettings below E. The first stage
  of energy and carbon recording.
- Energy and carbon (new optional module, off by default; access area "Energy and carbon"). Record the meters on each
  building (electricity, gas, oil, LPG, wood pellets, heat networks, water, solar generation and export), with who
  pays and whether each is a sub-meter, and their use from bills, estimates or meter readings (use between readings
  is worked out). Emissions are worked out by scope with the government's conversion factors, at the grid average
  for electricity; an administrator imports each year's factors from the government's flat file, or enters them by
  hand. Each building's page shows kWh, kWh/m², tonnes and kg CO2e/m², water and cost year by year; the estate page
  shows the council's totals by scope and fuel, year by year against a baseline year, the highest energy use per
  square metre, let buildings where the tenant pays as a separate group, and gaps in the data. Demonstration data
  uses illustrative factors, not the published values.
- Energy and carbon: import meters and energy use (Import, "Meters and energy use"), from PHAEMA's template or a
  supplier's or bureau's file matched to it, tried first with control totals of quantity and cost; overlapping
  periods are flagged. Download each property's figures for a year to Excel or CSV. Energy per person, from each
  occupier's headcount at 31 March. A dashboard panel shows meters with nothing recorded in 90 days and buildings
  with no meters.
- Energy and carbon: the council's carbon targets (baseline, target year, reduction, scopes, the decision), with
  progress against a straight-line path on the estate page; a register of energy-saving works on each building
  (kind, status from idea to checked, cost, funding, expected savings, project or job), with the meters' year before
  and year after compared once a year has passed, and a list of all works with an Excel download. The annual health
  check's report includes an energy and carbon section.
- Energy and carbon: annual returns. A workbook laid out like the Welsh Government's net zero reporting template
  (site information, grid electricity, heat and fuels, water, renewables) for each property with meters, with data
  tiers and suggested ownership categories; and the year by scope and fuel for the LGA greenhouse gas accounting
  tool. Departments: if the council chooses, property liaisons and read-only contacts see their buildings' energy
  and emissions, and liaisons send meter readings from a phone, which count at once and are checked by the
  building's managing surveyor (My work). Readings add no use for a period already covered by a bill, supplier's
  file or estimate, so nothing is counted twice.

### Fixed
- Edit records: every box on the property and agreement forms has a name for screen readers.
- The whole-estate dashboard, rent arrears and credit control open much faster on a large estate.
- Tenant portal: tables no longer make the page wider than a phone.
- Forms: **Start a case**, **Report a repair**, new condition surveys, contractors' portal accounts and corrections after a
  site visit have full-size boxes again, and fit a phone. Boxes are tied to their hints and errors for screen readers.
- Pages that are refused, missing or out of date, and faults in PHAEMA, now say what happened and what to do next. Faults
  are written to the log with their details (`./phaema.sh logs`).
- Rent reviews: PHAEMA asks you to confirm a rent that looks like a slip. While the case needs approval, the event page
  leads to the case instead of showing a form that cannot be used.
- Repair jobs: cancelling asks for a reason, keeps it on the job, and says whether a contractor has the works order.
- Users: the role is one choice, and PHAEMA says if a new account has no role, email address or access area.
- Service charges: someone who sees only their own properties is no longer shown deadlines for schedules they cannot open.
- Contributors start on **My work** instead of the whole estate.
- An update or refresh could leave PostgreSQL older than its mapping add-on (PostGIS) needs, and pages then gave a server
  error (500). The two are now updated together and tested while they are built. PHAEMA also checks the add-on when it
  starts, so a refresh goes back if it does not load.
- Recharging a repair to the tenant's rent account gave an error page and raised no charge.
- Energy and carbon: importing a year's conversion factors again (Replace) now clears that year's old figures and
  notes first, so a demonstration set replaced by the published file no longer keeps the demonstration note or
  figures for fuels the file does not give.
- The email that gives someone their test site sign-in now says the site has four demonstration districts, not two.

### Documentation
- E-learning: a sixth course, **Energy and carbon**, and new steps in the others on search, adding a letting or a property,
  reinstatement costs and Administration. Every help picture and nearly every course picture is
  retaken, with most of the website's.
- The user manual, technical manual and test programme are reissued for this release.
- Roadmap: service level agreements with departments, for councils running a corporate landlord model, planned with
  a pilot council (roadmap, website and tour).
- Procurement pack: new document "PHAEMA and the corporate landlord model" (each part of the model mapped to
  PHAEMA, nine set-up steps, day-to-day running, who does what, and what stays in other systems), linked from the
  website's home and councils pages, the tour and the overview.

## 1.0.0-beta.2 (17 December 2026)

The second beta: everything since 1.0.0-beta.1 (5 to 17 December 2026). It puts right six demonstration cases that
could not be opened, adds a weekly security scan and tighter protection for the e-learning pages, and includes the
first two stages of an experimental AI assistant, which is switched off. The aim of the beta is still to find a pilot
council. Supported as set out in [SECURITY.md](SECURITY.md#supported-versions).

### Before updating
- Most installations need do nothing but back up and run `./phaema.sh update`. The update adds database tables for the
  AI assistant, which stay empty while it is switched off.
- **Test sites with the demonstration data:** run `./phaema.sh reset-demo` after updating (or wait for the next reset) to
  put the six cases right.
- **Only if you have been testing the AI assistant from `main`:** it now also needs turning on in Module settings, and
  only people given the AI assistant permission can use it. API tokens are no longer accepted by `/mcp` unless
  `PHAEMA_AI_API_TOKENS=True` (testing only); sign in as yourself instead (see `docs/ai-assistant.md`).

### Added
- **AI assistant (experimental, switched off).** An MCP server at `/mcp` lets an AI the council chooses (Microsoft
  365 Copilot through Copilot Studio, a local model, or another MCP client) answer questions from PHAEMA's records with
  seven read-only tools: help, property search, property details, agreements, lease events, compliance status and cases.
  It is off unless the installer sets `PHAEMA_AI_ASSISTANT` and an administrator turns it on in Module settings. Each
  call runs as one member of staff with their access areas, returns at most 200 records, and is logged for a year.
  Individuals' names and free text are withheld unless `PHAEMA_AI_PERSONAL_DATA=full`. For testing on demonstration
  data only. See `docs/ai-assistant.md`.
- **Signing in to the AI assistant: each person as themselves.** PHAEMA is an OAuth 2.1 authorisation server for its
  MCP server: an AI app sends the person to PHAEMA to sign in (password and two-step code, or the council's own
  sign-in) and agree, then gets tokens that act only for that person (PKCE required; access tokens last an hour; the
  sign-in lasts `PHAEMA_AI_SESSION_HOURS`, 10 by default; refresh tokens work once; tokens are stored only as hashes).
  For Microsoft 365 Copilot, Microsoft Entra ID access tokens are accepted too, from the council's own tenant and for
  the audience in `PHAEMA_AI_ENTRA_AUDIENCES`, and matched to the person's PHAEMA account by their Entra object ID
  (noted at their council sign-in, never by email). A new **AI assistant permission** decides who can use it:
  administrators always, everyone in the roles ticked in Module settings, or people given it through an access area.
  Checked on every request, so a closed account, an ended access date or a removed permission stops at once.
  Administrators add AI apps under *Manage data > AI assistant apps* (a client secret is shown once), can let apps
  register themselves (off by default), and can see and end sign-ins; each person sees and ends their own under *AI
  assistant* in the header.

### Fixed
- **Six demonstration cases could not be opened.** The land purchase and wayleave cases in Northfield, Westbrook and
  Kingsmere gave a server error, because the demonstration data put them at a stage that does not exist. Councils' own
  cases are not affected. Test sites are put right the next time the demonstration data is reset. Found by the weekly
  ZAP scan.

### Security
- **Weekly scan of the running application with OWASP ZAP.** PHAEMA is started in production mode on the demo data
  and scanned signed out, as each staff role (administrator, surveyor, contributor, viewer), and as a tenant and a
  contractor in their portals. The scan is passive (it follows links and checks headers, cookies, error pages and
  information leaks; it submits no forms), adds to the automated checks already run on every change, and does not
  replace the independent penetration test planned before 1.0. Reports are kept for 30 days with each run.
- The e-learning course page (`/static/training/`) now cannot be shown inside another site's frame and has its own
  Content-Security-Policy, like every other page. Found by the first ZAP scan.
- The e-learning course no longer loads its fonts from Google Fonts: they are served by PHAEMA, so opening the
  course sends nothing to Google.

### Documentation
- The roadmap now includes a planned, optional AI assistant for staff, to be finished and tried with a pilot council.
  The first two stages are in PHAEMA, switched off, for testing on demonstration data.
- Website tour: the roadmap slide matches the current roadmap (beta, looking for a pilot council; contractor
  portal, condition surveys and Microsoft 365 email are built), and the security slide notes the DPIA template is
  ready. "Pilot council" is used throughout instead of "trial council".
- Website, after two outside reviews: a ten-slide overview for council decision-makers (`overview.html`); on the
  councils page, what a pilot involves, what adoption costs (cost types, self-hosted or supplier-hosted) and which
  connections to other systems are available now or planned; local government reorganisation and strategic estate
  information more prominent on the home page; beta status stated beside the headline; clearer wording on roles,
  accessibility, the draft Welsh interface, Golden Thread and lock-in. The README lists all four roles.
- Procurement pack: "PHAEMA and local government reorganisation", following MHCLG's LGR Digital and Cyber
  Playbook (when PHAEMA fits in, answers to the contract baseline, a Cyber Assessment Framework mapping, and merging
  or splitting estates). The website, tour and overview say that nothing needs to change on vesting day.
- Website, after a further outside review: "Who supports what" (the project, the council's IT team or supplier,
  the estates team, and if the maintainer stops); what a council has at the end of a pilot; more careful wording on
  reorganisation timing, the change log, server security after installation and outside services contacted; the
  five e-learning courses named; the test count dated; the AI assistant called experimental.
- The assurance register has a new entry, R18, for the AI assistant, and the security answers, record of processing
  and retention schedule cover its request log and sign-ins.

## 1.0.0-beta.1 (5 December 2026)

The first beta release: everything since 0.10.0 (3 to 5 December 2026). PHAEMA now has every feature agreed
for the beta; the aim of the beta is to find a trial council. 1.0.0 follows a live council and an independent security test.
Supported as set out in [SECURITY.md](SECURITY.md#supported-versions).

### Before updating
- `./phaema.sh update` now goes to the newest **release** rather than the latest code on `main`. Test sites
  (`PHAEMA_DEMO_SITE=True`) still follow `main`, and `PHAEMA_UPDATE_FROM=main` or `releases` in `.env` chooses either
  way. The update to this release still uses the old command, which pulls the latest code; to be sure of running the
  release itself, run `git fetch --tags`, `git checkout V1.0.0-beta.1` and `./phaema.sh start`.
- The first `./phaema.sh update` after this change rebuilds the application image from scratch on Debian 13, so it
  takes several minutes longer than usual. Take a backup first, as always.

### Changed
- The application image is now built on Debian 13 (trixie) instead of Debian 12, bringing GDAL 3.10 (was 3.6) and a
  newer Tesseract. Django can now block file and network access from spatial references in imported map files, and
  the warning "gis.W001 The installed version of GDAL does not allow blocking file and network access" no longer
  appears on every command. CI checks the GDAL version, the Welsh OCR language and Django's checks inside the image.
- Departments' costs show the last complete financial year when it has costs, rather than the current year's
  part-year estimate.
- The demonstration civic centre has three safety checks, one due soon with an action open, so departments'
  "Building safety at a glance" has something to show.
- E-learning: six new steps and two quiz questions on occupancy counts, public use, building safety, the yearly
  check and costs to departments; a new tour scene; the website lists numbered releases and health checks as in
  place now; the roadmap shows 1.0.0-beta.1.

### Added
- A read-only mirror of the code on GitLab, https://gitlab.com/phaema1/phaema-app, kept up to date from GitHub
  after every change and release, so the code stays available if GitHub is not.
- `./phaema.sh orphan-files` lists stored files that no record uses, and `--delete` removes them. From now on a
  stored file is removed when the last record using it is deleted or given another file (before, only property
  photos, plans, title documents and lease documents were).
- Data lifecycle (`docs/procurement/data-lifecycle.md`), document control (`docs/procurement/document-control.md`),
  and in `docs/releasing.md` the versions each release runs on, when and how to update, skipping releases and going
  back. The DPIA template, record of processing, retention schedule and security answers now cover the contractor
  portal, departments' counts and confirmations, Microsoft 365 and the security log. The assurance register records
  and closes R16 (files left on disk after some deletions) and R17 (`./phaema.sh update` followed a branch, not a
  release).
- Backup and recovery guide (`docs/backups.md`): what is backed up and what is not (`.env`), consistency, what the
  host must add (off-server encrypted copies, retention), restoring in place and onto a new server, restore tests and
  who does what. Integration catalogue (`docs/integrations.md`): every connection PHAEMA's server or the browser
  makes, every interface other systems use, and every file exchange, with direction, authentication, data and limits.
- A written method for moving to PHAEMA from another system (`docs/migration.md`): planning decisions, the order of
  imports, trial runs and control totals, sign-off, cut-over and a migration log. A hosting schedule template for a
  council's contract with a hosting supplier (`docs/procurement/hosting-schedule.md`).
- Assurance documents for councils in `docs/procurement`: a one-page technical assurance summary, a responsibility
  matrix (developer, council, host, council IT) and an assurance-status register, which replaces the known issues
  table in the technical manual.
- Welsh draft brought up to date: about 390 phrases added since late November, marked as awaiting review.
- The version is shown at the foot of every page ("PHAEMA 1.0.0-beta.1", linking to its release notes), and Help has an
  "About this installation" box with the version and, for installations started with `./phaema.sh`, the commit and
  date the running image was built from. That shows whether an update has really reached a server.

## 0.10.0 (2 December 2026)

Everything since 0.9.0 (10 November to 2 December 2026): the last alpha release before beta. Supported as set out in
[SECURITY.md](SECURITY.md#supported-versions).

### Before updating
- Take a backup first (`./phaema.sh backup`): this release has many migrations, and they are not reversed
  automatically. After updating, `./phaema.sh restore-test` proves the backup can be restored.
- If your proxy or a customisation loads scripts, fonts or map tiles from another address, list it in
  `PHAEMA_CSP_IMG_SOURCES` or `PHAEMA_CSP_CONNECT_SOURCES`, or set `PHAEMA_CSP_REPORT_ONLY=True` first and check the
  browser console.
- PHAEMA now refuses to start a public site (an `https://` PHAEMA_BASE_URL with DEBUG off) whose database password
  is missing, short or a published example, whose cookies are not secure, or that shows tenant portal codes
  without being a test site. The error says what to change. Sites set up by `deploy/install-server.sh` pass.
- Every setting in `.env` now reaches the web and scheduler containers. Until now only the settings listed in
  `docker-compose.yml` did, so Microsoft 365, GOV.UK Notify, CSP and some other settings in `.env` had no effect in
  Docker. Check `.env` for settings you added and no longer want before updating.
- Servers set up before this release: to have administrators emailed about problems every hour, add the health
  check to cron (`15 * * * * root cd /opt/phaema && ./phaema.sh health --alert`), as the installer now does.
- New Python package `notifications-python-client` (GOV.UK Notify): the installer's update script installs it. To
  send emails to tenants, set `PHAEMA_NOTIFY_API_KEY` and `PHAEMA_NOTIFY_TEMPLATE_ID`; without them, emails are
  recorded in PHAEMA but not sent. Never set `PHAEMA_PORTAL_SHOW_CODES` on a live site.
- The new database trigger means a retention purge of the change log needs `SET LOCAL phaema.audit_purge = 'on'`
  in the same transaction (technical manual, Audit trail).
- Letter templates may now use only `{% if %}`, `{% for %}`, `{% comment %}` and the formatting filters listed in
  Help, Documents. Run `python manage.py check_document_templates` to list any template your council changed that
  uses something else; until it is corrected, its letters show a message instead of the text.
- Signing in to the API with a username and password is now off. Give each script or system an API token
  (Manage data, API tokens), or set `PHAEMA_API_PASSWORD_SIGN_IN=True` while you move them over.

### Added
- Departments' pages, the remaining stages (space module). Property liaisons can record **occupancy counts** on a
  phone (people present at set times; average and peak shown against the places) and **public use figures** for
  the managing surveyor to check. Each building page shows **building safety at a glance** (compliance status and
  open remedial actions, read only). From each April, liaisons are asked whether PHAEMA's details for each building
  are **still right**; changes go to the managing surveyor, who replies, and Space, Yearly confirmations lists who
  has answered (one reminder email each April). **Costs to the department** (area, cost per m² and per person, with
  and without notional rent) show only when an administrator ticks "Show departments their costs" in Module
  settings.
- Operational checks. `./phaema.sh health` checks the database, the hourly housekeeping, free disk space, the
  last backup, the last restore test, emails to tenants that were refused and paused sign-ins; with `--alert` it
  emails administrators (and `PHAEMA_ALERT_EMAILS`) about problems, at most once a day for the same ones.
  `/health/full/` gives each result to a monitoring service that sends `PHAEMA_HEALTH_TOKEN`.
- `./phaema.sh restore-test` restores a backup into a separate database, compares it with the live one table by
  table, checks the change log's lock and that every document and photo is in the files backup, times it, and
  records the result. The live data is not touched. Run it at least every three months.
- Sign-in security log: wrong passwords and refusals go to the `phaema.security` logger, and each pause is kept as
  a security event (Manage data, Security events, administrators only, kept a year).
- Tests now run on PostgreSQL 17, the version PHAEMA runs on, and every change is checked by a backup-and-restore
  run in CI.
- Microsoft 365 email and calendar (stages 2 and 3, optional, off by default). PHAEMA can send its emails, tenant
  emails included, from the council's shared mailbox through Microsoft Graph, and keep key dates in a shared
  Outlook calendar, updated every hour. Permissions are limited to the one mailbox with Exchange Online's
  role-based access for applications. A Microsoft 365 page lets administrators check the settings, send a test
  email and update the calendar at once. Setup: `docs/microsoft-365.md`.
- Calendar feeds now offer case target dates, certificate renewals and remedial actions, planned maintenance and
  job target dates, and document reviews as well as lease events, each person choosing what to include. Existing
  feeds keep lease events only until changed, with the same entry IDs.
- Contractor portal (optional, off by default) at `/contractor/`: people at contractors the council invites sign
  in with an emailed code to see their firm's issued works orders, accept them (with an attendance date) or decline
  them with a reason, add progress notes with photos, and report the work done with the cost, invoice reference
  and certificates, which completes the job. The officer is emailed, and sees it all on the job. Help, Maintenance.
- Condition surveys and backlog maintenance: dated surveys of buildings and sites with the work found element by
  element (condition grade, priority 1 to 4, cost, year due, component); finishing a survey updates the property's
  grade and, if wanted, its components'; jobs raised from items; a survey programme showing what is never
  surveyed, overdue or due; a backlog page by priority, element and year with an Excel download; and an import for
  survey firms' spreadsheets. Help, Maintenance.
- Files exported from another system can be imported as they are: their columns are matched to PHAEMA's on
  screen, and the matching can be saved and is used again for the next file with the same columns. Documents can
  be brought across in bulk as a zip file with an index (agreement documents, title documents, floor plans and
  building documents), checked first and kept as a migration run. Help, Importing and exporting.
- Moving from another system: a **trial run** of any import (properties, parties, leases, receipts and the rest)
  that imports and then undoes it; **control totals** (rows and money or area columns) compared three ways, old
  system, file and PHAEMA; a downloadable **check report** of every row with its problems and warnings;
  **warnings** for possible duplicate parties and properties; and **migration runs** kept with their reports and
  signed off by a second administrator. Help, Importing and exporting.
- Map layers for desktop GIS: PHAEMA's property boundaries as an OGC API - Features service at `/api/ogc/`, for
  QGIS, ArcGIS and other GIS, signed in with an API token. Two layers (every property, and top-level holdings
  only), in WGS 84 or British National Grid, with paging, bounding box and simple filters. Help, Maps.
- Tenant portal (optional, off by default) at `/tenant/`: tenants the estates team invites sign in with a code
  emailed each time and see, for their own agreements, the rent account with arrears by age, interest and the next
  credit control step, demands with Pay now links, the statement, key dates, documents the council shares, service
  charge budgets and statements, certificates they must provide, their rent deposit and payment plan; they can ask
  to change contact details, report repairs, make requests, send certificates and insurance documents, query a
  service charge line and message the estates team (#112, #117, #119).
- Emailing demands through GOV.UK Notify: each tenant gets their charges, the total, anything overdue and a Pay now
  link to the council's payment page; every email is kept as a record (#110).
- Repair reports from tenants and departments, with photos, into a triage queue under Maintenance where estates
  raise a job, link to an open job, mark it the tenant's to repair or close it, with a reply the reporter sees (#113).
- Requests that open a case, from tenants (consents such as assign, underlet, alterations and change of use) and
  departments (space requests); each case type says who can ask, with guidance and documents to attach (#115).
- Messages between tenants and the estates team, answered by the managing surveyor or whoever is covering for them;
  certificate reminders to tenants by email; certificates and insurance documents sent by tenants for estates to
  check (#117, #119).
- Departments can see their own buildings: a department's property liaison, and read-only people such as the head of
  service, sign in without a role and see the buildings their department uses, the stacking plan and their own
  space, people and capacity. The liaison records headcount, which the building's managing surveyor checks from
  their dashboard (#109).
- API tokens for other systems: read only or read and change, limited to parts of the API, an end date of at most
  two years, cancelled on their own, stored only as a hash and named in the change log (#103).
- Welsh (Cymraeg) interface, as a draft awaiting review by a qualified translator. An administrator offers it in
  Module settings, under Language; each person then chooses English or Cymraeg at the top of the page.
- IFRS 16 data pack for leases the council holds, with an IFRS 16 treatment, lease end and notes on each lease (#92).
- Index-linked rent reviews worked out from CPI, CPIH or RPI figures fetched from the ONS (#86).
- Dealings register: assignments, underleases, sharing, charges, AGAs and lease chains (#87).
- Interest on late rent, credit control stages, payment plans and a rent deposit account (#88).
- Void marketing case type with agent instructions and particulars (#89).
- ITZA on shops, an ITZA calculator and rent per m² Zone A (#90).
- Text recognised in scanned PDFs (OCR) so they can be searched (#75).
- Finance menu with rents payable; several cases in one project (#76).
- Floor areas to IPMS: All Buildings, level 1 (#73).
- Site visits on the phone with photos, differences from the record and check-measures (#70, #71).
- Estates strategy: holding purposes, asset strategies, Asset Challenge, suitability, objectives, action plan and
  board report (#65, #67); property events pipeline (#68); annual asset management health check (#69).
- Outside users with an access end date; more lease terms; space and occupiers with costs and notional rent
  (#62, #63, #64).
- Property details mapped to the Government Property Data Standard, with its export (#61).
- PDF viewer inside PHAEMA (#59); drag and drop filing of documents and emails (#57).
- Site visit sheet for every case with configurable checklists (#56); site and building details, floor plans and an
  initial valuation report (#54).
- Single sign-on with the council's own accounts (#53); forgotten password reset by email (#50); sign in with an
  email address (#48).
- Property portfolios (#46); lease management additions: dashboard flags, ERV, documents for review, demands on
  hold (#47).

### Changed
- Faster on a large estate, after a trial on a fictional county (8,000 properties, 3,000 agreements, 100,000
  rent charges and receipts, 20,000 jobs, 46,500 documents): the register's map data (59 seconds to about 1), the
  rents home and arrears pages (over 35 seconds to about 5), the compliance overview (8 to about 3), the data
  standard page (14 to about 2, from 8,000 queries to 13) and My work (243 queries to 43). Settings are now read
  once per page. `make_large_estate` builds the fictional county in an empty database for anyone to repeat the
  trial, and a test checks the busiest pages do not run more queries as an estate grows.
- Minimum versions raised to those PHAEMA is tested with: Django REST framework 3.18.3, drf-spectacular
  0.30.0, python-docx 1.2.0 and pytest-django 4.14.0 (#107). Django stays on 5.2, the long-term support release.
- The demonstration data is twice the size: two more fictional districts, Westbrook (DM-W, DL-06) and Kingsmere
  (DM-K, DL-07), follow Northfield's layout with their own names, rents and dates. There are now 147 properties,
  95 agreements, about 120 cases and 49 maintenance jobs. Exampleton and Northfield are unchanged, so the manual,
  e-learning and tour still match. Run `./phaema.sh demo-data --reset` on a test site to load it.

### Fixed
- Year-end service charge statements showed a zero balance once the year was reconciled, because the balancing
  charges were counted as paid on account (#117).
- The API description at `/api/schema/` builds without warnings: both sign-in methods are described, shared choice
  lists have one name, and break notice dates are typed; a test keeps it that way (#104).
- Credit notes allocated to the right charges, and service charge credits (#78).

### Security
- The change log now also records condition surveys and their findings, contractors' progress notes and
  completions, and contractor portal accounts; a tenant's message being answered or read; and the date a tenant
  was reminded about a certificate. Sign-in times are deliberately not logged: they say nothing about the estate and
  sign-ins are in the security log. Each is covered by a test.
- Bulk document imports refuse a zip that would unzip to more than 500 MB in all, holds a document over 50 MB or an
  index over 5 MB, or holds more than 550 files, before anything in it is read.
- The tests now check that a database from the last release upgrades cleanly: they build one with that release's
  code and demo data, then run this version's migrations and demo data over it.
- Uploaded files now open only for people who can open the record they belong to: files held by valuations,
  compliance or maintenance need that module, and files that belong to no record are not served. Before, anyone
  signed in could open a file whose address they knew (#108).
- Records saved through the API now go through the model's own checks, so a property can no longer be made part of
  itself, directly or round a loop; walking the property tree also stops if such a loop ever exists (#108).
- Changes made in bulk (several records at once) are now written to the change log too: unlinking from a project,
  finance export batches, cancelled payment plans, replaced estate strategies, acknowledged tasks, main photos,
  strategy review dates, event assignments and ONS index corrections (#108).
- Letter templates run in a reduced template language: tags such as `{% debug %}`, `{% load %}` and `{% include %}`
  and the `pprint` filter are not available, and merge data is plain text, so a template cannot print other data
  or read files (#104).
- Changes made through the API are now named in the change log under the account that made them, with how they
  arrived (an API token or a password); before, they showed as made by the system (#103).
- Content-Security-Policy and Permissions-Policy headers on every page; report-only mode and extra map tile
  addresses can be set (`PHAEMA_CSP_*`).
- The database refuses to change or delete change log entries (a trigger); deleting a user still clears their name
  from their entries.
- HSTS is sent by PHAEMA itself as well as the Caddy proxy, for councils using their own proxy.
- Every pull request now runs Ruff (including its security rules) and a test coverage minimum; CI actions are pinned
  to commit hashes and Dependabot proposes updates.
- Limits on repeated wrong passwords on the sign-in page, admin site and API; shorter sessions; PHAEMA refuses to
  start without a long secret key; tighter single sign-on linking; dependency and code scanning in CI (#78).

### Documentation
- Manuals, test programme, e-learning, tour and website brought up to date with each feature (#55, #60, #66, #72,
  #74, #77, #91, #93, #102, #111, #114, #116, #118, #120).
- Procurement pack: data protection impact assessment annex, record of processing, retention periods, security
  answers and a second accessibility statement for the tenant portal and emails to tenants (#121).
- Test programme: new tests for browser protections (U11), the locked change log (U12) and Welsh (CY1 to CY5).

## 0.9.0 (10 November 2026)

The first numbered alpha release. It brought together the work of the first eight weeks:

- Property register with maps, INSPIRE boundaries and spreadsheet import (#1, #2).
- Leases and licences with events, reminders, a calendar feed and rent schedules (#2, #3).
- Rent ledger (#7), service charges (#9, #10), asset valuation (#15).
- Case management with supervisor approvals, RICS Code for leasing heads of terms and 1954 Act notices (#11, #12).
- Maintenance (#13); compliance, building information and Golden Thread tiers; open data (#14).
- Document templates with Word export (#16); report builder and ready-made reports (#4, #8, #17).
- Access areas (#28, #29); hand over work (#24); projects (#30 to #32).
- Two-step sign-in and the security policy (#42); server installer with HTTPS, firewall, updates and backups (#36).
- Built-in manual and help, themes and text sizes, e-learning and the website (#4 to #6, #19, #21, #22, #44).
