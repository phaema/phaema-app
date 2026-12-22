# AI assistant (MCP server): for testing

**Status: experimental, switched off.** The AI assistant lets an AI the council chooses answer questions from
PHAEMA's records through the Model Context Protocol (MCP). It is in PHAEMA so that it can be tried, on test data, by
the people designing it with a pilot council. **It is not for use with real records yet:** the council's DPIA must
cover the AI platform it chooses, and the prompt-injection and accuracy tests and the independent penetration test
(later stages) come first.

Stage 1 added the MCP server and its read-only tools. Stage 2 makes **each person sign in to it as themselves**
(OAuth 2.1), adds the **AI assistant permission** and a **Module settings switch**.

The design, the security analysis and the plan for later stages are in the design note *Ask PHAEMA: an AI
assistant through MCP*. The [roadmap](roadmap.md) describes the plan for councils.

## What it does

PHAEMA offers a fixed list of **read-only tools** at `/mcp`. An AI the council chooses (Microsoft 365 Copilot through
Copilot Studio, a model on the council's own server, or another assistant that speaks MCP) calls them to answer
questions such as "which rent reviews are due in the next 90 days?" or "which buildings have expired gas safety
certificates?". PHAEMA works out the figures and dates; the AI arranges and explains them and links to the records.

| Tool | What it returns | Who can use it |
| --- | --- | --- |
| `search_help` | Pages of the user manual and help, with a link | Everyone |
| `search_properties` | Properties by reference, name, address, postcode or UPRN, type or occupation | Everyone |
| `get_property` | One property: address, areas, parts, current agreements and rents, compliance status | Everyone; compliance only for people who can open that module |
| `search_leases` | Agreements by reference, premises or counterparty, status, direction or expiry, with the total rent | Everyone |
| `lease_events_due` | Open rent reviews, break notices, breaks, expiries and options due within a number of days | Everyone |
| `compliance_status` | Requirements that are missing, expired, unsatisfactory, expiring soon or with actions open, and totals | People who can open the compliance module |
| `get_case` | A case's type, stage, dates, owner, links and open tasks; its title, what the tasks say and notes only with full personal data | Everyone; confidential notes only for the case owner and administrators |

Every tool:

- **runs as one person**, the person who signed in, with that person's role and access areas;
- **only reads**: nothing can be changed, sent or deleted;
- **returns at most 200 records**, with `truncated` when there were more;
- **never returns** contact names, email addresses, phone numbers, bank details or the contents of documents;
- **is logged**: who, how they signed in, which tool, what was asked for (short values only), how many records came back and how long it
  took. Administrators see the log under *Administration > AI assistant requests*. It is kept for a year.

Each person may make 60 tool calls an hour (`PHAEMA_AI_CALLS_PER_HOUR`).

## Who can use it

Only council staff, and only those given the **AI assistant permission**:

- **administrators**, always;
- everyone in a **role** ticked under *Module settings > AI assistant > AI assistant for everyone in these roles*;
- people in an **access area** with *AI assistant* ticked (*Administration > Access areas*). With single sign-on, a
  sign-in group mapping can put everyone in an Entra ID group in that area.

Outside users (consultants, contractors, tenants' agents) cannot use it, whatever they are given. The permission,
the account being open and the access end date are checked **on every request**, so removing the permission or
closing the account stops the person's AI apps at once.

## Signing in

Every request to `/mcp` carries a token for one person. There are two kinds.

### PHAEMA's own sign-in (any AI app)

PHAEMA is an OAuth 2.1 authorisation server, as the MCP specification asks of an MCP server:

1. The AI app calls `/mcp` without a token and is told where to sign in (`WWW-Authenticate` points to
   `/.well-known/oauth-protected-resource/mcp`, which names PHAEMA's sign-in at
   `/.well-known/oauth-authorization-server`).
2. The app opens PHAEMA in the person's browser. They sign in as usual (password and two-step code, or the council's
   own sign-in), and PHAEMA asks: *Let "app" use PHAEMA's AI assistant as you?* It names the app, where the person
   will be sent back, and what it can do.
3. If they allow it, the app gets a one-time code, which it swaps for tokens using the secret it made at the start
   (PKCE, S256 only).
4. An **access token** lasts an hour. A **refresh token** renews it, and works only once (each use gives a new one;
   using an old one again ends the sign-in). After `PHAEMA_AI_SESSION_HOURS` (10 by default) the person signs in
   again.

PHAEMA keeps only hashes of codes, tokens and client secrets. Each person sees their AI sign-ins under **AI
assistant** in the header and can end any of them; administrators see everyone's under *Administration > AI assistant
connections* and can end them.

**AI apps** must be known to PHAEMA:

- **Added by an administrator** under *Administration > AI assistant apps > Add*: a name people will recognise, the
  return addresses (exactly as the app sends them: `https://`, or `http://localhost` for a program on the person's
  own computer), and, for an app on a server such as a Copilot Studio agent, a **client secret**, shown once. The
  page after saving lists the client ID, secret and PHAEMA's sign-in addresses to enter in the app.
- **Registering themselves** (OAuth dynamic client registration), only if an administrator ticks *Module settings >
  AI assistant > let AI apps register themselves*. Claude Desktop and the MCP Inspector work this way. Such apps get
  no secret, can only return to the addresses they gave, and the agree page warns that PHAEMA cannot confirm who
  made them. Ten registrations an hour from one address at most. An administrator can block any app, which ends its
  sign-ins.

### Microsoft Entra ID (Microsoft 365 Copilot)

Where the council uses single sign-on with Microsoft Entra ID, a Copilot Studio agent can sign each person in with
Entra ID, and PHAEMA accepts the Entra ID access token. PHAEMA checks the signature against the tenant's keys, the
issuer (the council's tenant, as in `PHAEMA_SSO_ISSUER`), the audience (`PHAEMA_AI_ENTRA_AUDIENCES`), the expiry,
and that it is a person's token with the `ai.read` scope (`PHAEMA_AI_ENTRA_SCOPE`); app-only tokens are refused. The
person is found by their Entra **object ID**, which PHAEMA notes each time they sign in to PHAEMA with their council
account, so **each person must sign in to PHAEMA with Microsoft once** before Copilot can act for them. Tokens are
never matched by email address. Single sign-on must be on in Module settings.

### API tokens (testing only)

Stage 1's API tokens with the *AI assistant (MCP)* part still work, but only with `PHAEMA_AI_API_TOKENS=True`.
Everyone using such a token acts as one account (threat T4 in the design note), so leave it off wherever real
records are held.

## Personal data

`PHAEMA_AI_PERSONAL_DATA` decides what the AI may see:

- **`withheld`** (the default): the names of parties who may be individuals (sole traders, partnerships and "other")
  are replaced by a reference such as `P-412`, and cannot be searched for. Companies, LLPs, charities and public bodies
  keep their names. Free text (case titles, task descriptions, titles given to lease events, notes, outcomes, remedial
  action descriptions) is left out. Property names and addresses are included, so check that none names a person.
- **`full`**: what the person could see on screen, including those names and free text. Only once the council's DPIA
  covers its AI platform.

Council staff (managing surveyors, case owners) are named in both, as on every screen.

## Switching it on

The installer, in `.env`:

```
PHAEMA_AI_ASSISTANT=True
# PHAEMA_AI_PERSONAL_DATA=withheld
# PHAEMA_AI_CALLS_PER_HOUR=60
# PHAEMA_AI_SESSION_HOURS=10
```

Restart PHAEMA. Then an administrator, in **Administration > Module settings > AI assistant (experimental)**:

1. ticks **AI assistant**;
2. gives the permission: tick roles there, or add an access area with *AI assistant* ticked;
3. for Claude Desktop or the MCP Inspector, ticks **let AI apps register themselves**, or adds each app under
   *Administration > AI assistant apps*.

The MCP server address is `https://<PHAEMA address>/mcp` (Streamable HTTP). `PHAEMA_BASE_URL` must be the address
people use, because tokens are tied to it.

## Trying it on a Mac

Set PHAEMA up as in [Running PHAEMA on a Mac](setup-mac.md) and load the demonstration estate
(`./phaema.sh demo-data`). The assistant is in PHAEMA from release 1.0.0-beta.2. To try later work before it is in a
release, add `PHAEMA_UPDATE_FROM=main` to `.env` and run `./phaema.sh update`. Switch it on as above, with *let AI
apps register themselves* ticked.

Use **only demonstration data** for all of these.

### 1. MCP Inspector (no AI: checks the sign-in and the tools)

With Node.js installed:

```
npx @modelcontextprotocol/inspector
```

It opens in the browser. Choose **Streamable HTTP**, enter `http://localhost:8000/mcp` and connect, leaving the
bearer token empty. The Inspector registers itself, opens PHAEMA's sign-in and agree page, and comes back with a
token. *Tools > List tools* shows the seven tools. The Inspector's *Auth* tab steps through the sign-in one stage at
a time. If it connects straight from the browser rather than through its own proxy, add its address to `.env`:
`PHAEMA_AI_ALLOWED_ORIGINS=http://localhost:6274`.

### 2. Claude Desktop (an AI on your Mac, a cloud model)

Claude Desktop reaches MCP servers through a small bridge, `mcp-remote`, which does the sign-in for you. In Claude
Desktop, *Settings > Developer > Edit config*, add:

```json
{
  "mcpServers": {
    "phaema": {
      "command": "npx",
      "args": ["mcp-remote", "http://localhost:8000/mcp", "--allow-http"]
    }
  }
}
```

Restart Claude Desktop. The first time, your browser opens PHAEMA's sign-in and agree page. Then ask, for example,
"Using PHAEMA, which lease events are overdue?". The questions and the records the tools return go to Anthropic's
cloud, so this is for demonstration data only.

### 3. A local model

The *Ask PHAEMA* page for a model on the council's own server is the next stage. Until then, any local chat program
that can use MCP servers with OAuth can be pointed at `http://localhost:8000/mcp` in the same way.

### 4. Microsoft 365 Copilot (Copilot Studio)

You need a **work or school** Microsoft 365 account: Copilot Studio does not accept personal accounts. A Copilot
Studio trial lets you build an agent and try it in the test chat, but not publish it to Teams; publishing needs a
Microsoft 365 Copilot licence or Copilot Studio capacity.

Copilot runs in Microsoft's cloud, so it cannot reach `localhost`. Either:

- **use a test PHAEMA on the internet** (such as the public demonstration site, with only demonstration data); or
- **open a tunnel to your Mac** with Microsoft's dev tunnels (`brew install --cask devtunnel`, then
  `devtunnel user login` and `devtunnel host -p 8000 --allow-anonymous`), and add the tunnel's host name to
  `ALLOWED_HOSTS` and use its address as `PHAEMA_BASE_URL`. Close the tunnel when you finish.

In Copilot Studio: create an agent, turn on generative orchestration, then *Tools > Add a tool > New tool > Model
Context Protocol*, give the server address (ending `/mcp`) and choose **OAuth 2.0**. Give the agent **only PHAEMA's
tools**: no web search or email tools in the same agent. Then either:

**A. With PHAEMA's own sign-in** (simplest for testing). Choose *Manual*. In PHAEMA, add an app under *Administration >
AI assistant apps* with a client secret; for its return address put `https://global.consent.azure-apim.net/redirect`
for now. Copy into Copilot Studio the client ID and secret, the authorisation URL (`…/oauth/authorize`), the token
and refresh URLs (`…/oauth/token`) and the scope `ai.read`. When Copilot Studio shows its own **redirect URL**,
put that exact address in the app's return addresses in PHAEMA. Each person who uses the agent is asked to sign in
to PHAEMA and agree.

**B. With Microsoft Entra ID** (how a council using single sign-on would run it). In the council's Entra ID:

1. On PHAEMA's app registration (or a separate one for the AI assistant): *Expose an API*, set the Application ID
   URI, and add a scope named `ai.read` (who can consent: admins and users). In its *Manifest*, set
   `requestedAccessTokenVersion` (or `accessTokenAcceptedVersion`) to `2`, so tokens come from the same issuer as
   single sign-on.
2. Register a second app for the Copilot Studio agent, with a client secret, the delegated permission to that
   `ai.read` scope (grant admin consent), and Copilot Studio's redirect URL.
3. In PHAEMA's `.env`: `PHAEMA_AI_ENTRA_AUDIENCES=<Application (client) ID of the app in step 1>`, and restart.
4. In Copilot Studio choose *Manual*, with the step 2 app's client ID and secret, the tenant's authorisation and
   token URLs (`https://login.microsoftonline.com/<tenant ID>/oauth2/v2.0/authorize` and `…/token`), and the scope
   `api://<Application ID URI>/ai.read` (as shown in step 1).

Each person must have signed in to PHAEMA with Microsoft at least once since stage 2, so PHAEMA knows their Entra
object ID.

## What comes next

1. **Ask PHAEMA**, a chat page in PHAEMA for a model on the council's own server.
2. **More tools and drafts** (letters, case notes and report text), saved for a person to check and approve.
3. Prompt-injection and accuracy test sets, the endpoint in the independent penetration test, and DPIA and ATRS
   templates.
