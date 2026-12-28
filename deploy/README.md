# Installing PHAEMA on a server

These steps put PHAEMA on the internet with HTTPS, on any VPS running Ubuntu 24.04 (for example IONOS,
OVHcloud or Hetzner). A server with 2 cores and 4 GB of memory is enough for a test site.

## Before you start

1. **Server**: Ubuntu 24.04, with SSH access as root (or a user who can use `sudo`).
2. **Firewall** in the provider's control panel: allow ports 22, 80 and 443.
3. **DNS**: an A record for your chosen name (for example `demo.phaema.co.uk`) pointing at the server's IP
   address. Check from your own computer that `dig +short demo.phaema.co.uk` returns that address.

## Install

Connect to the server (`ssh root@YOUR-SERVER-IP`) and run:

```
curl -fsSL https://raw.githubusercontent.com/phaema/phaema-app/main/deploy/install-server.sh -o install-server.sh
bash install-server.sh demo.phaema.co.uk --demo
```

Leave out `--demo` on a server for real data: it loads the fictional demonstration estate.

The script:

- checks that the domain points at the server;
- installs security updates and turns on automatic updates, the firewall (ufw) and fail2ban;
- adds swap space on servers with less than 6 GB of memory;
- installs Docker and gets the PHAEMA code into `/opt/phaema`;
- writes `/opt/phaema/.env` with a new random database password and secret key (keep this file private);
- builds and starts PHAEMA, with Caddy in front getting a free Let's Encrypt certificate and renewing it;
- sets up a backup every night at 02:30, keeping 14 days;
- sets up security updates for the parts under PHAEMA, at 04:00 on the first Sunday of each month (see below).

Then create your administrator sign-in and open the site:

```
cd /opt/phaema
./phaema.sh admin
```

Add testers under **Administration**, **Users**. Give each their own account and access areas.

## Running it

All commands are run in `/opt/phaema`:

| Task | Command |
|---|---|
| Update to the newest release | `./phaema.sh update` (test sites follow `main`; see `PHAEMA_UPDATE_FROM` in `.env.example`) |
| Fetch security updates now | `./phaema.sh refresh` |
| See whether it is running | `./phaema.sh status` |
| Watch the logs | `./phaema.sh logs` |
| Back up now | `./phaema.sh backup` |
| Restore a backup | `./phaema.sh restore backups/phaema-YYYYMMDD-HHMMSS.sql.gz` |
| Reload the demonstration data | `./phaema.sh demo-data --reset` |
| Reset a test site now | `./phaema.sh reset-demo` |

Backups are in `/opt/phaema/backups`: a database file and a matching files archive for each night. Copy them
off the server regularly, for example with `scp root@YOUR-SERVER-IP:/opt/phaema/backups/* .` from your own
computer. To move to a new server, install there, copy a backup across, and restore it.

## Security updates

Three kinds of update keep the server safe:

| What | How | Restart |
|---|---|---|
| Ubuntu itself | Automatic, every day | Ubuntu tells you when it needs one |
| The parts under PHAEMA: Python, Django and other packages, the database, the Caddy web server | `./phaema.sh refresh`, run automatically at 04:00 on the first Sunday of each month | PHAEMA is away for a minute or two |
| PHAEMA | `./phaema.sh update`, when you choose. It fetches the parts' updates as well | The same |

A refresh makes a backup, builds the new versions while PHAEMA keeps running, then restarts. If PHAEMA does not start,
it goes back to the previous versions. If anything goes wrong it emails the administrators and the addresses in
`PHAEMA_ALERT_EMAILS`, so set up email (below) and keep at least one address there. The log is
`/var/log/phaema-refresh.log`. `./phaema.sh health` says when the parts were last updated, and notes it after 45 days.

It stays within the major versions PHAEMA supports: it will not move you to a new major version of Django or PostgreSQL.
The new versions have not been tested together with your release of PHAEMA, which is why a refresh can undo itself.
Look over the main pages on the Monday after.

To change the day or time, edit `/etc/cron.d/phaema-refresh`. To run it by hand instead, set `PHAEMA_AUTO_REFRESH=False`
in `.env` and run `./phaema.sh refresh` each month, and at once for a critical vulnerability.

**Servers installed before 1.0.0-beta.3:** after updating, run the install script again. It keeps your data and
settings, and adds the monthly job.

## Test sites: resetting every 48 hours

Installing with `--demo` marks the server as a public test site (`PHAEMA_DEMO_SITE=True` in `.env`). Every
page then tells testers that the data is fictional and reset every 48 hours, and a nightly job at 03:00 resets
it once 48 hours have passed. A reset backs up first, wipes everything (including anything testers added),
reloads the demonstration data with today's dates, and puts back every sign-in that is not a demonstration
person, with its password, role and access areas. The record of the last backup and restore test is kept too. Change the interval with `PHAEMA_DEMO_RESET_HOURS` in `.env`.
The log is in `/var/log/phaema-demo-reset.log`. Never set `PHAEMA_DEMO_SITE` on a server with real data.

Visitors can ask for a sign-in with **Request a test account**, linked from the banner and the sign-in page.
Requests are listed under **Administration**, **Test account requests** (tick each one when you have set up the
account), and emailed to the address in `PHAEMA_ACCOUNT_REQUEST_EMAIL`, for example:

```
PHAEMA_ACCOUNT_REQUEST_EMAIL=stuart@phaema.co.uk
```

The email needs the `EMAIL_` settings below. Open requests are kept through each reset.

## Email (optional)

To send reminders, fill in the `EMAIL_` settings in `/opt/phaema/.env` with the council's mail server or a
mail service, then run `./phaema.sh start`.
