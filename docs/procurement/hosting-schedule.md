# Hosting schedule (template)

A schedule for a council to attach to its contract with a supplier who hosts and runs PHAEMA for it. It turns the
"Host" column of the [responsibility matrix](responsibility-matrix.md) into commitments the council can hold the
supplier to. The parts in **[square brackets]** are for the council and the supplier to agree; suggested values are
given where PHAEMA's own design suggests one. It is a template, not legal advice: the council's procurement and legal
teams decide its final form and how it sits with the main contract.

Where the council hosts PHAEMA itself, the same headings can be used as an internal service agreement with its IT
team.

## 1. The service

1.1 The supplier hosts and operates one installation of PHAEMA for the council, of the release the council chooses,
at **[address, for example estates.council.gov.uk]**, together with a test installation **[yes / no]**.

1.2 PHAEMA is open-source software (AGPL-3.0). The supplier does not own it, and the council may move the
installation to another supplier or in house at any time (section 9).

1.3 The service covers the server, operating system, Docker, the PostgreSQL database, the Caddy web server and
HTTPS certificate, backups, monitoring, installing PHAEMA releases, and first-line support to the council's PHAEMA
administrators. It does not cover the council's use of PHAEMA, its data, or changes to PHAEMA's code unless agreed
separately.

## 2. Location and data

2.1 The installation, its backups and any copies are held only in **[the United Kingdom / the UK or the European
Economic Area]**. The supplier tells the council before any change of location or of any sub-processor.

2.2 The supplier acts as the council's processor under UK GDPR Article 28, under the data processing terms in
**[annex or agreement]**. It processes the council's data only to provide this service.

2.3 Disks holding the database, uploaded files and backups are encrypted at rest.

2.4 The supplier's staff with access to the server or the database are named to the council, have **[BPSS or other
clearance]**, and use their own accounts with multi-factor authentication. Access is logged and the log is given to
the council on request.

## 3. Security

3.1 The server is set up at least as PHAEMA's installer does it (`deploy/install-server.sh`): HTTPS only with HSTS,
a firewall allowing only HTTPS, HTTP (to redirect) and administrative access, the database and application not
reachable from the internet, and automatic operating system security updates.

3.2 Administrative access (SSH) is limited to **[named addresses or a VPN]**, with keys, not passwords.

3.3 The `.env` file and other secrets are readable only by the service and the supplier's named staff, and are never
sent by email or kept in a ticketing system.

3.4 PHAEMA's own checks of a public site's settings pass with no errors (PHAEMA refuses to start otherwise), and any
warnings shown by `./phaema.sh health` or `manage.py check` are put right or reported to the council.

3.5 The supplier holds **[Cyber Essentials Plus / ISO 27001]** covering this service, and gives the council its
certificate each year.

3.6 The supplier allows a penetration test of the installation commissioned by the council, on **[notice period]**
notice, and fixes findings in its part of the service within **[critical: 7 days; high: 30 days]**.

## 4. Updates

4.1 The supplier installs PHAEMA **security** releases within **[5 working days]** of their publication, and other
releases when the council asks, within **[10 working days]**.

4.2 Before each update the supplier takes a backup, and reads the release's **Before updating** notes in
CHANGELOG.md. It tells the council when an update is done and which version is now running (shown in PHAEMA's Help,
"About this installation").

4.3 The supplier keeps the installation on a PHAEMA version that still receives security fixes (see SECURITY.md).

4.4 Operating system, Docker and database security updates are applied within **[14 days]**, or **[72 hours]** for
a critical vulnerability. For the parts inside PHAEMA's containers (Python packages, the database and the Caddy web
server) this means running `./phaema.sh refresh`; the installer runs it once a month.

## 5. Backups and recovery

5.1 The supplier runs PHAEMA's nightly backup of the database and uploaded files, and copies each night's backup off
the server to encrypted storage in the location in 2.1, under a different account from the server's.

5.2 Backups are kept for **[suggested: 14 daily, 8 weekly, 12 monthly]**, then deleted securely.

5.3 Recovery point objective: no more than **[24 hours]** of data lost. Recovery time objective: the service
restored within **[1 working day]** of a failure.

5.4 The supplier runs `./phaema.sh restore-test` at least **[monthly]**, and a full restore onto a separate server
at least **[once a year]**, and gives the council the record of each (time taken, records compared, result).

## 6. Availability and monitoring

6.1 The service is available **[99.5%]** of each month, excluding planned maintenance notified **[5 working days]**
ahead and carried out **[outside 08:00 to 18:00 on working days]**.

6.2 The supplier runs `./phaema.sh health --alert` every hour, with alert emails going to **[the supplier's
service desk and the council's PHAEMA administrators]**, and monitors that the site answers, the HTTPS certificate
renews, and disk, memory and processor use stay within limits.

6.3 The supplier keeps the server's logs for **[90 days]** and, if the council asks, forwards them to the council's
security monitoring.

6.4 The supplier reports availability, alerts, updates, restore tests and incidents to the council
**[monthly]**.

## 7. Support

7.1 Support hours: **[08:30 to 17:00 on working days]**. Contact: **[service desk address and telephone]**.

7.2 Response and fix times:

| Priority | Example | Response | Fix or workaround |
| --- | --- | --- | --- |
| 1 | Service down, or a suspected security breach | [1 hour] | [4 hours] |
| 2 | A main function not working for everyone | [4 hours] | [1 working day] |
| 3 | A fault with a workaround, or one user affected | [1 working day] | [5 working days] |
| 4 | A question or request | [2 working days] | [as agreed] |

7.3 Faults in PHAEMA's own code are reported by the supplier to the PHAEMA project (security problems privately, as
SECURITY.md describes), and the supplier applies the fix when it is released.

## 8. Incidents

8.1 The supplier tells the council's **[named contact and information security team]** of a security incident
affecting the service, or a suspected personal data breach, without undue delay and within **[24 hours]** of
becoming aware of it, so the council can decide within its 72 hours whether to report to the ICO.

8.2 The supplier contains the incident, keeps evidence, and gives the council a written report within **[5 working
days]** saying what happened, what data was affected, and what has been done to stop it happening again.

## 9. Exit

9.1 At the end of the contract, or at any time the council asks, the supplier gives the council within **[10
working days]**: a full database dump, all uploaded files, the `.env` settings (secrets handed over securely), and
the most recent backups.

9.2 The supplier helps the council or its new supplier restore the installation elsewhere and check it, for up to
**[number]** days at **[rate / no charge]**.

9.3 When the council confirms the new installation works, the supplier deletes all copies of the council's data,
including backups and logs, within **[30 days]**, and confirms the deletion in writing.

## 10. Charges

10.1 **[Monthly or annual charge for hosting, support hours, test installation, and any day rate for extra work.]**
There is no licence fee for PHAEMA.
