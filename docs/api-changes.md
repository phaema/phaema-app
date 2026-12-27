# API change policy

How PHAEMA's API and its other interfaces change, and how much warning you get. It is for councils and suppliers whose
systems read from PHAEMA or write to it, and for anyone changing PHAEMA's code.

**In short:** additions can come in any release. From 1.0, nothing you rely on is removed or changed without at least six
months' notice, and only in a new major release. During the beta it can change in any release, and the release notes say so.

Each council runs its own copy of PHAEMA, so a change reaches you only when your council updates. Read the release notes
before updating, and try your connections on a test copy first.

## What this covers

| Interface | What stays the same |
| --- | --- |
| REST API (`/api/`) | Addresses, field names and types, filters, paging, sign-in and error codes, as described at `/api/schema/` |
| OGC API – Features (`/api/ogc/`) | Collection names and the properties on each feature. The rest follows the OGC standard |
| Open data (`/open-data/`) | Dataset addresses, column and field names, and formats |
| Finance export | Column names, their order and what each holds |
| Health check (`/health/`, `/health/full/`) | Addresses, and the code returned when PHAEMA is up or down |

**Not covered:** PHAEMA's own pages, other Excel, CSV and Word downloads, the database's tables, and the AI assistant
(`/mcp`) while it is experimental. Do not build a connection on these. If the API does not have what you need,
[ask for it](#questions-and-requests).

## Changes that can come in any release

These do not break a well-made connection, so they come without notice. They are still in the release notes.

- A new address, field, filter or dataset. New columns in open data and the finance export go at the end.
- A new optional field when writing.
- A new choice in a list, such as another property type.
- Different wording in an error message or description.
- Fields or records in a different order in JSON, unless you asked for an order.

**So your system should** ignore fields it does not know, cope with a choice it has not seen, find JSON fields by name, follow
the `next` link to get every page, and go by the error code, not the wording.

## Breaking changes

A breaking change is one that could stop a working connection, or make it wrong without anyone noticing:

- removing or renaming an address, field, filter, column or dataset;
- changing a field's type, unit or meaning, such as rent for a year becoming rent for a quarter;
- making an optional field required, or refusing a value that was accepted;
- leaving a field empty that was always filled;
- removing a choice from a list;
- changing how systems sign in, or what an existing token can do.

### From 1.0

1. **We avoid it if we can,** usually by adding a new field and keeping the old one.
2. **We give at least six months' notice.** The release that announces the change marks the old part as deprecated, says what to use
   instead, and names the earliest date it will go. The old and new work side by side until then.
3. **The old part goes only in a new major release,** such as 2.0.0, never in a minor or patch release.

The address will carry the API's version: `/api/v1/` from 1.0. If a change is too large to make side by side, it becomes
`/api/v2/`, and version 1 keeps working for at least six months. The API's version is separate from PHAEMA's, so PHAEMA 2.0.0
may still have version 1 of the API.

A council that stays on an older release keeps the API that came with it, for as long as that release is
[supported](../SECURITY.md#supported-versions).

### During the beta

The API is at `/api/`, with no version. A breaking change can come in any beta. It is listed under **Before updating** in the
release notes, with what to do. Where we can, we keep the old way working for at least one more beta.

At 1.0, `/api/` will keep working beside `/api/v1/` for at least six months, so connections made in the beta have time to move.

### Exceptions

We may change something sooner, with as much notice as we can give, if:

- leaving it would put records at risk, or let someone see or change what they should not;
- the law or a standard we follow requires it by a date;
- it is a fault, and the API does not do what its description says.

The release notes say what changed and why.

## Where changes are announced

- **[CHANGELOG.md](../CHANGELOG.md) and the release notes:** every change to these interfaces, under an **API** heading. Anything you need to
  act on is also under **Before updating**.
- **The API's description** at `/api/schema/` and `/api/docs/`: deprecated parts are marked, and it gives the PHAEMA release it
  describes.
- **Email:** we write to councils and suppliers who have told us they use the API before a breaking change. Email
  [stuart@phaema.co.uk](mailto:stuart@phaema.co.uk) to be told. PHAEMA does not report back to us, so we cannot know otherwise.

## What the council controls

Some things change because the council changes them, not PHAEMA. This policy does not cover them:

- API tokens: their end date, which parts they can use, and cancelling them;
- the role and access of the account a token acts for;
- how many requests are allowed (1,200 an hour for each account, unless the council changes it);
- which datasets are published as open data.

## For people changing PHAEMA

- Decide whether a change is breaking **before** writing it. If unsure, treat it as breaking.
- The properties, titles, leases and parties in the API follow the database models, so **adding a model field adds it to the API,
  and renaming one breaks the API.** Leave out anything that should not be public to API users, and keep the old name when
  renaming.
- Mark a deprecated part in the API's description, test both the old and the new, and say in the changelog when the old one
  can go.
- Put every change to these interfaces under **API** in the changelog.

What other systems rely on is written down in [api-contract.json](api-contract.json), and a test fails if PHAEMA no longer
matches it. To see what you have changed, and whether it breaks anything:

```
python manage.py api_contract
python manage.py api_contract --update
```

The second command records the change. It refuses a breaking change unless you add `--breaking "the reason"`, which is kept in the
file. From 1.0, use that only when the notice has run out and the release is a major one, or for one of the
[exceptions](#exceptions). Commit the file with your change.

The check sees names, types, choices, limits and order. **It cannot see a change of meaning,** such as a rent for a year becoming a
rent for a quarter, or a change to who can see what. Those still need a person to notice.

## Questions and requests

Open an issue at [github.com/phaema/phaema-app](https://github.com/phaema/phaema-app/issues), or email
[stuart@phaema.co.uk](mailto:stuart@phaema.co.uk). Say what your system does and which fields it uses.

The notice period follows the government's guidance on
[managing a live API](https://www.gov.uk/guidance/managing-your-live-api), which suggests six months.
