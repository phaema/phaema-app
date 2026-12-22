# Backup and recovery

How PHAEMA's data is backed up, what the backups hold, how to restore them and how to prove that a restore works.
It is for whoever runs the server (the council's IT team or a hosting supplier) and for the council officer who
needs evidence that the data can be recovered. Who does each task is in the
[responsibility matrix](procurement/responsibility-matrix.md); what a hosting supplier commits to is in the
[hosting schedule](procurement/hosting-schedule.md).

## What has to be kept

A PHAEMA installation's data is in three places. All three are needed to rebuild it.

| What | Where on the server | Backed up by PHAEMA |
| --- | --- | --- |
| The database: every record, the change log, users and settings | The `db` container's volume | Yes, nightly |
| Uploaded and generated files: documents, plans, photos, letters, import reports | `/app/media` in the `web` container | Yes, nightly |
| The settings file `.env`: the secret key, database password, email and connector secrets | `/opt/phaema/.env` | **No**: keep a copy separately (below) |

The application itself is not backed up: it is rebuilt from the PHAEMA release, so note which version is running
(Help, "About this installation").

## The nightly backup

The installer (`deploy/install-server.sh`) sets up a cron job that runs at 02:30 each night:

1. `./phaema.sh backup` writes the database as a compressed SQL dump (`backups/phaema-YYYYMMDD-HHMMSS.sql.gz`)
   and the files as a compressed archive with the same date and time (`backups/media-YYYYMMDD-HHMMSS.tar.gz`), and
   records that a backup was made.
2. `./phaema.sh prune-backups 14` deletes all but the 14 most recent of each.

Backups are in `/opt/phaema/backups`, on the same server. A backup can be taken at any time with
`./phaema.sh backup`, and always should be before an update or a large import.

**Consistency.** The database is dumped first, in a single transaction, so the dump is consistent in itself. The
files are archived straight afterwards, without stopping PHAEMA. A document uploaded in the seconds between the two
is in the files archive but not referred to by the database, which does no harm. A document deleted in those seconds
would be missing from the archive; the restore test (below) reports any record whose file is missing. At 02:30 this
is very unlikely.

**Size.** The database dump is usually small (tens of megabytes even for a large estate). The files archive grows
with the documents held and is usually most of the space: allow at least 15 times the size of `/app/media` for 14
nights, and watch free disk space (the health check warns when it runs low).

## What the council or host must add

PHAEMA's own backups protect against mistakes and software faults, not against losing the server. The host must
also:

- **Copy each night's backup off the server**, to storage under a different account from the server's, in the UK
  (or the location the council has agreed). Storage provider snapshots of the server's disk can be used as well,
  but are not a substitute: they are usually in the same account and region.
- **Encrypt the copies.** PHAEMA's backups are compressed but not encrypted, and hold personal data. Use encrypted
  storage, or encrypt each file before copying it (for example with `age` or `gpg`).
- **Keep copies for the agreed period**, longer than 14 days, for example 14 daily, 8 weekly and 12 monthly, and
  delete them securely when that period ends or the contract ends.
- **Limit who can read them** to the people who run the service, with access logged. On the server, only the account
  that runs `phaema.sh` (normally root) can open the `backups` folder, so a job that copies backups elsewhere must
  run as that account.
- **Keep a copy of `.env`** in the council's password manager or secrets store, not with the backups. Without the
  `SECRET_KEY` a restored installation still works, but everyone is signed out, and outstanding password-reset links
  and tenant and contractor sign-in codes stop working. Without the connector secrets, single sign-on, Microsoft 365 and GOV.UK Notify must
  be set up again.

The recovery point objective (how much data may be lost) and recovery time objective (how quickly the service must
be back) are for the council to set with its host. With nightly backups copied off the server, up to a day's work
can be lost; a shorter recovery point needs the host's database replication or more frequent backups.

## Restoring

**Into the same installation** (for example after a mistake that cannot be put right by hand):

```
./phaema.sh backup                                         # keep today's state first
./phaema.sh restore backups/phaema-YYYYMMDD-HHMMSS.sql.gz  # asks you to type RESTORE
```

This stops PHAEMA, replaces the database with the backup, restarts it, and replaces the files with the matching
files archive if it is there. Everything done since that backup is lost, so tell users first.

**Onto a new server** (after losing the server, or moving host):

1. Install PHAEMA on the new server with the installer, at the same PHAEMA version as the backup, or a later one.
2. Put back the saved `.env` (adjusting the host name if it has changed) and run `./phaema.sh start`.
3. Copy the database backup and its matching files archive into `backups/`, and run `./phaema.sh restore` with
   the database backup.
4. If the backup came from an older PHAEMA version, run `./phaema.sh update`: database changes are applied on start.
5. Point the council's address (DNS) at the new server, then run `./phaema.sh health` and check Help shows the
   expected version.

## Proving a restore works

`./phaema.sh restore-test` restores the latest backup (or one you name) into a **separate** database, without
touching the live one, then compares the two table by table, checks the change log's lock was restored, checks that
every document and photo the restored records point to is in the files archive, and records how long it took and
the result. The health check asks for one at least every three months and reports when the last one was.

Run it:

- after installing, to check backups work at all;
- every month, or as agreed with the host, with that night's backup;
- after any change to the backup arrangements.

A full recovery exercise onto a separate server, following "Onto a new server" above with a copy of the off-server
backup, should be done at least once a year, and before going live. Record the date, the backup used, how long it
took, who did it and anything that went wrong.

PHAEMA's own tests restore a backup on every change to the code (the `restore` job in GitHub Actions), so a backup
taken by a released version is known to restore with that version.

## Who does what in a recovery

| Role | Does |
| --- | --- |
| Council's PHAEMA administrator | Decides whether to restore, and to which backup; tells users; checks the data afterwards |
| Host (council IT or supplier) | Restores the server, `.env` and data; runs the health check and restore test; reports what was lost |
| Council's information governance lead | Decides whether the loss is a personal data breach to record or report |
| PHAEMA project | Advises on faults in PHAEMA itself (stuart@phaema.co.uk) |

## Checks at a glance

| Check | How | How often |
| --- | --- | --- |
| Last night's backup ran | `./phaema.sh health` (problem if older than 26 hours) | Hourly with `--alert` |
| Backup copied off the server | The host's copy job and its log | Daily |
| Restore works | `./phaema.sh restore-test` | Monthly, at least every three months |
| Full recovery onto another server | The steps above, recorded | Yearly and before going live |
| `.env` copy is current | Compare with the server after any settings change | After each change |
