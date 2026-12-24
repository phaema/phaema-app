#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Builds the PHAEMA project website: what is being built, what it does, why open source, the roadmap,
links to the test site, training, manuals and code, and how to take part.

    python3 website/build.py            # writes website/index.html (a complete page to host anywhere)
    python3 website/build.py --artifact # writes the body-only variant for a claude.ai artifact preview

Edit the LINKS, ROADMAP and other lists below, then rebuild.
"""
import html
import sys
from pathlib import Path

import build_pages

AS_OF = "December 2026"

# Where things live. An empty string shows "coming soon" instead of a link.
LINKS = {
    "test_site": "https://demo.phaema.co.uk",
    "contact": "stuart@phaema.co.uk",  # an email address for enquiries; leave empty to point people to GitHub
    "repo": "https://github.com/phaema/phaema-app",
    "mirror": "https://gitlab.com/phaema1/phaema-app",
    "issues": "https://github.com/phaema/phaema-app/issues",
    "new_issue": "https://github.com/phaema/phaema-app/issues/new",
    "roadmap": "https://github.com/phaema/phaema-app/blob/main/docs/roadmap.md",
    "contributing": "https://github.com/phaema/phaema-app/blob/main/CONTRIBUTING.md",
    "licence": "https://github.com/phaema/phaema-app/blob/main/LICENSE",
    "licensing": "https://github.com/phaema/phaema-app/blob/main/LICENSING.md",
    "help_pages": "https://github.com/phaema/phaema-app/tree/main/apps/help/pages",
    "mac_setup": "https://github.com/phaema/phaema-app/blob/main/docs/setup-mac.md",
    "training": "training/index.html",
    "user_manual": "docs/user-manual.html",
    "technical_manual": "docs/technical-manual.html",
    "test_programme": "docs/test-programme.html",
    "integrations": "docs/integrations-review.html",
    "tour": "tour.html",
    "overview": "overview.html",
    "security": "https://github.com/phaema/phaema-app/blob/main/SECURITY.md",
    "procurement": "https://github.com/phaema/phaema-app/blob/main/docs/procurement/README.md",
    "matrix": "https://github.com/phaema/phaema-app/blob/main/docs/procurement/responsibility-matrix.md",
    "governance": "https://github.com/phaema/phaema-app/blob/main/GOVERNANCE.md",
    "lgr": "merging-councils.html",
    "corporate": "corporate-landlord.html",
}

PILOT_SUBJECT = "PHAEMA pilot council"

# What PHAEMA brings together (title, description)
BRINGS_TOGETHER = [
    ("Property terrier", "The register of land and buildings, mapped from Land Registry boundaries, with UPRNs, floor "
     "areas and titles."),
    ("Lease and key-date records", "Leases, licences and wayleaves, with rent reviews, breaks, expiries and notice "
     "deadlines that remind the right people."),
    ("Buildings and compliance", "Repairs and works orders, condition surveys and the backlog they find, "
     "certificates, remedial actions and Golden Thread information for every building."),
    ("Asset valuation", "The rolling programme, Red Book records, the year-end schedule for finance, and "
     "reinstatement costs for buildings insurance."),
    ("Projects, acquisitions and disposals", "Gateways, budgets, risks and the register changes completion needs."),
    ("Estate strategy", "Each property's holding purpose, asset strategy and suitability, the Asset Challenge, the "
     "strategy's objectives and action plan, a five-year pipeline of property events and an annual health check, "
     "organised around the RICS guidance on public sector asset management."),
    ("Energy and carbon", "Meters and use for each building, emissions worked out with the government's yearly factors, "
     "progress against the council's targets, and whether energy-saving works did save energy."),
    ("Space and occupation costs", "Who occupies each operational building, floor by floor, how well the space is "
     "used, and what occupation costs each department. Departments see their own buildings, keep headcount and "
     "occupancy counts up to date, see where safety checks stand and confirm their details each April."),
    ("Rents and service charges, if wanted", "Optional ledgers that feed the council's finance system, or leave this "
     "to the systems it already has."),
    ("A tenant portal, if wanted", "Tenants see their account, demands and documents, report repairs, ask for "
     "consents and message the estates team, so fewer calls and emails."),
]

WHO_FOR = [
    ("Councils merging under local government reorganisation", "Which must bring two or more estates' records "
     "together. PHAEMA can be piloted in the shadow year, giving the new council the chance to bring its "
     "predecessors' records into one system as their existing contracts end. No licences to inherit, and trial "
     "runs and control totals for every import."),
    ("District and borough councils", "With a small estates team and an ageing terrier or spreadsheets."),
    ("Smaller unitary authorities", "That want one system without enterprise licence costs."),
    ("Combined authorities and development bodies", "Running acquisitions, disposals and regeneration programmes."),
]

WAYS = [
    ("Run it yourselves", "The council's IT team installs PHAEMA with one command on its own servers or on UK or EU "
     "cloud hosting."),
    ("Have a supplier host it", "Any IT supplier can host and support PHAEMA under the open licence, so the council "
     "can change supplier without changing system."),
    ("Become a pilot council", "Pilot councils run the test programme with their own staff and their own data, and "
     "decide which connectors come first. The project helps with setting up, bringing data across and training."),
]

PILOT_STEPS = [
    ("Assess", "Look together at the council's current systems, records and priorities, and agree what the pilot "
     "should show."),
    ("Bring records across", "Import a representative sample of properties and leases with the migration toolkit, "
     "checked against control totals."),
    ("Test with staff", "Estates staff do real tasks in PHAEMA and work through the parts of the test programme "
     "that matter to the council."),
    ("Evaluate", "Look at what worked, what did not, and what the council would need before going further."),
    ("Decide", "Go ahead, widen the pilot, or stop. The council keeps its data and the code either way."),
]

PILOT_OFFER = [
    "Help setting up, by video call and email",
    "Help bringing a sample of records across with the migration toolkit",
    "Training sessions for estates staff, alongside the e-learning",
    "Some visits in person, by arrangement",
    "A say in what is built next, starting with which connectors come first",
]

PILOT_RESULTS = [
    "A sample of the council's property register, reconciled with its current records",
    "A sample of its leases and key dates in PHAEMA",
    "Results from the agreed parts of the test programme",
    "A list of defects and of what the council would still need",
    "An estimate of the work to bring all its records across",
    "A recommendation on hosting and how to go further, if it wants to",
]

# (who, what they do)
SUPPORT = [
    ("The PHAEMA project", "Maintains the code: fixes defects, publishes numbered releases with notes, and fixes "
     "security problems to the targets in the security policy. It does not run councils' installations."),
    ("The council's IT team, or a supplier it chooses", "Runs the installation: hosting, applying releases, "
     "backups and recovery, monitoring, and first-line help for staff. Any supplier can do this, because the "
     "code is open."),
    ("The council's estates team", "Owns the records and decides how PHAEMA is set up: roles, access areas, "
     "which modules are switched on, and checking data brought across."),
    ("If the maintainer stops", "The code stays open for any council or supplier to carry on, with a public "
     "mirror. The plan for a second maintainer or support partner is in the governance page."),
]

PILOT_COUNCIL = [
    "A lead officer in the estates team",
    "Staff time to test, and to say what works and what does not",
    "A sample of the council's property and lease records",
    "Somewhere to run PHAEMA: the council's own server, a hosting supplier, or the project's help to set one up",
    "An IT contact, and the council's own data protection checks (the procurement pack has templates)",
]

# (cost, run it yourselves, a supplier hosts it)
COSTS = [
    ("Software licence", "None", "None"),
    ("Hosting", "A server on the council's own infrastructure or cloud account", "Part of the supplier's charge"),
    ("Setting up", "The council's IT team installs and configures it", "The supplier installs and configures it"),
    ("Bringing records across", "Estates and IT staff time, with the migration toolkit; tidying old records is "
     "often the largest part", "As for running it yourselves, or bought from the supplier"),
    ("Training", "Staff time; the e-learning and manuals are free", "Staff time, plus any training the supplier "
     "offers"),
    ("Support and updates", "The council's IT team applies updates; support can be bought from any supplier",
     "Part of the supplier's charge"),
    ("Changes and connectors", "Optional: paid for by the council, then shared with every council",
     "Optional: as for running it yourselves"),
]

SYSTEMS_NOW = [
    "Finance: an export file of demands and credit notes for the finance system, and receipts imported back",
    "Email and calendars: Microsoft 365 mailboxes and a shared calendar, or ordinary email and a calendar feed",
    "Sign-in: single sign-on with Microsoft 365 (Entra ID) or another OpenID Connect service",
    "GIS: map layers for QGIS, ArcGIS and other GIS (OGC API - Features)",
    "Tenants: emails through GOV.UK Notify, and Pay now links to the council's own payment page",
    "Everything else: an open REST API with scoped tokens, and Excel and CSV downloads of every list",
]

SYSTEMS_PLANNED = [
    "Ordnance Survey address, UPRN and EPC lookups",
    "Texts and letters through GOV.UK Notify",
    "Notifications in Teams, Matrix or Nextcloud Talk",
    "Documents kept in SharePoint or Nextcloud",
    "Live finance, legal and CRM connectors",
]

SECURE_NOW = [
    ("Two-step sign-in", "A code from an authenticator app after the password, required for administrators by "
     "default and for everyone if the council chooses. Single-use recovery codes, and administrators can reset a "
     "lost phone."),
    ("Limits on password guessing", "Sign-in pauses after repeated wrong passwords for one account or from one "
     "connection, on the sign-in page, the administration pages and the API alike. Sessions end after a working day, "
     "or two hours without use."),
    ("Single sign-on, if wanted", "Staff can sign in with the council's own accounts through Microsoft 365 (Entra "
     "ID) or another OpenID Connect service, so the council's own sign-in rules apply. Outside consultants can keep "
     "a PHAEMA sign-in. Tested against a stand-in service; not yet proved on a council's live tenant."),
    ("Access by role and area", "Roles decide what people can change and access areas decide what they can open, "
     "checked on the server for every page, download, report and API call. Three levels of surveyor, named by the "
     "council, set who can download reports, change agreements and order works without approval."),
    ("A log of every change", "Who changed what and when, across properties, leases, cases, finance, access and "
     "sign-in. The database refuses changes to the log made through the application; someone with direct access "
     "to the database server could still alter it, so that access is kept to the host's administrators."),
    ("API tokens for other systems", "Each system gets its own key, limited to reading or changing, to the parts "
     "of the API it needs and to an end date, and cancelled on its own. No passwords in scripts."),
    ("Browser protections", "A strict Content Security Policy, HSTS and other headers on every page limit what a "
     "malicious script or link could do."),
    ("Your data, your hosting", "PHAEMA runs on the council's own servers or UK or EU hosting, and sends no estate "
     "data or usage data to the project. The only outside services it contacts are map tiles from Ordnance Survey "
     "or OpenStreetMap (fetched by the browser), and any the council switches on, such as Microsoft 365, GOV.UK "
     "Notify or Ordnance Survey lookups."),
    ("Secure servers by default", "The installer sets up HTTPS, a firewall, automatic security updates and nightly "
     "backups. Keeping the server secure after that is the job of the council's IT team or its hosting supplier."),
    ("Open to inspection", "Every line of code, every automated test and the security policy are public."),
    ("Numbered releases", "Each release is numbered (1.0.0-beta.5, 25 December 2026) with notes on what changed and what to do "
     "before updating, and a published period for security fixes."),
    ("Health checks and restore tests", "An hourly check emails administrators if housekeeping, backups, disk space "
     "or sign-ins need attention, and a restore test proves a backup can be brought back without touching live "
     "data."),
]

BEFORE_LIVE = [
    "An independent penetration test by a CREST or CHECK accredited tester, with a summary of the results published",
    "Single sign-on proved against a pilot council's live Microsoft 365 tenant and its conditional access rules",
    "An independent accessibility audit against WCAG 2.2 AA",
]

CAPABILITIES = [
    ("Property register", "Estates, sites, buildings and units in a tree, with UPRN and USRN, floor areas (GIA, NIA "
     "and GEA to the RICS Code of Measuring Practice, and IPMS: All Buildings figures alongside, with the basis "
     "stated), titles, photos, disposals and a map drawn from Land Registry INSPIRE parcels. Each site "
     "and building records its construction, roof, windows, services and floor plans, gathered into a property "
     "report. Designations, overall condition, vacancy, planned disposals and yearly running costs are recorded "
     "too. Shops have an ITZA calculator, giving the rent per m² Zone A."),
    ("Leases and key dates", "Leases, licences and wayleaves, let out or held. Rent reviews, breaks, expiries and "
     "notice deadlines become events with email reminders and a calendar feed. Leases, deeds and plans held as PDFs "
     "open in a built-in reader, with search across the wording; scanned documents are read on the council's own "
     "server so they can be searched too. Rents the council pays as a tenant are listed with every payment due over "
     "the next twelve months. Index-linked reviews are worked out from CPI, CPIH or RPI figures fetched from the "
     "ONS, with caps and collars. Assignments and underleases are tracked from consent to completion, keeping every "
     "former tenant, and rent deposits have their own account."),
    ("Cases and approvals", "Consents, renewals, dilapidations and enquiries with stages, tasks and statutory target "
     "dates. Supervisors approve decisions, with conflicts of interest declared first. Documents and saved emails are filed by "
     "dragging them onto the case. Each case has a site visit "
     "sheet for a phone or to print: safety information, the property details and a checklist the council sets "
     "for each type of case. Visits are recorded on the phone with photos, and differences from the property "
     "record are listed for the managing surveyor to apply. Vacant property is marketed through a marketing case, "
     "with agents' instructions, fees and asking terms, and particulars filled in from the record."),
    ("Projects", "Developments, acquisitions, disposals and programmes taken through four gateways, with milestones, a "
     "budget by financial year, risks and a checklist of the register changes completion needs. The cases that make "
     "up a project, from acquisitions to lettings, are listed on it in order."),
    ("Document library", "Thirty letter and notice templates, from consent letters to section 25 notice particulars, "
     "filled in from the case and downloaded to Word. Councils can adapt them and add their own."),
    ("Rents and arrears", "Demand runs, VAT, credit notes, receipts imported from finance, aged arrears and an export "
     "file for the finance system. Credit control takes each debt through reminder, final notice and an arrears case; "
     "payment plans pause the chasing while they are kept; interest on late rent is worked out to the lease. "
     "For the leases the council holds, finance gets an IFRS 16 data pack: every future payment, the lease term "
     "and the changes in the year, ready for the discount rate."),
    ("Service charges", "Budgets, apportionment by floor area with caps, actual costs and year-end reconciliation on "
     "the RICS service charge timetable."),
    ("Tenant portal", "An optional, separate area where tenants the estates team invites sign in with a code emailed "
     "each time. They see their own rent account, arrears, demands with Pay now links to the council's payment page, "
     "statement, key dates, shared documents, service charges, certificates they must provide, deposit and payment "
     "plan; they report repairs, ask for consents, send certificates and message the managing surveyor. Demands "
     "and reminders go by email through GOV.UK Notify."),
    ("Maintenance", "Repairs with target dates, who pays under the lease, works orders and their approval, recharges, "
     "planned maintenance and component lifecycles. Repairs reported by tenants and departments wait in a triage "
     "queue until estates decide what becomes a job. Condition surveys record what each building needs and when, "
     "building a costed backlog by priority and element, and an optional contractor portal lets contractors see "
     "their works orders, accept them, give a date to attend, add photos and certificates, and report completion."),
    ("Compliance", "Fire, gas, electrical, water, asbestos, lift and EPC certificates with remedial actions, and site "
     "hazards shown before every visit. Lettings are checked against the minimum energy efficiency standards, and "
     "Display Energy Certificates against their renewal dates. For the Golden Thread, higher-risk buildings are screened into tiers an "
     "officer confirms, and building information is kept by category with every version. Full Golden Thread "
     "information management is on the roadmap."),
    ("Energy and carbon", "Meters on each building, with energy and water use from bills, readings or a supplier's file. "
     "Emissions by scope with the government's yearly conversion factors, progress against the council's targets, and "
     "energy-saving works checked against the meters a year later. Exports for the Welsh net zero return and the LGA's "
     "accounting tool. Departments can see their buildings' energy and send readings."),
    ("Asset valuation", "The rolling valuation programme, internal or external valuers, Red Book records, impairment "
     "prompts, an initial valuation report drawn from the property record, and the year-end schedule for finance. "
     "Reinstatement costs for buildings insurance, indexed each year, with a schedule for the insurer and each "
     "recharged lease's share."),
    ("Estate strategy", "Holding purposes with the council's own sub-categories; an asset strategy for each property "
     "(retain, invest, remodel or share, release, dispose) with who decided and the minute reference; the Asset "
     "Challenge run as a case; suitability grades; strategy reviews prompted on My work; an estate-wide overview; the "
     "adopted strategy with objectives, an action plan and a board report; a five-year property events pipeline; and "
     "an annual asset management health check compared with the year before."),
    ("Space and occupiers", "Departments, teams and outside organisations such as the NHS in each building, floor "
     "and room, with a stacking plan, headcount and use of space, and each occupier's share of the building's "
     "costs, including a notional rent for freehold buildings. The property report sets it out for checking on "
     "site."),
    ("People and access", "Four roles (administrator, surveyor, contributor and viewer) decide what people can change; access areas decide who sees each module. "
     "Three levels of surveyor, for example junior and senior, set who can download reports, change agreements or order "
     "works without approval. A portfolio manager reports on a portfolio and is the main contact for the departments it "
     "serves, while other surveyors manage the properties. Supervisors can give out their team's work. There is also cover for "
     "absence, accounts for outside consultants that end on a set date, and a hand-over of a leaver's work in one "
     "step."),
    ("Reports and open data", "Ready-made and custom reports to Excel and CSV, the Transparency Code land and assets "
     "list, an open API and a change log of every edit. The whole estate can be exported in the layout of the "
     "Government Property Data Standard, with a table of how complete the records are. Properties and sites are "
     "published as map layers for QGIS, ArcGIS and other GIS (OGC API - Features). A migration toolkit brings records "
     "across from another system with trial runs, control totals, an exception report and sign-off."),
]

OPEN_SOURCE = [
    ("No licence fees", "Any council can download and run PHAEMA. Money goes on hosting, support and improvements "
     "that every council then shares."),
    ("No proprietary lock-in", "Data sits in an open PostgreSQL database with exports to CSV, Excel and GeoJSON. Any supplier, or "
     "the council's own IT team, can host and support it, so changing supplier does not mean changing system."),
    ("Open to inspection", "Every line of code can be read, tested and security-reviewed by the council or anyone it "
     "trusts. Nothing is hidden behind a vendor's contract."),
    ("Build once, share everywhere", "When one council pays for a feature, every council gets it. Improvements come "
     "back to the shared code under the AGPL licence, so nobody can take it private."),
    ("Follows government guidance", "The Technology Code of Practice asks the public sector to be open, use open "
     "standards and make code reusable. PHAEMA is built on the GOV.UK Design System and aims for WCAG 2.2 AA; an "
     "independent accessibility audit comes before live use."),
    ("Your data, your hosting", "Councils choose where PHAEMA runs: their own servers or UK or EU hosting. Planned "
     "connectors use open standards, so they work with Microsoft 365 or with open-source alternatives."),
]

# (status, title, items)
ROADMAP = [
    ("done", "Built", [
        "Property register, map and Land Registry boundaries",
        "Leases, key dates, reminders and calendar feed",
        "Cases, approvals and the document library",
        "Rent ledger and service charges",
        "Maintenance and compliance, with Golden Thread building tiers and versioned building information",
        "Asset valuation, with reinstatement costs for insurance",
        "Energy and carbon: certificate checks, meters, emissions, targets, energy-saving works and annual returns",
        "Space, occupation and costs by occupier",
        "Estate strategy: asset strategies, the Asset Challenge and suitability",
        "Strategy objectives, action plan and board report; property events pipeline; annual health check",
        "Projects with gateways, budgets, risks and completion",
        "Surveyor levels, portfolio managers, access areas, cover and hand-over of work",
        "Reports, imports, open data and API",
        "Help, user and technical manuals, and e-learning courses for surveyors, finance, maintenance, energy, administrators and viewers",
        "One-step server installation with HTTPS and nightly backups",
        "A public test site, reset every 48 hours",
        "Two-step sign-in (multi-factor authentication) and a published security policy",
        "Single sign-on with the council's own accounts (Microsoft 365 and others), as an option",
        "Site and building details, floor plans, property and valuation reports, and site visit sheets",
        "Site visits recorded on the phone, with photos and differences from the record to apply",
        "Index-linked rent reviews from ONS figures; dealings register; rent deposit accounts",
        "Credit control, payment plans and interest on late rent",
        "Void marketing with agent instructions; ITZA and rent per m² Zone A for shops",
        "Limits on password guessing, shorter sessions, and code and dependency scanning on every change",
        "IFRS 16 data pack for finance on the leases the council holds",
        "Welsh (Cymraeg) interface, chosen by each person, as a draft for review",
        "Content Security Policy and a change log protected by the database",
        "A procurement and information governance pack for councils' assessments",
        "Scoped API tokens for other systems, with password sign-in to the API off",
        "Letter templates in a limited language that cannot print other data or read files",
        "Tenant portal: rent account, demands with Pay now, documents, repairs, requests, service charges, certificates and messages",
        "Demands and tenant emails through GOV.UK Notify",
        "Repair reports and requests from tenants and departments, triaged by estates",
        "Condition surveys, a costed maintenance backlog and lifecycle forecast",
        "A contractor portal for works orders: accept, attend, photos, certificates and completion",
        "Map layers for QGIS, ArcGIS and other GIS (OGC API - Features), by API token",
        "A migration toolkit: trial runs, column mapping, control totals, documents and sign-off",
        "Assurance documents for councils: summary, responsibilities, assurance register, hosting schedule, data lifecycle",
        "Release 1.0.0-beta.5, with a read-only mirror of the code on GitLab",
    ]),
    ("now", "Now: beta", [
        "Finding a pilot council to use PHAEMA on a copy of its own records",
        "A major test programme run by council staff",
        "Feedback from testers on the public test site",
        "Fixing what testing finds, and preparing for an independent penetration test and accessibility audit",
        "A pilot of the tenant portal with a few tenants",
    ]),
    ("next", "Next: connectors", [
        "Ordnance Survey address, UPRN and EPC lookups",
        "Texts and letters to tenants through GOV.UK Notify (email is built)",
        "Notifications in Teams, Matrix or Nextcloud Talk",
        "Documents kept in SharePoint or Nextcloud",
    ]),
    ("later", "Later", [
        "An optional AI assistant for staff: plain-English questions answered from PHAEMA's records, "
        "and drafts for a person to approve, using the council's own AI (Microsoft 365 Copilot or a local model). "
        "Experimental: the first two stages are built but switched off, and are not available for live use; to be "
        "finished with a pilot council",
        "Service level agreements with departments, for councils with a corporate landlord model: standards for "
        "repairs, space requests and compliance, reported for each department",
        "Full Golden Thread information management",
        "Live finance, legal and CRM connectors",
        "Welsh translation reviewed by a qualified translator",
    ]),
]

# (title, description, link key, link text)
RESOURCES = [
    ("Security policy", "What protects PHAEMA today, the known gaps, and how to report a security problem.",
     "security", "Read the security policy"),
    ("Procurement pack", "A service definition, answers to common security questions, and templates for the "
     "accessibility statement, DPIA, record of processing and retention schedule.",
     "procurement", "Read the procurement pack"),
    ("Five-minute overview", "Ten slides for council decision-makers: the problem, what PHAEMA does, what it costs "
     "and how a pilot works.", "overview", "See the overview"),
    ("Tour", "A self-running, clickable tour of every part of PHAEMA, for a first look or a screen at an event.",
     "tour", "Watch the tour"),
    ("Test site", "Try PHAEMA with fictional data: a council estate, leases, cases and projects to explore. "
     "Request a sign-in on the site; the data is reset every 48 hours.",
     "test_site", "Open the test site"),
    ("Training", "Six interactive courses, for surveyors, finance, maintenance, energy, administrators and viewers, using "
     "the real screens.", "training", "Start the training"),
    ("User manual", "How to do each task in PHAEMA, with worked examples from the demonstration data.",
     "user_manual", "Read the user manual"),
    ("Help pages", "The same help that appears inside PHAEMA, readable on GitHub.", "help_pages",
     "Browse the help"),
    ("Technical manual", "Architecture, frameworks, data model, security, hosting and how to extend PHAEMA.",
     "technical_manual", "Read the technical manual"),
    ("Test programme", "The tests council staff run before go-live, with expected results to record.",
     "test_programme", "See the test programme"),
    ("Source code", "The full application under the AGPL, with its automated tests and installation scripts.",
     "repo", "Go to GitHub"),
    ("Roadmap", "What is built, what is being tested and what comes next.", "roadmap", "Read the roadmap"),
    ("Integrations review", "The market review behind the connectors plan, including open-source GIS and Microsoft "
     "365 alternatives.", "integrations", "Read the review"),
]

# (who, what they can do)
INVOLVE = [
    ("Councils", "Try the test site, run parts of the test programme with your own staff, and tell us what your "
     "estates team needs. Pilot councils run PHAEMA with their own data, get help setting it up, and shape what is "
     "built next."),
    ("Surveyors and estates staff", "Check that the processes match how you work: rent reviews, the 1954 Act, "
     "service charges, valuations and casework. Practical corrections from practitioners are the most valuable "
     "contribution of all."),
    ("Developers", "Pick up an issue, fix a bug or build a connector. PHAEMA is Django and PostGIS with an automated "
     "test suite; contributions are signed off under the Developer Certificate of Origin."),
    ("GIS and data teams", "Help shape the map layers, OS and EPC lookups and open data output so PHAEMA fits "
     "the systems you already run."),
    ("Suppliers", "Host and support PHAEMA for councils. The code is free for you to use; the AGPL asks only that "
     "your improvements are shared."),
]


def esc(s):
    return html.escape(s, quote=True)


# Simple line icons (24 by 24, drawn with the card's colour). No emoji, no third-party logos.
ICONS = {
    "pin": '<path d="M12 21s-7-6.2-7-11.5A7 7 0 0 1 19 9.5C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',
    "doc": '<path d="M7 3h7l5 5v13H7z"/><path d="M14 3v5h5M10 13h6M10 17h6"/>',
    "shield": '<path d="M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6z"/><path d="M9 12l2 2 4-4"/>',
    "chart": '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "pound": '<path d="M16 6.5A4 4 0 0 0 9 9v4.5M6 13.5h8M6 20h12M9 13.5c0 2.8-.9 4.8-3 6.5"/>',
    "clipboard": '<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V3h6v1M9 10h6M9 14h6M9 18h3"/>',
    "building": '<path d="M4 21V5l8-3v19M12 9h8v12M7 8h2M7 12h2M7 16h2M15 13h2M15 17h2M2 21h20"/>',
    "users": '<circle cx="9" cy="8" r="3.5"/><path d="M2 20c0-3.5 3-6 7-6s7 2.5 7 6M16 4.5a3.5 3.5 0 0 1 0 7M18 14c2.3.7 4 2.9 4 6"/>',
    "phone": '<rect x="7" y="2" width="10" height="20" rx="2"/><path d="M11 18h2"/>',
    "lock": '<rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>',
    "key": '<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M16 7l3 3M14 9l2 2"/>',
    "list": '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
    "plug": '<path d="M9 2v6M15 2v6M6 8h12v3a6 6 0 0 1-12 0zM12 17v5"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.5 3.8 5.5 3.8 9s-1.3 6.5-3.8 9c-2.5-2.5-3.8-5.5-3.8-9S9.5 5.5 12 3z"/>',
    "server": '<rect x="3" y="4" width="18" height="7" rx="1.5"/><rect x="3" y="13" width="18" height="7" rx="1.5"/><path d="M7 7.5h.01M7 16.5h.01"/>',
    "eye": '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    "code": '<path d="M8 6l-6 6 6 6M16 6l6 6-6 6M14 4l-4 16"/>',
    "share": '<circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="18" cy="18" r="2.5"/><path d="M8.2 10.8l7.6-3.6M8.2 13.2l7.6 3.6"/>',
    "unlock": '<rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 7.5-2"/>',
    "book": '<path d="M4 4h6a2 2 0 0 1 2 2v14a2 2 0 0 0-2-2H4zM20 4h-6a2 2 0 0 0-2 2v14a2 2 0 0 1 2-2h6z"/>',
    "play": '<circle cx="12" cy="12" r="9"/><path d="M10 8l6 4-6 4z"/>',
    "cap": '<path d="M2 9l10-5 10 5-10 5zM6 11v5c3 2 9 2 12 0v-5M22 9v6"/>',
    "check": '<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 12l3 3 5-6"/>',
    "help": '<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.7M12 17h.01"/>',
    "route": '<circle cx="6" cy="19" r="2"/><circle cx="18" cy="5" r="2"/><path d="M8 19h8a3 3 0 0 0 0-6H8a3 3 0 0 1 0-6h8"/>',
    "map": '<path d="M9 4L3 6v14l6-2 6 2 6-2V4l-6 2zM9 4v14M15 6v14"/>',
    "layers": '<path d="M12 3l9 5-9 5-9-5zM3 13l9 5 9-5"/>',
}


def icon(name, size=32):
    return (f'<svg class="icon" aria-hidden="true" focusable="false" width="{size}" height="{size}" '
            f'viewBox="0 0 24 24">{ICONS[name]}</svg>')


def cards(items, icons, tone="go"):
    """Cards with a line icon and a coloured top edge, one for each (title, description)."""
    return "\n".join(f'      <div class="card tone-{tone}">{icon(i)}<h3>{esc(t)}</h3><p>{esc(d)}</p></div>'
                     for (t, d), i in zip(items, icons, strict=True))


# Which family each capability belongs to, for its card colour on What it does (as on the home page).
FAMILIES = [
    ("Property", "go", ["Property register", "Document library", "Space and occupiers"]),
    ("Leases and income", "link", ["Leases and key dates", "Rents and arrears", "Service charges", "Tenant portal"]),
    ("Buildings", "amber", ["Maintenance", "Compliance", "Energy and carbon"]),
    ("Strategy and value", "ink", ["Cases and approvals", "Projects", "Asset valuation", "Estate strategy",
                                   "Reports and open data", "People and access"]),
]
CAPABILITY_ICONS = {
    "Property register": "pin", "Document library": "doc", "Space and occupiers": "building",
    "Leases and key dates": "calendar", "Rents and arrears": "pound", "Service charges": "list",
    "Tenant portal": "users", "Maintenance": "shield", "Compliance": "check", "Energy and carbon": "chart",
    "Cases and approvals": "clipboard",
    "Projects": "route", "Asset valuation": "chart", "Estate strategy": "map", "Reports and open data": "layers",
    "People and access": "key",
}


def link(key, text, cls=""):
    url = LINKS.get(key, "")
    if not url:
        return '<span class="soon">Coming soon</span>'
    c = f' class="{cls}"' if cls else ""
    return f'<a{c} href="{esc(url)}">{esc(text)}</a>'


def capability_list():
    text = dict(CAPABILITIES)
    named = [t for _f, _tone, titles in FAMILIES for t in titles]
    if sorted(named) != sorted(text):
        raise SystemExit("Every capability in CAPABILITIES needs a place in FAMILIES")
    out = []
    for family, tone, titles in FAMILIES:
        out.append(f'    <h3 class="sub family-title tone-{tone}">{esc(family)}</h3>\n    <div class="cards">')
        out.append(cards([(t, text[t]) for t in titles], [CAPABILITY_ICONS[t] for t in titles], tone))
        out.append("    </div>")
    return "\n".join(out)


def open_source_list():
    return cards(OPEN_SOURCE, ["pound", "unlock", "eye", "share", "book", "server"])


def roadmap_columns():
    out = []
    for status, title, items in ROADMAP:
        lis = "".join(f"<li>{esc(i)}</li>" for i in items)
        out.append(f'      <section class="stage stage--{status}" aria-label="{esc(title)}">'
                   f'<h3><span class="stage__mark" aria-hidden="true"></span>{esc(title)}</h3><ul>{lis}</ul></section>')
    return "\n".join(out)


RESOURCE_ICONS = ["shield", "clipboard", "chart", "play", "globe", "cap", "book", "help", "doc", "check", "code", "route",
                  "plug"]


def resource_list():
    rows = []
    for (title, desc, key, text), i in zip(RESOURCES, RESOURCE_ICONS, strict=True):
        rows.append(f'      <li class="card tone-link">{icon(i)}<h3>{esc(title)}</h3><p>{esc(desc)}</p>'
                    f'<p class="go">{link(key, text)}</p></li>')
    return "\n".join(rows)


def ways_list():
    return "\n".join(f'      <li><span class="ways__n" aria-hidden="true">{n}</span><h3>{esc(t)}</h3><p>{esc(d)}</p></li>'
                     for n, (t, d) in enumerate(WAYS, 1))


def titled_list(items, tag="div"):
    return "\n".join(f'      <{tag}><h3>{esc(t)}</h3><p>{esc(d)}</p></{tag}>' for t, d in items)


def plain_list(items):
    return "".join(f"<li>{esc(i)}</li>" for i in items)


def pilot_href():
    from urllib.parse import quote

    if LINKS["contact"]:
        return esc(f"mailto:{LINKS['contact']}?subject={quote(PILOT_SUBJECT)}")
    return esc(LINKS["new_issue"])


def pilot_steps():
    return "\n".join(f'      <li><span class="ways__n" aria-hidden="true">{n}</span><h3>{esc(t)}</h3><p>{esc(d)}</p></li>'
                     for n, (t, d) in enumerate(PILOT_STEPS, 1))


def cost_rows():
    return "\n".join(f'        <tr><th scope="row">{esc(c)}</th><td>{esc(a)}</td><td>{esc(b)}</td></tr>'
                     for c, a, b in COSTS)


def involve_list():
    return cards(INVOLVE, ["building", "map", "code", "layers", "server"])


def test_site_cta(cls="button"):
    if LINKS["test_site"]:
        return f'<a class="{cls}" href="{esc(LINKS["test_site"])}">Try the test site</a>'
    return f'<a class="{cls}" href="#resources">Training and manuals</a>'


def contact_line():
    if LINKS["contact"]:
        e = esc(LINKS["contact"])
        return (f'<p>Email <a class="copy" href="mailto:{e}">{e}</a> with questions, ideas or offers of help, '
                f'or raise an issue on GitHub. Councils interested in becoming a pilot council, and suppliers interested in hosting PHAEMA, are '
                f'especially welcome.</p>')
    return '<p>The quickest way to reach the project is to raise an issue on GitHub: questions, ideas and offers of help are all welcome there.</p>'


BODY = r'''<div class="top"><div class="wrap top__inner">
  <a class="brand" href="#about" aria-label="PHAEMA home"><span class="brand__mark" aria-hidden="true"></span>PHAEMA</a>
  <button class="menu" type="button" aria-expanded="false" aria-controls="site-nav" hidden>Menu</button>
  <nav aria-label="Sections" id="site-nav"><ul class="nav">
    <li><a href="#about">About</a></li>
    <li><a href="#councils">For councils</a></li>
    <li><a href="#capabilities">What it does</a></li>
    <li><a href="#security">Security</a></li>
    <li><a href="#open-source">Why open source</a></li>
    <li><a href="tour.html">Tour</a></li>
    <li><a href="#roadmap">Roadmap</a></li>
    <li><a href="#resources">Resources</a></li>
    <li class="nav__cta"><a href="#take-part">Take part</a></li>
  </ul></nav>
</div></div>

<main id="main">
<section class="view view--home" id="about" aria-labelledby="h-about">
  <div class="hero-band">
    <svg class="plot" aria-hidden="true" focusable="false" viewBox="0 0 1440 640" preserveAspectRatio="xMidYMid slice"><g fill="none" stroke-width="1.5">
      <path d="M760 40 L1010 20 L1060 210 L820 250 Z"/><path d="M1010 20 L1300 60 L1290 230 L1060 210"/>
      <path d="M820 250 L1060 210 L1090 420 L850 460 Z"/><path d="M1060 210 L1290 230 L1340 400 L1090 420"/>
      <path d="M850 460 L1090 420 L1120 620 L880 640"/><path d="M1090 420 L1340 400 L1420 600 L1120 620"/>
      <path d="M1300 60 L1440 40 M1290 230 L1440 220 M1340 400 L1440 390" stroke-dasharray="6 6"/></g></svg>
    <div class="wrap hero">
      <div class="hero__text">
        <p class="status-line"><span class="pill">Beta 1.0 · looking for a pilot council</span> Open source, for councils in England and Wales</p>
        <h1 id="h-about">One open system for council estates.</h1>
        <p class="lede">Terrier, leases, casework, compliance and valuations in one place, built around the property and the lease. Designed by a chartered surveyor, with no software licence fee.</p>
        <p class="beta-note"><strong>Beta:</strong> built and ready for councils to test with their own staff and data. An independent penetration test and accessibility audit come before live use.</p>
        <div class="cta">
          <a class="button" href="__PILOT__">Become a pilot council</a>
          __TEST_CTA__
          <a class="textlink" href="overview.html">Five-minute overview <span aria-hidden="true">→</span></a>
        </div>
      </div>
      <figure class="browser">
        <div class="browser__frame">
          <div class="browser__bar" aria-hidden="true"><span></span><span></span><span></span><span class="browser__url">demo.phaema.co.uk</span></div>
          <img src="img/my-work.jpg" width="1920" height="1200" alt="PHAEMA's My work dashboard for a surveyor: items that need attention, upcoming events, open cases and the properties they manage.">
        </div>
        <figcaption>My work: one surveyor's overdue items, the next 90 days, cases and properties. Fictional demonstration data.</figcaption>
      </figure>
    </div>
  </div>

  <div class="navy-band"><ul class="wrap numbers" aria-label="PHAEMA in numbers">
    <li><span class="num">16</span><span>modules built and documented</span></li>
    <li><span class="num">1,000+</span><span>automated tests on every change (December 2026)</span></li>
    <li><span class="num">6</span><span>e-learning courses: surveyors, finance, maintenance, energy, administrators and viewers</span></li>
    <li><span class="num num--go">£0</span><span>licence fee, now or later</span></li>
  </ul></div>

  <div class="wrap section">
    <p class="eyebrow">See it in action</p>
    <h2>Built for the way estates teams actually work.</h2>
    <div class="feature">
      <div class="feature__text">
        <h3>Every property, on the map and on the record</h3>
        <p>Sites, blocks and units with Land Registry boundaries, UPRNs, photos, floor plans and the full history of what happened to each one.</p>
        <p><a class="strong" href="tour.html#register">See the property register in the tour</a></p>
      </div>
      <div class="shot"><img src="img/property.jpg" width="1920" height="1200" loading="lazy" alt="A property record for Northfield Business Park with a photo and a location map of its units."></div>
    </div>
    <div class="feature feature--flip">
      <div class="feature__text">
        <h3>No missed break dates or rent reviews</h3>
        <p>Every lease carries its key dates, each assigned to a named surveyor, with reminders well before notice deadlines and a case opened when work starts.</p>
        <p><a class="strong" href="tour.html#leases">See leases and key dates in the tour</a></p>
      </div>
      <div class="shot"><img src="img/leases-2.jpg" width="1920" height="1200" loading="lazy" alt="A lease record listing the break notice, rent review, break and expiry dates, each assigned to a surveyor."></div>
    </div>
    <div class="feature">
      <div class="feature__text">
        <h3>Tenants help themselves</h3>
        <p>An optional portal where tenants see what they owe, pay through the council's own payment page, download demands and report repairs, so fewer calls reach the estates team.</p>
        <p><a class="strong" href="tour.html#portal">See the tenant portal in the tour</a></p>
      </div>
      <div class="shot"><img src="img/tour-portal.jpg" width="1920" height="1200" loading="lazy" alt="The tenant portal showing a tenant's balance, the amount overdue, the next step and a button to pay."></div>
    </div>
    <div class="feature feature--flip">
      <div class="feature__text">
        <h3>Decide what the estate needs, before it is urgent</h3>
        <p>The same records that run the day-to-day work show senior managers the whole estate: vacancy, lease events and income over the next five years, the maintenance backlog, compliance, and which properties to keep, invest in or release, with the council's asset strategy and an annual health check.</p>
        <p><a class="strong" href="tour.html#pipeline">See the five-year pipeline in the tour</a></p>
      </div>
      <div class="shot"><img src="img/pipeline.jpg" width="1920" height="1200" loading="lazy" alt="The property events pipeline: lease events and rent received for each of the next five financial years, with overdue items first."></div>
    </div>
    <div class="panel panel--link">
      <div>
        <h3>Merging councils</h3>
        <p>Local government reorganisation means bringing two or more estates' records together. PHAEMA can be piloted in the shadow year, giving the new council the chance to bring its predecessors' records into one system it owns as their existing contracts end. No licences to inherit, and trial runs and control totals for every import.</p>
      </div>
      <div class="cta"><a class="button button--quiet" href="__LGR_URL__">PHAEMA and reorganisation</a></div>
    </div>
    <div class="panel panel--link">
      <div>
        <h3>A corporate landlord model</h3>
        <p>When a council holds its buildings centrally, services become occupiers. In PHAEMA each department sees its own buildings, keeps headcount and use figures up to date, reports repairs and asks for space, and the estates team sees what property costs each service. The finance system still holds budgets and recharges.</p>
      </div>
      <div class="cta"><a class="button button--quiet" href="__CORPORATE_URL__">PHAEMA and the corporate landlord model</a></div>
    </div>
  </div>

  <div class="tint-band"><div class="wrap section">
    <h2>Sixteen modules, one record of the estate</h2>
    <p class="lede">Switch on what you need. Rents and service charges are optional; the council's finance system keeps the general ledger.</p>
    <div class="families">
      <div class="family family--property">
        <svg aria-hidden="true" focusable="false" width="36" height="36" viewBox="0 0 24 24"><path d="M12 21s-7-6.2-7-11.5A7 7 0 0 1 19 9.5C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/></svg>
        <h3>Property</h3><p>Terrier and map · sites, blocks and floor plans · documents · space and occupation costs</p>
      </div>
      <div class="family family--leases">
        <svg aria-hidden="true" focusable="false" width="36" height="36" viewBox="0 0 24 24"><path d="M7 3h7l5 5v13H7z"/><path d="M14 3v5h5M10 13h6M10 17h6"/></svg>
        <h3>Leases and income</h3><p>Leases and key dates · rents and service charges · credit control · tenant portal</p>
      </div>
      <div class="family family--buildings">
        <svg aria-hidden="true" focusable="false" width="36" height="36" viewBox="0 0 24 24"><path d="M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6z"/><path d="M9 12l2 2 4-4"/></svg>
        <h3>Buildings</h3><p>Repairs and planned maintenance · condition surveys · contractor portal · compliance and Golden Thread · energy and carbon</p>
      </div>
      <div class="family family--strategy">
        <svg aria-hidden="true" focusable="false" width="36" height="36" viewBox="0 0 24 24"><path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/></svg>
        <h3>Strategy and value</h3><p>Cases and projects · asset valuation · estate strategy and the Asset Challenge · reports</p>
      </div>
    </div>
    <p><a class="strong" href="#capabilities">See everything PHAEMA does</a></p>
  </div></div>

  <div class="wrap section">
    <div class="founder">
      <img src="img/stuart.jpg" width="320" height="320" alt="Stuart Planner">
      <div>
        <p class="eyebrow">Designed by a chartered surveyor</p>
        <blockquote><p>“I wanted to develop a system surveyors actually wanted to use to help them day to day.”</p></blockquote>
        <p class="founder__name">Stuart Planner MRICS · Founder, PHAEMA</p>
      </div>
    </div>
  </div>

  <div class="wrap section section--tight">
    <h2>Safe to adopt</h2>
    <div class="four">
      <div><h3>Free to use</h3><p>No licence fee, ever. Councils pay only for hosting and any support they choose, and can run it themselves or have any supplier host it.</p></div>
      <div><h3>Your data, your servers</h3><p>Hosted by the council or a UK or EU supplier. Open code, open standards and exports in open formats: no proprietary lock-in, and your data and code stay yours.</p></div>
      <div><h3>Designed for accessibility</h3><p>Built on the GOV.UK Design System and aiming for WCAG 2.2 AA, with dark, high-contrast and large-text settings. An independent audit comes before live use. A Welsh (Cymraeg) interface is in draft, awaiting review by a qualified translator.</p></div>
      <div><h3>Secure by design</h3><p>Two-step sign-in, optional single sign-on, access by role and area, and a log of every change. <a href="#security">What is done, and what comes before live use</a>.</p></div>
    </div>
  </div>

  <div class="sheet-band"><div class="wrap section">
    <h2>Where the project is</h2>
    <ol class="steps">
      <li class="step step--done"><span class="step__when">Done</span><span class="step__what">Built</span><p>All sixteen modules, a contractor portal, condition surveys, GIS map layers, manuals, e-learning and a public test site.</p></li>
      <li class="step step--now"><span class="step__when">Now</span><span class="step__what">Beta</span><p>Finding pilot councils, a pilot of the tenant portal, and preparing for an independent penetration test and accessibility audit.</p></li>
      <li class="step"><span class="step__when">Next</span><span class="step__what">Connectors</span><p>Council mailboxes, Ordnance Survey, GOV.UK Notify texts and letters, Teams and SharePoint.</p></li>
      <li class="step"><span class="step__when">Later</span><span class="step__what">Wider reach</span><p>Full Golden Thread information management, and finance, legal and CRM connectors.</p></li>
    </ol>
    <p><a class="strong" href="#roadmap">See the roadmap</a></p>
  </div></div>
</section>

<section class="view view--page" id="councils" aria-labelledby="h-councils">
  <div class="page-head page-head--split">
    <svg class="plot" aria-hidden="true" focusable="false" viewBox="0 0 1440 400" preserveAspectRatio="xMidYMid slice"><g fill="none" stroke-width="1.5"><path d="M900 30 L1120 10 L1160 180 L940 210 Z"/><path d="M1120 10 L1380 50 L1370 200 L1160 180"/><path d="M940 210 L1160 180 L1190 380 L960 400"/><path d="M1160 180 L1370 200 L1420 380 L1190 380"/><path d="M1380 50 L1440 45 M1370 200 L1440 195" stroke-dasharray="6 6"/></g></svg>
    <div class="wrap page-head__inner">
      <div>
        <p class="eyebrow">For councils</p>
        <h2 class="page-title" id="h-councils">PHAEMA for councils</h2>
        <p class="lede">Estates teams often work across several systems and a lot of spreadsheets, each bought, supported and kept up to date separately. PHAEMA puts the estate in one place, with no licence fee, so the money goes on hosting, support and improvements that every council shares.</p>
      </div>
      <figure class="browser">
        <div class="browser__frame">
          <div class="browser__bar" aria-hidden="true"><span></span><span></span><span></span><span class="browser__url">demo.phaema.co.uk</span></div>
          <img src="img/estate.jpg" width="1920" height="1200" loading="lazy" alt="The whole estate dashboard with vacancy, rent roll and lease event figures.">
        </div>
        <figcaption>The whole estate at a glance. Fictional demonstration data.</figcaption>
      </figure>
    </div>
  </div>
  <div class="wrap section">
    <h2>What it brings together</h2>
    <div class="cards">
__BRINGS__
    </div>
  </div>
  <div class="tint-band"><div class="wrap section">
    <h2>Who it is for</h2>
    <div class="four who">
__WHO_FOR__
    </div>
    <div class="panel panel--link">
      <div>
        <h3>Merging with other councils?</h3>
        <p>See when PHAEMA fits in before and after vesting day, how to bring two estates' records together or divide one, and ready answers for the contract baseline and the Cyber Assessment Framework.</p>
      </div>
      <div class="cta"><a class="button button--quiet" href="__LGR_URL__">PHAEMA and reorganisation</a></div>
    </div>
    <div class="panel panel--link">
      <div>
        <h3>Running a corporate landlord model?</h3>
        <p>PHAEMA treats each department as an occupier of the council's buildings: one estate record, who occupies what, departments' own view with requests that open a case, and each service's share of running costs. See each part of the model, nine set-up steps and what stays in other systems.</p>
      </div>
      <div class="cta"><a class="button button--quiet" href="__CORPORATE_URL__">PHAEMA and the corporate landlord model</a></div>
    </div>
  </div></div>
  <div class="wrap section">
    <h2>Ways to use PHAEMA</h2>
    <ol class="ways">
__WAYS__
    </ol>
    <div class="panel panel--go">
      <div>
        <h3>What it costs</h3>
        <p>No software licence fee, now or later. Hosting, the staff time to bring records across and train people, and any support the council buys still cost money: see <a href="#councils-costs">what adoption costs</a>.</p>
      </div>
      <div class="cta">
        <a class="button" href="__PILOT__">Become a pilot council</a>
        <a class="button button--quiet" href="#security">Read about security</a>
      </div>
    </div>
  </div>
  <div class="tint-band" id="councils-pilot"><div class="wrap section">
    <h2>What a pilot involves</h2>
    <p class="lede">A pilot lets a council try PHAEMA on a copy of its own records, with its own staff, before deciding anything. How long it runs is agreed with each council.</p>
    <ol class="pilot-steps">
__PILOT_STEPS__
    </ol>
    <div class="split split--panels">
      <div class="panel panel--go"><div><h3>What the project offers</h3><ul class="ticks">__PILOT_OFFER__</ul></div></div>
      <div class="panel panel--link"><div><h3>What the council provides</h3><ul class="ticks">__PILOT_COUNCIL__</ul></div></div>
    </div>
    <h3 class="subhead">What the council has at the end</h3>
    <ul class="ticks ticks--cols">__PILOT_RESULTS__</ul>
    <p class="cta"><a class="button" href="__PILOT__">Talk about a pilot</a></p>
  </div></div>
  <div class="wrap section" id="councils-costs">
    <h2>What adoption costs</h2>
    <p class="lede">There is no licence fee, but adopting any system takes money and time. These are the costs to plan for; what they come to depends on the size of the estate and the state of the records.</p>
    <div class="table-wrap" tabindex="0"><table class="costs">
      <thead><tr><th scope="col">Cost</th><th scope="col">Run it yourselves</th><th scope="col">A supplier hosts it</th></tr></thead>
      <tbody>
__COSTS__
      </tbody>
    </table></div>
  </div>
  <div class="wrap section" id="councils-support">
    <h2>Who supports what</h2>
    <p class="lede">Open source separates looking after the code from running it. The responsibility matrix in the procurement pack sets out each task in detail.</p>
    <div class="who">
__SUPPORT__
    </div>
    <p class="links">__MATRIX_LINK__ · __GOVERNANCE_LINK__ · __SECURITY_LINK__</p>
  </div>
  <div class="tint-band" id="councils-systems"><div class="wrap section">
    <h2>Working with the council's other systems</h2>
    <p class="lede">PHAEMA runs alongside the systems a council already has. The finance system keeps the general ledger, and the optional modules can be left switched off where another system does the job.</p>
    <div class="split split--panels">
      <div class="panel panel--go"><div><h3>Available now</h3><ul class="ticks">__SYSTEMS_NOW__</ul></div></div>
      <div class="panel panel--amber"><div><h3>Planned</h3><ul class="ticks">__SYSTEMS_PLANNED__</ul></div></div>
    </div>
  </div></div>
  </div>
</section>

<section class="view view--page" id="capabilities" aria-labelledby="h-capabilities">
  <div class="page-head">
    <svg class="plot" aria-hidden="true" focusable="false" viewBox="0 0 1440 400" preserveAspectRatio="xMidYMid slice"><g fill="none" stroke-width="1.5"><path d="M900 30 L1120 10 L1160 180 L940 210 Z"/><path d="M1120 10 L1380 50 L1370 200 L1160 180"/><path d="M940 210 L1160 180 L1190 380 L960 400"/><path d="M1160 180 L1370 200 L1420 380 L1190 380"/><path d="M1380 50 L1440 45 M1370 200 L1440 195" stroke-dasharray="6 6"/></g></svg>
    <div class="wrap page-head__inner">
      <div>
        <p class="eyebrow">What it does</p>
        <h2 class="page-title" id="h-capabilities">What PHAEMA does</h2>
        <p class="lede">Sixteen modules around one record of the estate. The optional modules (rents, service charges, maintenance, compliance, valuation, space and costing, and energy and carbon) can each be switched on when a council is ready, or left to the systems it already has.</p>
      </div>
    </div>
  </div>
  <div class="wrap section">
    <p class="eyebrow">New in December 2026</p>
    <h2>Energy, and easier everyday work</h2>
    <div class="feature">
      <div class="feature__text">
        <h3>Energy and carbon</h3>
        <p>Record each building's meters and use, and PHAEMA works out its emissions with the government's yearly factors. See progress against the council's targets, which works saved energy, and any letting that falls below the minimum energy efficiency standard. Exports help with the Welsh net zero return and the LGA's tool.</p>
      </div>
      <div class="shot"><img src="img/energy.jpg" width="1280" height="800" loading="lazy" alt="The energy and carbon page for a year: tonnes of carbon for scopes 1, 2 and 3 and the energy used by the council's buildings."></div>
    </div>
    <div class="feature feature--flip">
      <div class="feature__text">
        <h3>Add a letting on one page</h3>
        <p>The tenant, the term, the rent and who repairs, insures and pays for what, with a copy of the agreement. PHAEMA adds the key dates to the calendar. One search box finds any property, tenant or case.</p>
      </div>
      <div class="shot"><img src="img/new-letting.jpg" width="1280" height="800" loading="lazy" alt="Part of the Add a letting page: who repairs and decorates what, the schedule of condition, insurance and service charge."></div>
    </div>
    <h2>Buildings, contractors and moving in</h2>
    <div class="feature">
      <div class="feature__text">
        <h3>Condition surveys and the backlog</h3>
        <p>Record what each building needs, with condition grades, priorities, years and costs. The work found builds a costed maintenance backlog by priority and element, and any item can become a job in one step.</p>
      </div>
      <div class="shot"><img src="img/condition-survey.jpg" width="1920" height="1200" loading="lazy" alt="A full condition survey of a leisure centre, with the surveyor, overall condition C and the work found by element, priority, year and cost."></div>
    </div>
    <div class="feature feature--flip">
      <div class="feature__text">
        <h3>A portal for contractors</h3>
        <p>If the council wants it, contractors sign in with a code by email and see only their own works orders. They accept the job, give a date to attend, read the site hazards, add photos and certificates and report completion, and the council officer is told.</p>
      </div>
      <div class="shot"><img src="img/contractor-portal.jpg" width="1920" height="1200" loading="lazy" alt="A works order in the contractor portal: the address, priority, target date, order value, council officer and the hazards to read before visiting."></div>
    </div>
    <div class="feature">
      <div class="feature__text">
        <h3>Bringing records across</h3>
        <p>Records from the old system go in through a trial run first. PHAEMA checks every row, compares control totals with the old system's figures, keeps a report of exceptions, and asks a second administrator to sign off the real import.</p>
      </div>
      <div class="shot"><img src="img/migration-run.jpg" width="1920" height="1200" loading="lazy" alt="A trial import of leases with the records it would add and control totals for rows and annual rent that match the old system."></div>
    </div>
    <div class="panel panel--link gis">
      <div>
        <h3>Map layers for your GIS</h3>
        <p>Properties and sites are published as map layers for QGIS, ArcGIS and other GIS, using the open OGC API - Features standard, in British National Grid or longitude and latitude. Each GIS connects with its own read-only API token.</p>
      </div>
      <pre class="scroll" tabindex="0"><code>https://your-phaema.example.gov.uk/api/ogc/</code></pre>
    </div>
  </div>
  <div class="tint-band"><div class="wrap section">
    <h2>Every module</h2>
__CAPABILITIES__
  </div></div>
  <div class="wrap section">
    <h2>A closer look</h2>
    <div class="shots">
      <figure><div class="shot"><img src="img/project.jpg" width="1920" height="1200" loading="lazy" alt="A development project at its business case phase, showing the five phases, project details and a map."></div><figcaption>A development project at its business case gateway.</figcaption></figure>
      <figure><div class="shot"><img src="img/case.jpg" width="1920" height="1200" loading="lazy" alt="A licence for alterations case at the assessing stage, with key dates, target date and linked agreement."></div><figcaption>A consent case with its statutory target date.</figcaption></figure>
      <figure><div class="shot"><img src="img/compliance.jpg" width="1920" height="1200" loading="lazy" alt="The compliance overview listing certificates by status, with expired and missing certificates first."></div><figcaption>Compliance across every building.</figcaption></figure>
      <figure><div class="shot"><img src="img/backlog.jpg" width="1920" height="1200" loading="lazy" alt="Backlog maintenance across the estate: the total, and the backlog by priority and by building element."></div><figcaption>The maintenance backlog by priority and element.</figcaption></figure>
    </div>
    <p class="fine">Screenshots show fictional demonstration data.</p>
  </div>
</section>

<section class="view view--page" id="security" aria-labelledby="h-security">
  <div class="page-head page-head--split">
    <svg class="plot" aria-hidden="true" focusable="false" viewBox="0 0 1440 400" preserveAspectRatio="xMidYMid slice"><g fill="none" stroke-width="1.5"><path d="M900 30 L1120 10 L1160 180 L940 210 Z"/><path d="M1120 10 L1380 50 L1370 200 L1160 180"/><path d="M940 210 L1160 180 L1190 380 L960 400"/><path d="M1160 180 L1370 200 L1420 380 L1190 380"/><path d="M1380 50 L1440 45 M1370 200 L1440 195" stroke-dasharray="6 6"/></g></svg>
    <div class="wrap page-head__inner">
      <div>
        <p class="eyebrow">Security and assurance</p>
        <h2 class="page-title" id="h-security">Security and assurance</h2>
        <p class="lede">What protects PHAEMA today, what will be done before councils use it for live work, and how a council can check it for itself.</p>
      </div>
      <figure class="browser">
        <div class="browser__frame">
          <div class="browser__bar" aria-hidden="true"><span></span><span></span><span></span><span class="browser__url">demo.phaema.co.uk</span></div>
          <img src="img/tour-two-step.jpg" width="1280" height="800" loading="lazy" alt="Setting up two-step sign-in with an authenticator app.">
        </div>
        <figcaption>Two-step sign-in, required for administrators. Fictional demonstration data.</figcaption>
      </figure>
    </div>
  </div>
  <div class="wrap section">
    <h2>In place now</h2>
    <div class="cards">
__SECURE_NOW__
    </div>
    <div class="split split--panels">
      <div class="panel panel--amber">
        <div>
          <h3>Before live use</h3>
          <ul class="ticks">__BEFORE_LIVE__</ul>
        </div>
      </div>
      <div class="panel panel--go">
        <div>
          <h3>Check it yourself</h3>
          <p>Councils and their suppliers are welcome to review the code or test their own installation. Please report security problems privately to __EMAIL_LINK__.</p>
          <p class="links">__SECURITY_LINK__ · __TECH_LINK__ · __PROCUREMENT_LINK__</p>
        </div>
      </div>
    </div>
  </div>
</section>

<section class="view view--page" id="open-source" aria-labelledby="h-open-source">
  <div class="page-head">
    <svg class="plot" aria-hidden="true" focusable="false" viewBox="0 0 1440 400" preserveAspectRatio="xMidYMid slice"><g fill="none" stroke-width="1.5"><path d="M900 30 L1120 10 L1160 180 L940 210 Z"/><path d="M1120 10 L1380 50 L1370 200 L1160 180"/><path d="M940 210 L1160 180 L1190 380 L960 400"/><path d="M1160 180 L1370 200 L1420 380 L1190 380"/><path d="M1380 50 L1440 45 M1370 200 L1440 195" stroke-dasharray="6 6"/></g></svg>
    <div class="wrap page-head__inner">
      <div>
        <p class="eyebrow">Why open source</p>
        <h2 class="page-title" id="h-open-source">No licence fees, shared development</h2>
        <p class="lede">Councils already pay, separately, for estates systems that do much the same job. With open source there is no licence fee, improvements one council pays for reach every council, and each council keeps the code and its data. Hosting, support and the time to adopt it still cost money: see <a href="#councils-costs">what adoption costs</a>.</p>
      </div>
    </div>
  </div>
  <div class="wrap section">
    <div class="cards">
__OPEN_SOURCE__
    </div>
  </div>
  <div class="navy-band"><div class="wrap section licence">
    <h2>The licence</h2>
    <p class="lede">PHAEMA is licensed under the GNU Affero General Public License v3.0. Anyone may use, study, change and share it. Anyone who runs a changed version as an online service must publish their changes under the same licence, which keeps every improvement available to all councils.</p>
    <p class="links">__LICENCE_LINK__ · __LICENSING_LINK__</p>
  </div></div>
</section>

<section class="view view--page" id="roadmap" aria-labelledby="h-roadmap">
  <div class="page-head">
    <svg class="plot" aria-hidden="true" focusable="false" viewBox="0 0 1440 400" preserveAspectRatio="xMidYMid slice"><g fill="none" stroke-width="1.5"><path d="M900 30 L1120 10 L1160 180 L940 210 Z"/><path d="M1120 10 L1380 50 L1370 200 L1160 180"/><path d="M940 210 L1160 180 L1190 380 L960 400"/><path d="M1160 180 L1370 200 L1420 380 L1190 380"/><path d="M1380 50 L1440 45 M1370 200 L1440 195" stroke-dasharray="6 6"/></g></svg>
    <div class="wrap page-head__inner">
      <div>
        <p class="eyebrow">Roadmap</p>
        <h2 class="page-title" id="h-roadmap">Roadmap</h2>
        <p class="lede">What is built, what is being tested now, and what comes next. Councils taking part help decide the order.</p>
      </div>
    </div>
  </div>
  <div class="wrap section">
    <div class="stages">
__ROADMAP__
    </div>
    <p>Connectors will be one optional module, off by default and built on open standards, so the same connector works with Microsoft 365 or with open-source alternatives such as Nextcloud, Matrix and Keycloak.</p>
    <p class="links">__ROADMAP_LINK__ · __INTEGRATIONS_LINK__</p>
  </div>
</section>

<section class="view view--page" id="resources" aria-labelledby="h-resources">
  <div class="page-head">
    <svg class="plot" aria-hidden="true" focusable="false" viewBox="0 0 1440 400" preserveAspectRatio="xMidYMid slice"><g fill="none" stroke-width="1.5"><path d="M900 30 L1120 10 L1160 180 L940 210 Z"/><path d="M1120 10 L1380 50 L1370 200 L1160 180"/><path d="M940 210 L1160 180 L1190 380 L960 400"/><path d="M1160 180 L1370 200 L1420 380 L1190 380"/><path d="M1380 50 L1440 45 M1370 200 L1440 195" stroke-dasharray="6 6"/></g></svg>
    <div class="wrap page-head__inner">
      <div>
        <p class="eyebrow">Resources</p>
        <h2 class="page-title" id="h-resources">Resources</h2>
        <p class="lede">Everything you need to try PHAEMA, learn it, test it or run it.</p>
      </div>
    </div>
  </div>
  <div class="wrap section">
    <ul class="cards resources">
__RESOURCES__
    </ul>
    <div class="panel panel--ink run">
      <div>
        <h3>Run it on your own computer</h3>
        <p>You need Docker (or Colima on a Mac) and Git. Mac users can follow the __MAC_LINK__.</p>
      </div>
      <pre class="scroll" tabindex="0"><code>git clone https://github.com/phaema/phaema-app.git
cd phaema-app
./phaema.sh start
./phaema.sh admin        # create your sign-in</code></pre>
    </div>
  </div>
</section>

<section class="view view--page" id="take-part" aria-labelledby="h-take-part">
  <div class="page-head">
    <svg class="plot" aria-hidden="true" focusable="false" viewBox="0 0 1440 400" preserveAspectRatio="xMidYMid slice"><g fill="none" stroke-width="1.5"><path d="M900 30 L1120 10 L1160 180 L940 210 Z"/><path d="M1120 10 L1380 50 L1370 200 L1160 180"/><path d="M940 210 L1160 180 L1190 380 L960 400"/><path d="M1160 180 L1370 200 L1420 380 L1190 380"/><path d="M1380 50 L1440 45 M1370 200 L1440 195" stroke-dasharray="6 6"/></g></svg>
    <div class="wrap page-head__inner">
      <div>
        <p class="eyebrow">Take part</p>
        <h2 class="page-title" id="h-take-part">Take part</h2>
        <p class="lede">PHAEMA is built by a chartered surveyor with a very small team. Every tester, reviewer and contributor makes it better for every council.</p>
      </div>
    </div>
  </div>
  <div class="wrap section">
    <div class="cards">
__INVOLVE__
    </div>
  </div>
  <div class="navy-band"><div class="wrap section touch">
    <h2>Get in touch</h2>
    __CONTACT__
    <div class="cta">
      <a class="button button--onnavy" href="__NEW_ISSUE__">Raise an issue</a>
      <a class="button button--quiet-onnavy" href="__CONTRIBUTING__">How to contribute</a>
    </div>
  </div></div>
</section>
</main>

<aside class="navy-band pilot-band" aria-labelledby="h-pilot"><div class="wrap pilot">
  <div>
    <h2 id="h-pilot">Help shape PHAEMA as a pilot council</h2>
    <p>Run the test programme with your own staff and data, decide which connectors come first, and get help setting up and bringing records across. <a href="#councils-pilot">What a pilot involves</a>.</p>
  </div>
  <div class="cta">
    <a class="button button--onnavy" href="__PILOT__">Become a pilot council</a>
    __TEST_CTA_NAVY__
  </div>
</div></aside>

<footer class="foot"><div class="wrap">
  <div class="foot__cols">
    <div>
      <p class="foot__brand"><span class="brand__mark" aria-hidden="true"></span>PHAEMA</p>
      <p>Property Holding and Estate Management Application. In beta and not yet ready for live estate management. Updated __ASOF__.</p>
    </div>
    <div><h2>Project</h2><ul><li><a href="#councils">For councils</a></li><li><a href="#capabilities">What it does</a></li><li><a href="#security">Security</a></li><li><a href="#roadmap">Roadmap</a></li><li><a href="#take-part">Take part</a></li></ul></div>
    <div><h2>Use it</h2><ul><li>__FOOT_TEST__</li><li><a href="overview.html">Five-minute overview</a></li><li><a href="tour.html">Tour</a></li><li>__FOOT_TRAINING__</li><li>__FOOT_MANUAL__</li><li>__FOOT_REPO__</li></ul></div>
    <div><h2>Contact</h2><ul><li>__FOOT_EMAIL__</li><li>__FOOT_LICENCE__</li></ul></div>
  </div>
  <p class="foot__fine">PHAEMA is free software under the GNU Affero General Public License v3.0. Screenshots show fictional demonstration data.</p>
</div></footer>

<script>
(function () {
  var views = Array.prototype.slice.call(document.querySelectorAll('.view'));
  var links = Array.prototype.slice.call(document.querySelectorAll('.nav a'));
  function show() {
    var id = (location.hash || '#about').slice(1);
    var el = document.getElementById(id), target = null;
    if (el && !el.classList.contains('view') && el.closest('.view')) { target = el; el = el.closest('.view'); id = el.id; }
    if (!el || !el.classList.contains('view')) id = 'about';
    views.forEach(function (v) { v.hidden = v.id !== id; });
    return target;
    links.forEach(function (a) { if (a.getAttribute('href') === '#' + id) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
    var band = document.querySelector('.pilot-band');
    if (band) band.hidden = id === 'take-part';
  }
  var menu = document.querySelector('.menu');
  var nav = document.getElementById('site-nav');
  if (menu && nav) {
    menu.hidden = false;
    document.documentElement.classList.add('has-menu');
    menu.addEventListener('click', function () {
      var open = menu.getAttribute('aria-expanded') !== 'true';
      menu.setAttribute('aria-expanded', String(open));
      nav.classList.toggle('is-open', open);
    });
    links.forEach(function (a) { a.addEventListener('click', function () {
      menu.setAttribute('aria-expanded', 'false'); nav.classList.remove('is-open'); }); });
  }
  function go() { var t = show(); if (t) t.scrollIntoView(); else window.scrollTo(0, 0); }
  window.addEventListener('hashchange', go);
  go();
})();
</script>
'''

STYLE = r'''<title>PHAEMA</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="fonts/fonts.css">
<style>
/* Layout: an estates "terrier" page in the PHAEMA house style (see claude/design-website-home-page.md):
   navy bands, one green action colour, screenshots in browser frames. Red is kept for the logo mark only. */
:root {
  --paper: #f6f8f7; --sheet: #ffffff; --ink: #13233a; --muted: #4a5864; --line: #cfd6d8;
  --edge: #c1272d; --survey: #2c6a3e; --link: #1b5c89; --tint: #e8efec; --focus: #ffdd00; --on-survey: #ffffff;
  --amber: #8a5a00;
  --navy: #13233a; --on-navy: #f6f8f7; --on-navy-muted: #cfd6d8; --go-navy: #7fc78f;
  --display: "Bricolage Grotesque", "Arial Narrow", Arial, sans-serif;
  --body: "Atkinson Hyperlegible", Verdana, Arial, sans-serif;
  --mono: ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace;
}
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {
  --paper: #0e151d; --sheet: #15202b; --ink: #e6ecef; --muted: #a9b5be; --line: #2d3b48;
  --edge: #ff6f69; --survey: #7fc78f; --link: #86bfe9; --tint: #1a2732; --on-survey: #0e151d; --amber: #f2c46d; --navy: #0a1018; color-scheme: dark; } }
:root[data-theme="dark"] {
  --paper: #0e151d; --sheet: #15202b; --ink: #e6ecef; --muted: #a9b5be; --line: #2d3b48;
  --edge: #ff6f69; --survey: #7fc78f; --link: #86bfe9; --tint: #1a2732; --on-survey: #0e151d; --amber: #f2c46d; --navy: #0a1018; color-scheme: dark; }
* { box-sizing: border-box; }
body { margin: 0; background: var(--paper); color: var(--ink); font: 1.0625rem/1.6 var(--body); }
.wrap { max-width: 1140px; margin: 0 auto; padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); }
a { color: var(--link); text-underline-offset: .15em; }
a:hover { text-decoration-thickness: 3px; }
a:focus-visible, button:focus-visible, .scroll:focus-visible {
  outline: 3px solid var(--focus); outline-offset: 0; background-color: var(--focus); color: #0b0c0c; box-shadow: 0 4px 0 #0b0c0c; }
.scroll:focus-visible { background: none; box-shadow: none; }
h1, h2, h3 { font-family: var(--display); line-height: 1.1; text-wrap: balance; margin: 0 0 .5em; font-weight: 800; }
h1 { font-size: clamp(2.3rem, 5.2vw, 4rem); letter-spacing: -.02em; }
h2 { font-size: clamp(1.75rem, 3.4vw, 2.5rem); letter-spacing: -.01em; }
h3 { font-size: 1.3rem; font-weight: 600; }
p { margin: 0 0 1em; max-width: 68ch; }
.skip { position: absolute; left: -9999px; top: 0; z-index: 20; }
.skip:focus { left: 16px; top: 8px; background: var(--focus); color: #0b0c0c; padding: 8px 12px; }

.top { background: var(--navy); color: var(--on-navy); position: sticky; top: env(safe-area-inset-top, 0px); z-index: 5; }
body::before { content: ""; position: fixed; inset: 0 0 auto; height: env(safe-area-inset-top, 0px); z-index: 10; background: var(--navy); }
.top__inner { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 28px; padding-block: 12px; }
#site-nav { flex: 1; }
.nav__cta { margin-left: auto; }
.brand { color: var(--on-navy); text-decoration: none; font-family: var(--display); font-weight: 800; font-size: 1.35rem; letter-spacing: .14em; display: inline-flex; align-items: center; gap: 10px; }
.brand__mark { width: 18px; height: 14px; border: 2.5px solid var(--edge); display: inline-block; }
.nav { list-style: none; display: flex; flex-wrap: wrap; gap: 4px 20px; margin: 0; padding: 0; }
.nav { align-items: center; }
.nav a { color: var(--on-navy-muted); font-weight: 700; font-size: .97rem; text-decoration: none; }
.nav a:hover { color: var(--on-navy); text-decoration: underline; }
.nav a[aria-current="page"] { color: var(--on-navy); border-bottom: 3px solid var(--go-navy); }

.view { padding-block: 48px 64px; scroll-margin-top: 120px; }
.hero { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 6fr); gap: 48px; align-items: center; }
.hero__text { min-width: 0; }
.kicker { color: var(--muted); font-size: 1rem; margin-bottom: .75em; }
.lede { font-size: 1.2rem; }
.fine { font-size: .92rem; color: var(--muted); }
.cta { display: flex; flex-wrap: wrap; gap: 12px; margin: 1.5em 0; }
.button { display: inline-block; background: var(--survey); color: var(--on-survey); font-weight: 700; text-decoration: none; padding: 12px 20px; border-radius: 3px; box-shadow: 0 3px 0 rgba(0,0,0,.35); }
.button--quiet { background: var(--sheet); color: var(--survey); box-shadow: inset 0 0 0 2px var(--survey); }
.status-line { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; color: var(--muted); font-size: .98rem; }
.pill { font-weight: 700; font-size: .85rem; padding: 2px 10px; border: 2px solid var(--amber); color: var(--amber); letter-spacing: .06em; text-transform: uppercase; }

.band { margin-top: 48px; padding-block: 28px; border-top: 3px solid var(--ink); border-bottom: 1px solid var(--line); }
.band__lead { font-size: 1.25rem; }
.four { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 28px; margin-top: 32px; }
.four p { font-size: 1rem; }
.involve.two { grid-template-columns: repeat(2, minmax(0, 1fr)); }
h3.sub { margin-top: 40px; font-size: 1.45rem; font-weight: 800; }
.split { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 40px; }
.ticks { margin: 0; padding-left: 1.1em; }
.ticks li { margin-bottom: .5em; }
.three, .benefits, .involve { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 32px; margin-top: 32px; }
.three p, .benefits p, .involve p { font-size: 1rem; }
.benefits > div, .involve > div { border-top: 1px solid var(--line); padding-top: 16px; min-width: 0; }

.modules { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 40px; margin-top: 24px; }
.modules article { border-top: 1px solid var(--line); padding-block: 18px 6px; min-width: 0; }
.modules p { font-size: 1rem; }
.shots { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 28px; margin-top: 40px; }
.shots figure { margin: 0; min-width: 0; }
.shots img { display: block; width: 100%; height: auto; border: 1px solid var(--line); }
.shots figcaption { font-size: .95rem; color: var(--muted); margin-top: 8px; }

/* Roadmap: four stages, the way a title plan marks land edged, hatched and outlined */
.stages { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 20px; margin-block: 24px 28px; align-items: start; }
.stage { background: var(--sheet); border: 1px solid var(--line); padding: 18px 20px; min-width: 0; }
.stage h3 { display: flex; align-items: center; gap: 10px; font-size: 1.15rem; }
.stage__mark { width: 22px; height: 12px; flex: none; border: 3px solid var(--muted); }
.stage--done .stage__mark { border-color: var(--survey); background: var(--survey); }
.stage--done { grid-column: 1 / -1; }
.stage--done ul { columns: 3; column-gap: 40px; }
.stage--done li { break-inside: avoid; }
.stage--now { border: 3px solid var(--amber); }
.stage--now .stage__mark { border-color: var(--amber); }
.stage--next .stage__mark { border-style: dashed; border-color: var(--link); }
.stage--later .stage__mark { border-style: dotted; }
.stage ul { margin: 0; padding-left: 1.1em; font-size: .97rem; }
.stage li { margin-bottom: .45em; }

.soon { display: inline-block; font-size: .9rem; font-weight: 700; color: var(--muted); border: 2px dotted var(--muted); padding: 1px 8px; }
pre { font: .95rem/1.5 var(--mono); background: var(--sheet); border: 1px solid var(--line); padding: 14px 16px; margin: 0; }
.scroll { overflow-x: auto; max-width: 100%; }
.copy { user-select: all; }

.foot { background: #0e151d; color: #a9b5be; padding-block: 56px 32px; font-size: .95rem; }
.foot a { color: #a9b5be; }
.foot a:hover { color: #f6f8f7; }
.foot__cols { display: grid; grid-template-columns: 2fr 1fr 1fr 1.3fr; gap: 32px; }
.foot h2 { font-family: var(--body); font-size: 1rem; font-weight: 700; color: #f6f8f7; margin: 0 0 10px; letter-spacing: 0; }
.foot ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
.foot__brand { display: flex; align-items: center; gap: 10px; color: #f6f8f7; font-family: var(--display); font-weight: 800; letter-spacing: .14em; font-size: 1.2rem; }
.foot__brand .brand__mark { border-color: #ff6f69; }
.foot__fine { border-top: 1px solid #2d3b48; margin-top: 40px; padding-top: 16px; font-size: .85rem; max-width: none; }

/* House style (November 2026): navy bands, one green action colour, screenshots in browser frames */
.nav__cta a { background: var(--go-navy); color: #0e151d; text-decoration: none; padding: 6px 14px; border-radius: 3px; }
.nav__cta a[aria-current="page"] { border-bottom: 0; box-shadow: inset 0 -3px 0 #0e151d; }
.menu { display: none; margin-left: auto; font: 700 1rem var(--body); color: var(--on-navy); background: transparent; border: 2px solid var(--on-navy-muted); border-radius: 3px; padding: 6px 14px; min-height: 44px; cursor: pointer; }
.menu::before { content: "☰ "; }
.menu[aria-expanded="true"]::before { content: "✕ "; }

.view--home { padding-block: 0; }
.section { padding-block: 88px; }
.section--tight { padding-top: 0; }
.eyebrow { margin: 0 0 .5em; font-weight: 700; color: var(--survey); font-size: .9rem; letter-spacing: .07em; text-transform: uppercase; }
.strong { font-weight: 700; }
.textlink { font-weight: 700; padding: 12px 4px; }

.hero-band { position: relative; overflow: hidden; border-bottom: 1px solid var(--line); }
.plot { position: absolute; inset: 0; width: 100%; height: 100%; stroke: var(--line); opacity: .6; pointer-events: none; }
.hero-band .hero { position: relative; padding-block: 72px 80px; }
.hero h1 { font-size: clamp(2.5rem, 5.4vw, 4.25rem); line-height: 1.02; margin-top: .3em; }
.hero .lede { font-size: 1.3rem; max-width: 30em; }

.browser { margin: 0; min-width: 0; }
.browser__frame { background: var(--sheet); border: 1px solid var(--line); border-radius: 10px; overflow: hidden; box-shadow: 0 24px 60px rgba(19,35,58,.18), 0 4px 12px rgba(19,35,58,.08); }
.browser__bar { display: flex; align-items: center; gap: 8px; padding: 10px 14px; background: var(--tint); border-bottom: 1px solid var(--line); }
.browser__bar span { width: 10px; height: 10px; border-radius: 50%; background: var(--line); }
.browser__bar .browser__url { width: auto; height: auto; border-radius: 4px; flex: 1; margin-left: 10px; background: var(--sheet); color: var(--muted); font-size: .75rem; padding: 2px 12px; }
.browser img { display: block; width: 100%; height: auto; }
.browser figcaption { font-size: .9rem; color: var(--muted); margin-top: 12px; }

.navy-band { background: var(--navy); color: var(--on-navy); }
.navy-band a:not(.button) { color: var(--on-navy); }
.numbers { list-style: none; margin: 0 auto; padding-block: 36px; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 24px; }
.numbers li { display: flex; flex-direction: column; gap: 6px; color: var(--on-navy-muted); font-size: .95rem; }
.num { font-family: var(--display); font-weight: 800; font-size: 2.75rem; line-height: 1; color: var(--on-navy); }
.num--go { color: var(--go-navy); }

.feature { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 7fr); gap: 48px; align-items: center; margin-top: 72px; }
.feature--flip .feature__text { order: 2; }
.feature__text h3 { font-size: 1.75rem; }
.shot { border: 1px solid var(--line); border-radius: 8px; overflow: hidden; box-shadow: 0 12px 32px rgba(19,35,58,.12); min-width: 0; }
.shot img { display: block; width: 100%; height: auto; }

.tint-band { background: var(--tint); }
.families { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 20px; margin-block: 32px 28px; }
.family { background: var(--sheet); border-radius: 8px; padding: 24px; border-top: 4px solid var(--fam); min-width: 0; }
.family svg { fill: none; stroke: var(--fam); stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
.family h3 { margin-top: 12px; }
.family p { font-size: .95rem; color: var(--muted); margin: 0; }
.family--property { --fam: var(--survey); }
.family--leases { --fam: var(--link); }
.family--buildings { --fam: var(--amber); }
.family--strategy { --fam: var(--ink); }

.founder { display: flex; flex-wrap: wrap; gap: 40px; align-items: center; background: var(--sheet); border: 1px solid var(--line); border-radius: 12px; padding: 44px; }
.founder img { flex: none; width: 160px; height: 160px; border-radius: 50%; object-fit: cover; border: 4px solid var(--tint); box-shadow: 0 6px 18px rgba(19,35,58,.15); }
.founder > div { flex: 1 1 420px; min-width: 0; }
.founder blockquote { margin: 0; }
.founder blockquote p { font-family: var(--display); font-weight: 600; font-size: clamp(1.35rem, 2.4vw, 1.75rem); line-height: 1.3; max-width: none; margin: 0; }
.founder__name { margin: 16px 0 0; color: var(--muted); }

.sheet-band { background: var(--sheet); border-block: 1px solid var(--line); }
.steps { list-style: none; margin: 32px 0 28px; padding: 0; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); }
.step { border-top: 6px dashed var(--line); padding: 18px 24px 0 0; min-width: 0; }
.step--done { border-top: 6px solid var(--survey); }
.step--now { border-top: 6px solid var(--amber); }
.step__when { display: block; font-weight: 700; font-size: .85rem; letter-spacing: .07em; text-transform: uppercase; color: var(--muted); }
.step--done .step__when { color: var(--survey); }
.step--now .step__when { color: var(--amber); }
.step__what { display: block; font-family: var(--display); font-weight: 600; font-size: 1.4rem; margin: 4px 0 6px; }
.step p { font-size: .95rem; color: var(--muted); }

.pilot { display: flex; flex-wrap: wrap; gap: 24px 40px; align-items: center; justify-content: space-between; padding-block: 72px; }
.pilot > div:first-child { flex: 1 1 480px; min-width: 0; }
.pilot p { color: var(--on-navy-muted); margin: 0; }
.pilot .cta { margin: 0; }
.button--onnavy { background: var(--go-navy); color: #0e151d; box-shadow: 0 3px 0 rgba(0,0,0,.45); }
.button--quiet-onnavy { background: transparent; color: var(--on-navy); box-shadow: inset 0 0 0 2px var(--on-navy-muted); }

/* Inner pages (November 2026): a page head, card grids with line icons, panels */
.view--page { padding-block: 0; }
.page-head { position: relative; overflow: hidden; background: var(--tint); border-bottom: 1px solid var(--line); }
.page-head .plot { opacity: .8; }
.page-head__inner { position: relative; padding-block: 64px 56px; }
.page-head--split .page-head__inner { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 6fr); gap: 48px; align-items: center; }
.page-title { font-size: clamp(2.3rem, 4.8vw, 3.6rem); line-height: 1.04; letter-spacing: -.02em; }
.page-head .lede { max-width: 34em; margin: 0; }
.page-head .browser figcaption { margin-bottom: 0; }

.cards { list-style: none; padding: 0; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 20px; margin: 28px 0 0; }
.card { background: var(--sheet); border: 1px solid var(--line); border-top: 4px solid var(--tone); border-radius: 8px; padding: 22px 24px; min-width: 0; display: flex; flex-direction: column; }
.card .icon { fill: none; stroke: var(--tone); stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; flex: none; }
.card h3 { margin: 12px 0 .4em; font-size: 1.2rem; }
.card p { font-size: 1rem; color: var(--muted); margin: 0; }
.card .go { margin-top: auto; padding-top: 14px; font-weight: 700; color: var(--ink); }
.tone-go { --tone: var(--survey); }
.tone-link { --tone: var(--link); }
.tone-amber { --tone: var(--amber); }
.tone-ink { --tone: var(--ink); }
.family-title { display: flex; align-items: center; gap: 12px; margin-top: 44px; }
.family-title::before { content: ""; width: 28px; height: 6px; border-radius: 3px; background: var(--tone); }
.tint-band .card { border-color: transparent; border-top-color: var(--tone); }

.who > div { border-top: 4px solid var(--survey); padding-top: 14px; min-width: 0; }
.ways { list-style: none; padding: 0; margin: 28px 0 0; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 20px; }
.ways li { background: var(--sheet); border: 1px solid var(--line); border-radius: 8px; padding: 24px; min-width: 0; }
.ways p { font-size: 1rem; color: var(--muted); margin: 0; }
.ways__n { display: inline-grid; place-items: center; width: 40px; height: 40px; border-radius: 50%; background: var(--survey); color: var(--on-survey); font-family: var(--display); font-weight: 800; font-size: 1.2rem; margin-bottom: 12px; }
.ways li:last-child { border: 2px solid var(--survey); }

.panel { display: flex; flex-wrap: wrap; gap: 20px 40px; align-items: center; justify-content: space-between; background: var(--sheet); border: 1px solid var(--line); border-left: 6px solid var(--tone, var(--survey)); border-radius: 8px; padding: 28px 32px; margin-top: 40px; }
.panel > div:first-child { flex: 1 1 420px; min-width: 0; }
.panel h3 { font-size: 1.45rem; font-weight: 800; }
.panel p:last-child { margin-bottom: 0; }
.panel .cta { margin: 0; }
.panel pre { flex: 1 1 460px; min-width: 0; }
.panel--go { --tone: var(--survey); }
.panel--link { --tone: var(--link); }
.panel--amber { --tone: var(--amber); }
.panel--ink { --tone: var(--ink); }
.split--panels { margin-top: 40px; gap: 20px; }
.beta-note { max-width: 34em; margin: 0 0 1em; padding: 8px 12px; border-left: 4px solid var(--amber); background: rgba(0,0,0,.03); font-size: .95rem; }
.pilot-steps { list-style: none; padding: 0; margin: 28px 0 0; display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 16px; }
.pilot-steps li { background: var(--sheet); border: 1px solid var(--line); border-radius: 8px; padding: 20px; min-width: 0; }
.pilot-steps p { font-size: .97rem; color: var(--muted); margin: 0; }
.table-wrap { overflow-x: auto; margin-top: 24px; }
.subhead { margin: 40px 0 12px; }
.ticks--cols { columns: 2; column-gap: 40px; max-width: none; }
.ticks--cols li { break-inside: avoid; }
@media (max-width: 760px) { .ticks--cols { columns: 1; } }
.costs { width: 100%; border-collapse: collapse; font-size: 1rem; }
.costs th, .costs td { text-align: left; vertical-align: top; padding: 12px 14px; border-bottom: 1px solid var(--line); }
.costs thead th { border-bottom: 2px solid var(--ink); }
.costs tbody th { font-weight: 700; width: 22%; }
@media (max-width: 1000px) { .pilot-steps { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 640px) { .pilot-steps { grid-template-columns: minmax(0, 1fr); } }
.split--panels .panel { margin-top: 0; align-items: flex-start; height: 100%; }
.links { font-weight: 700; }
.navy-band .lede { color: var(--on-navy-muted); }
.navy-band .links a, .touch a { color: var(--on-navy); }
.touch p { color: var(--on-navy-muted); }
.shots .shot { margin: 0; }
.resources.cards { margin-top: 0; }
@media (min-width: 961px) { .cards > :last-child:nth-child(3n+1) { grid-column: 1 / -1; } }

@media (max-width: 960px) {
  .page-head--split .page-head__inner { grid-template-columns: minmax(0, 1fr); }
  .cards, .ways { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .hero { grid-template-columns: minmax(0, 1fr); }
  .stages { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .benefits, .involve { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .three { grid-template-columns: minmax(0, 1fr); gap: 8px; }
  .four { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .stage--done ul { columns: 2; }
  .numbers, .families, .steps { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .steps { row-gap: 28px; }
  .feature { grid-template-columns: minmax(0, 1fr); gap: 24px; margin-top: 56px; }
  .feature--flip .feature__text { order: 0; }
  .foot__cols { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .has-menu .menu { display: inline-block; }
  .has-menu #site-nav { display: none; flex-basis: 100%; }
  .has-menu #site-nav.is-open { display: block; }
  .has-menu .nav { flex-direction: column; align-items: stretch; gap: 0; padding-block: 8px; }
  .has-menu .nav a { display: block; padding: 10px 0; }
  .has-menu .nav a[aria-current="page"] { border-bottom: 0; box-shadow: inset 4px 0 0 var(--go-navy); padding-left: 12px; }
  .has-menu .nav__cta { margin: 8px 0 0; }
  .has-menu .nav__cta a { display: inline-block; padding: 10px 16px; }
}
@media (max-width: 600px) {
  .cards, .ways { grid-template-columns: minmax(0, 1fr); }
  .page-head__inner { padding-block: 40px 36px; }
  .panel { padding: 22px; }
  .modules, .shots, .stages, .benefits, .involve, .involve.two, .four, .split { grid-template-columns: minmax(0, 1fr); }
  .view { padding-block: 28px 40px; }
  .view--home { padding-block: 0; }
  .stage--done ul { columns: 1; }
  .numbers, .families, .steps, .foot__cols { grid-template-columns: minmax(0, 1fr); }
  .numbers { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .section { padding-block: 56px; }
  .section--tight { padding-top: 0; }
  .hero-band .hero { padding-block: 40px 48px; }
  .founder { padding: 28px; gap: 24px; }
  .founder img { width: 112px; height: 112px; }
}
@media (prefers-reduced-motion: no-preference) { html { scroll-behavior: smooth; } }
</style>
'''


def build(artifact=False):
    body = (BODY.replace("__CAPABILITIES__", capability_list())
            .replace("__OPEN_SOURCE__", open_source_list())
            .replace("__ROADMAP__", roadmap_columns())
            .replace("__RESOURCES__", resource_list())
            .replace("__INVOLVE__", involve_list())
            .replace("__BRINGS__", cards(BRINGS_TOGETHER, ["pin", "calendar", "shield", "pound", "clipboard", "chart", "layers",
                                                           "building", "doc", "users"]))
            .replace("__WHO_FOR__", titled_list(WHO_FOR))
            .replace("__PILOT_STEPS__", pilot_steps())
            .replace("__PILOT_OFFER__", plain_list(PILOT_OFFER))
            .replace("__PILOT_COUNCIL__", plain_list(PILOT_COUNCIL))
            .replace("__PILOT_RESULTS__", plain_list(PILOT_RESULTS))
            .replace("__SUPPORT__", titled_list(SUPPORT))
            .replace("__MATRIX_LINK__", link("matrix", "Responsibility matrix"))
            .replace("__GOVERNANCE_LINK__", link("governance", "How PHAEMA is run"))
            .replace("__COSTS__", cost_rows())
            .replace("__SYSTEMS_NOW__", plain_list(SYSTEMS_NOW))
            .replace("__SYSTEMS_PLANNED__", plain_list(SYSTEMS_PLANNED))
            .replace("__WAYS__", ways_list())
            .replace("__SECURE_NOW__", cards(SECURE_NOW, ["phone", "lock", "key", "users", "list", "plug", "globe",
                                                          "server", "shield", "eye", "layers", "check"]))
            .replace("__BEFORE_LIVE__", plain_list(BEFORE_LIVE))
            .replace("__PILOT__", pilot_href())
            .replace("__SECURITY_LINK__", link("security", "Security policy"))
            .replace("__PROCUREMENT_LINK__", link("procurement", "Procurement and assurance pack"))
            .replace("__LGR_URL__", esc(LINKS["lgr"]))
            .replace("__CORPORATE_URL__", esc(LINKS["corporate"]))
            .replace("__TECH_LINK__", link("technical_manual", "Technical manual"))
            .replace("__EMAIL_LINK__", f'<a href="mailto:{esc(LINKS["contact"])}">{esc(LINKS["contact"])}</a>'
                     if LINKS["contact"] else link("new_issue", "the project"))
            .replace("__TEST_CTA_NAVY__", test_site_cta("button button--quiet-onnavy"))
            .replace("__TEST_CTA__", test_site_cta("button button--quiet"))
            .replace("__FOOT_TEST__", link("test_site", "Test site"))
            .replace("__FOOT_TRAINING__", link("training", "Training"))
            .replace("__FOOT_MANUAL__", link("user_manual", "User manual"))
            .replace("__FOOT_REPO__", link("repo", "Code on GitHub") + " (" + link("mirror", "mirror on GitLab") + ")")
            .replace("__FOOT_EMAIL__", f'<a href="mailto:{esc(LINKS["contact"])}">{esc(LINKS["contact"])}</a>'
                     if LINKS["contact"] else link("new_issue", "Raise an issue"))
            .replace("__FOOT_LICENCE__", link("licence", "GNU AGPL v3.0 licence"))
            .replace("__CONTACT__", contact_line())
            .replace("__LICENCE_LINK__", link("licence", "Read the licence"))
            .replace("__LICENSING_LINK__", link("licensing", "How PHAEMA is licensed"))
            .replace("__ROADMAP_LINK__", link("roadmap", "The full roadmap on GitHub"))
            .replace("__INTEGRATIONS_LINK__", link("integrations", "The integrations review"))
            .replace("__MAC_LINK__", link("mac_setup", "Mac setup guide"))
            .replace("__NEW_ISSUE__", esc(LINKS["new_issue"]))
            .replace("__CONTRIBUTING__", esc(LINKS["contributing"]))
            .replace("__EMAIL__", esc(LINKS["contact"]) or "via GitHub")
            .replace("__ASOF__", AS_OF))
    if artifact:
        return STYLE + body
    return ('<!doctype html>\n<html lang="en-GB">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
            '<meta name="description" content="PHAEMA: one open system for council estates in England and Wales, '
            'covering the property register, leases, compliance, valuation and projects, with no licence fee. Try it, '
            'check its security and become a pilot council.">\n'
            + STYLE + '</head>\n<body>\n<a class="skip" href="#main">Skip to content</a>\n'
            + body + '\n</body>\n</html>\n')


if __name__ == "__main__":
    here = Path(__file__).parent
    artifact = "--artifact" in sys.argv
    out = here / ("artifact.html" if artifact else "index.html")
    out.write_text(build(artifact), encoding="utf-8")
    print(f"Wrote {out}")
    if not artifact:
        build_pages.build()
