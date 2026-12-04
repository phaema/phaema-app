# Data lifecycle

What happens to the council's data in PHAEMA from the day it is entered to the day it is deleted, and how the
council gets all of it back if it stops using PHAEMA. It is for the council's data protection officer, records
manager and IT team. It draws together points made in the [retention schedule](retention-schedule.md), the
[service definition](service-definition.md), the [backup guide](../backups.md) and the
[integration catalogue](../integrations.md).

## Who owns the data

The council owns all data in its PHAEMA installation and is its controller. The PHAEMA project writes the software
but does not host installations, cannot see them and holds none of the council's data. A hosting supplier, where
there is one, is the council's processor (see the [hosting schedule](hosting-schedule.md)). GOV.UK Notify and
Microsoft 365, if switched on, are processors for the messages they carry.

## Where it is held

| Data | Where | Format |
| --- | --- | --- |
| Records, the change log, users and settings | The PostgreSQL database on the council's server | Standard PostgreSQL with PostGIS: readable by any PostgreSQL tool |
| Documents, plans, photos, letters, import reports | The files folder on the same server | The files as uploaded or generated (PDF, Word, Excel, images, drawings), under PHAEMA's own names |
| Server settings and secrets | `.env` on the server | Text |
| Backups | On the server (14 nights) and wherever the host copies them | Compressed SQL dump and compressed files archive |
| Copies people download | Wherever they save them | Excel, CSV, Word, PDF, GeoJSON |
| Emails sent | The council's mail server or Microsoft 365 mailbox; GOV.UK Notify for 7 days by default | As sent |

Downloaded files are outside PHAEMA's access controls and its retention. The council's own information governance
rules apply to them.

## Getting data out

At any time, without asking anyone:

| What | How | Format |
| --- | --- | --- |
| Any list or report | Download Excel or Download CSV on the page | Excel, CSV |
| The whole estate in the Government Property Data Standard layout | Properties, Government Property Data Standard | Excel |
| Rent and service charge transactions for finance | Rents receivable, Finance exports | Excel, CSV |
| Property boundaries and points | OGC API – Features, map downloads, open data | GeoJSON |
| Records for another system | The REST API (properties, titles, leases, parties) | JSON |
| A single record's documents | The record's page | As uploaded |
| The change log | Changes, Download | Excel, CSV |
| Everything | A database dump and the files folder, taken by the host (`./phaema.sh backup`) | PostgreSQL dump, tar archive |

The database tables are named after what they hold (for example `leases_lease`, `properties_property`) and the
technical manual describes the data model, so a new supplier can read a dump without PHAEMA.

## Keeping and deleting

**Retention periods** are the council's decision. The [retention schedule](retention-schedule.md) suggests a period
for each kind of record, with the reason, to compare with the council's own schedule.

**What PHAEMA deletes by itself:**

| Data | When |
| --- | --- |
| Tenant and contractor portal sign-in codes | The day after they are made (they are valid 15 minutes) |
| Security log entries (sign-in pauses and similar) | After a year |
| Backups on the server | After 14 nights (the installer's default) |
| Stored files | When the last record using the file is deleted or given another file |
| Access for tenant portal users | Stops 12 months after the last agreement they can see ends (the account itself stays until removed) |
| Access for outside users and API tokens | Stops on their end date |

**What people delete.** Everything else stays until someone deletes it. Administrators delete records in PHAEMA or
its admin site; reports can list records past a date (for example agreements ended more than 15 years ago) to work
from. Deleting a record also deletes the records that belong only to it, and the stored files no other record uses
(after the deletion is saved). Replacing a record's file removes the old one the same way. Files left over from
before this was in place, or from uploads that were never finished, are listed by `./phaema.sh orphan-files` and
removed with `--delete`. Leavers' accounts are made
inactive, not deleted, so their names stay on the records they changed; delete them after the period the council
sets.

**The change log** cannot be changed or deleted through PHAEMA. When entries reach the end of their retention period,
a database administrator removes them in a single transaction that switches the lock off for that transaction only
(the technical manual gives the command). That removal leaves its own trace in the database logs.

**Backups and copies.** Deleting a record in PHAEMA does not remove it from backups already taken. It drops out as
the backups that hold it expire: after 14 nights on the server, and after the host's retention period for
off-server copies. The council's privacy notice and DPIA should say so. Restoring an old backup brings deleted
records back; after a restore, repeat any deletions made since that backup.

## Requests from individuals

PHAEMA holds personal data mainly about tenants and their contacts, guarantors, contractors' staff, departmental
contacts and the council's own users. To answer a request under UK GDPR:

- **Access:** search for the person under Parties, open their record and the agreements, cases and rent
  accounts linked to it, and download what is relevant. The change log shows what was changed about them and by
  whom.
- **Rectification:** correct the record; the change log keeps the old value as evidence.
- **Erasure or restriction:** most PHAEMA data about tenants is kept for contract, legal obligation or public task,
  so erasure often does not apply; the DPO decides. Where it does, delete or anonymise the party and say that copies
  in backups will expire as above.

PHAEMA has no automatic subject access report or anonymisation tool yet.

## Leaving PHAEMA

Because the council already holds the database and files, leaving needs nothing from the PHAEMA project.

1. Decide what the new system needs, and take the exports above, or a full database dump and files archive.
2. Check the export against PHAEMA (counts of properties, agreements and the rent roll), and keep the check.
3. Keep PHAEMA read-only for as long as the council needs (set every user to Viewer), or keep a final backup and the
   PHAEMA version that made it, so it can be restored later to answer an enquiry.
4. When it is no longer needed, have the host delete the installation, its backups and every copy, and confirm the
   deletion in writing (the hosting schedule, section 9, makes this a contract term).

AGPL-3.0 lets the council keep running, changing or handing over PHAEMA without anyone's permission, so a council
can also leave the PHAEMA project but keep the software, with another supplier supporting it.
