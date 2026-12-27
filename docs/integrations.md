# Integration catalogue

Every way PHAEMA exchanges data with other systems: what goes in or out, in which direction, how it is
authenticated, what data it carries, and its limits. It is for a council's IT, security and information governance
teams, to check against their own architecture and the DPIA. Everything here except the API and the import tools is
**off until the council switches it on**, unless it says otherwise.

Directions are from PHAEMA's side: **out** means PHAEMA sends or someone takes data out; **in** means data comes into
PHAEMA. "Server" means the PHAEMA server makes the connection; "browser" means the user's own browser does.

## Connections PHAEMA's server makes

| Service | Direction | Authentication | Data sent | Default | Limits |
| --- | --- | --- | --- | --- | --- |
| **Council email server (SMTP)** | Out | Username and password in `.env`, over TLS | Reminders, account emails, letters and emails to staff, tenants and contractors as set up | Off (emails go to the log until set) | Plain SMTP; no delivery tracking |
| **Microsoft 365 email** (Microsoft Graph) | Out | App registration in the council's Entra ID, client credentials (secret in `.env`) | The same emails, sent from a named shared mailbox, with copies in its Sent Items | Off | The council's IT must limit the app to that mailbox (Exchange application access policy or RBAC for applications), because Mail.Send reaches every mailbox otherwise |
| **Microsoft 365 shared calendar** (Microsoft Graph) | Out | As above | Key dates for the next two years (lease events, case targets, certificate renewals, remedial actions, planned maintenance, project targets, document reviews), with property and agreement names | Off | Hourly; one calendar; tested against a stand-in for Graph, not yet a live tenant |
| **Single sign-on** (OpenID Connect: Entra ID, Keycloak and others) | In | Authorisation code flow with PKCE; client secret in `.env`; ID token signature, issuer, audience, expiry and nonce checked | PHAEMA receives name, email address and groups; sends nothing about records | Off | No tokens stored; not yet proved on a live council tenant |
| **GOV.UK Notify** | Out | API key in `.env` | Emails to tenants (demands, portal sign-in codes) and contractors (portal sign-in codes): name, email address and message | Off | Notify acts as the council's processor under its own terms |
| **Office for National Statistics** | In | None (public data) | Nothing: PHAEMA downloads the monthly CPI, CPIH and RPI figures | **On** (`PHAEMA_FETCH_INDICES`) | Turn off where the server cannot reach the internet, and upload figures under Agreements, Index figures |

## Connections the user's browser makes

| Service | Direction | Data sent | Default | Limits |
| --- | --- | --- | --- | --- |
| **OpenStreetMap tiles** | In | The map area being viewed (no personal data, no PHAEMA records) | On, where Ordnance Survey is not set | OpenStreetMap's tile use policy suits light use only |
| **Ordnance Survey Maps API** | In | The map area and the council's OS key | Off until an administrator enters the key | Under the council's PSGA or OS licence |

PHAEMA's content security policy lets the browser load nothing else from outside.

## Interfaces other systems use

| Interface | Direction | Authentication | Data | Limits |
| --- | --- | --- | --- | --- |
| **REST API** (`/api/`, described in OpenAPI at `/api/schema/`, browsable at `/api/docs/`) | In and out | API tokens made by an administrator: scoped to read only or read and change, to parts of the API, and to one account's role; expiry at most two years; stored as a hash. Password sign-in off by default | Properties, titles, leases and parties | Covers the register and agreements, not finance, maintenance or the other modules; changes follow the [API change policy](api-changes.md) |
| **OGC API – Features** (`/api/ogc/`) | Out | API token as above, sent as a bearer header | Property boundaries and points as GeoJSON, in WGS 84 or British National Grid; two collections (every property, and top-level holdings) | Read only; for QGIS, ArcGIS Pro and other GIS |
| **Calendar feed** (`/calendar/<token>.ics`) | Out | A private address per person, which they can replace | That person's key dates, or everyone's if they choose and may | Anyone with the address can read it; calendar programs refresh every few hours |
| **Open data** (`/open-data/`) | Out | None: public | Datasets the council chooses to publish, as CSV, JSON or GeoJSON, under the Open Government Licence | Only what the council publishes; no personal data |
| **AI assistant (MCP)** (`/mcp`), experimental | Out | **Off** unless `PHAEMA_AI_ASSISTANT` and the Module settings switch; then each person signs in as themselves (OAuth 2.1 with PKCE: PHAEMA's own sign-in, or Microsoft Entra ID tokens from the council's tenant), and only staff given the AI assistant permission; checked on every request; browser sessions refused; other websites refused; API tokens only with `PHAEMA_AI_API_TOKENS` (testing) | Read only: properties, agreements and rents, lease events, compliance status, cases, help pages. Individuals' names and free text withheld by default (`PHAEMA_AI_PERSONAL_DATA`); never contact details, bank details or document contents | For testing on demonstration data. 200 records a call; 60 calls an hour per person; every call logged for a year. See [AI assistant](ai-assistant.md) |
| **Health check** (`/health/` and `/health/full/`) | Out | `/health/` none; `/health/full/` a token (`PHAEMA_HEALTH_TOKEN`) | Whether PHAEMA is up; with the token, the state of each check | For uptime monitoring |

## Files in and out

| Exchange | Direction | Format | Who | Notes |
| --- | --- | --- | --- | --- |
| **Imports** (properties, parties, leases and breaks, rent receipts, service charge spending, contractors and components, condition surveys, valuer's figures, project spending) | In | Excel or CSV, PHAEMA's template or another system's columns matched on screen | Administrators, and others for their own modules | Preview, trial run, control totals and sign-off: see [Moving to PHAEMA](migration.md) |
| **Documents in bulk** | In | Zip of up to 500 documents with an index | Administrators | Each document checked by content type |
| **HM Land Registry INSPIRE polygons** | In | The zip downloaded from HM Land Registry | Administrators, with `./phaema.sh import-inspire` | Free index polygons under HM Land Registry's licence |
| **Emails filed on cases** | In | .eml or .msg files dragged on | Case officers | Read on the server; no connection to a mailbox |
| **Finance export** | Out | Excel or CSV, fixed columns, numbered batches | Finance users | For the council's finance system to import; each charge is exported once |
| **Government Property Data Standard** | Out | Excel in the standard's layout | Staff signed in to PHAEMA | For returns and data sharing |
| **Lists and reports** | Out | Excel or CSV | Anyone, for what they can see | Downloaded files are outside PHAEMA's access controls |
| **Letters** | Out | Word | Case officers | Made from administrator-edited templates |
| **Database dump** | Out | PostgreSQL | The host | The whole database, for backup or exit |

## Not provided

There is no connector to SharePoint or another file store, Teams or another chat service, ArcGIS Online or a GIS
server (beyond the OGC API above), a finance system's own API, HM Land Registry's paid services, or the Valuation
Office Agency. These are on the roadmap, led by pilot councils (assurance register R11). Each new connection will be
added to this catalogue, off by default.
