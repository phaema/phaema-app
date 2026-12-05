# AI assistant (MCP server): first stage, for testing

**Status: experimental, switched off.** This first stage lets an AI assistant answer questions from PHAEMA's records
through the Model Context Protocol (MCP). It is in PHAEMA so that it can be tried, on test data, by the people
designing it with a trial council. **It is not for use with real records yet:** each person must sign in to it as
themselves (OAuth, with Microsoft Entra ID or PHAEMA's own sign-in), which is the next stage, and the council's DPIA
must cover the AI platform it chooses.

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
| `get_case` | A case's type, stage, dates, owner, links and open tasks; notes only with full personal data | Everyone; confidential notes only for the case owner and administrators |

Every tool:

- **runs as one person**, the account the API token acts for, with that person's role and access areas;
- **only reads**: nothing can be changed, sent or deleted;
- **returns at most 200 records**, with `truncated` when there were more;
- **never returns** contact names, email addresses, phone numbers, bank details or the contents of documents;
- **is logged**: who, which tool, what was asked for (short values only), how many records came back and how long it
  took. Administrators see the log under *Manage data > AI assistant requests*. It is kept for a year.

Each person may make 60 tool calls an hour (`PHAEMA_AI_CALLS_PER_HOUR`).

## Personal data

`PHAEMA_AI_PERSONAL_DATA` decides what the AI may see:

- **`withheld`** (the default): the names of parties who may be individuals (sole traders, partnerships and "other")
  are replaced by a reference such as `P-412`, and cannot be searched for. Companies, LLPs, charities and public bodies
  keep their names. Free text (case notes, outcomes, remedial action descriptions) is left out.
- **`full`**: what the person could see on screen, including those names and free text. Only once the council's DPIA
  covers its AI platform.

Council staff (managing surveyors, case owners) are named in both, as on every screen.

## Switching it on

In `.env`:

```
PHAEMA_AI_ASSISTANT=True
# PHAEMA_AI_PERSONAL_DATA=withheld
# PHAEMA_AI_CALLS_PER_HOUR=60
```

Restart PHAEMA. Then an administrator makes a token in **Manage data > API tokens > Add**:

- **Acts as:** the person the AI will act for (for testing, your own account or a test surveyor);
- **Access:** Read only;
- **Parts of the API:** tick **AI assistant (MCP), if switched on**, and nothing else. A token with nothing ticked
  can use the whole REST API but *not* the assistant: the assistant must always be ticked on its own;
- **Ends on:** a short date for testing, such as a month.

Copy the key when it is shown: it is shown only once. People who are not council staff (outside users) cannot use the
assistant, even with a token.

The endpoint is `https://<PHAEMA address>/mcp`, using MCP's Streamable HTTP transport, with the header
`Authorization: Bearer <key>`.

## Trying it on a Mac

Set PHAEMA up as in [Running PHAEMA on a Mac](setup-mac.md) and load the demonstration estate
(`./phaema.sh demo-data`). The assistant is on `main` until it is in a release, so add `PHAEMA_UPDATE_FROM=main` to
`.env` and run `./phaema.sh update`. Add `PHAEMA_AI_ASSISTANT=True`, restart, and make a token as above.

Use **only demonstration data** for all of these.

### 1. MCP Inspector (no AI: checks the tools)

The MCP Inspector is the protocol's own test tool. With Node.js installed:

```
npx @modelcontextprotocol/inspector
```

It opens in the browser. Choose **Streamable HTTP**, enter `http://localhost:8000/mcp`, put the key in the bearer
token box and connect. *Tools > List tools* shows the seven tools; run each with different arguments. If the
Inspector connects straight from the browser rather than through its own proxy, add its address to `.env`:
`PHAEMA_AI_ALLOWED_ORIGINS=http://localhost:6274`.

### 2. Claude Desktop (an AI on your Mac, a cloud model)

Claude Desktop reaches MCP servers through a small bridge, `mcp-remote`. In Claude Desktop, *Settings > Developer >
Edit config*, add:

```json
{
  "mcpServers": {
    "phaema": {
      "command": "npx",
      "args": ["mcp-remote", "http://localhost:8000/mcp", "--allow-http",
               "--header", "Authorization:${PHAEMA_AUTH}"],
      "env": {"PHAEMA_AUTH": "Bearer phaema_your_key_here"}
    }
  }
}
```

Restart Claude Desktop and ask, for example, "Using PHAEMA, which lease events are overdue?". The questions and the
records the tools return go to Anthropic's cloud, so this is for demonstration data only.

### 3. A local model

The *Ask PHAEMA* page for a model on the council's own server is the third stage. Until then, any local chat program
that can use MCP servers can be pointed at `http://localhost:8000/mcp` in the same way.

### 4. Microsoft 365 Copilot (Copilot Studio)

You need a **work or school** Microsoft 365 account: Copilot Studio does not accept personal accounts. A Copilot
Studio trial lets you build an agent and try it in the test chat, but not publish it to Teams; publishing needs a
Microsoft 365 Copilot licence or Copilot Studio capacity.

Copilot runs in Microsoft's cloud, so it cannot reach `localhost`. Either:

- **use a test PHAEMA on the internet** (such as the public demonstration site, with only demonstration data), with
  `PHAEMA_AI_ASSISTANT=True` there; or
- **open a tunnel to your Mac** with Microsoft's dev tunnels (`brew install --cask devtunnel`, then
  `devtunnel user login` and `devtunnel host -p 8000 --allow-anonymous`), and add the tunnel's host name to
  `ALLOWED_HOSTS` and use its address as `PHAEMA_BASE_URL`. Close the tunnel when you finish.

In Copilot Studio: create an agent, turn on generative orchestration, then *Tools > Add a tool > New tool > Model
Context Protocol*. Give the server address (ending `/mcp`), choose **API key** authentication sent in the header
`Authorization`, and when asked for the key enter `Bearer ` followed by the token. Give the agent **only PHAEMA's
tools**: no web search or email tools in the same agent.

**This is a testing shortcut.** With an API key, everyone who uses that agent acts as the one account the token is
for. Live use waits for the next stage, where each person signs in with their own Entra ID account.

## What comes next

1. **Sign-in per person** with OAuth: Microsoft Entra ID for Copilot, and PHAEMA's own sign-in for local models.
2. **Drafts** (letters, case notes and report text), saved for a person to check and approve.
3. **Ask PHAEMA**, a chat page in PHAEMA for a model on the council's own server.
4. Prompt-injection and accuracy test sets, the endpoint in the independent penetration test, and DPIA and ATRS
   templates.
