# Responsibility matrix

Who does what when a council runs PHAEMA. PHAEMA is open-source software, not a hosted service, so most of the
running of it falls to the council or a hosting supplier it contracts. This page separates four parties so a council
can see what it must arrange, and write the hosting part into its contract.

| Party | Who it is |
| --- | --- |
| **Developer** | The PHAEMA project: writes, tests and releases the software, and fixes security problems reported to it |
| **Council (controller)** | The estates or property service that uses PHAEMA, and the council as data controller (its data protection officer, information governance and records management) |
| **Host** | Whoever runs the server: the council's own IT, or a hosting supplier under contract. Where the council hosts PHAEMA itself, the host and council IT are the same team |
| **Council IT** | The council's IT and security function: identity, network, email, security monitoring and incident management |

**R** = responsible (does it), **A** = accountable (owns the outcome), **S** = supports (provides tools, advice or
information), blank = no part. Where the council hosts PHAEMA itself, read Host as Council IT.

| Area | Task | Developer | Council (controller) | Host | Council IT |
| --- | --- | :---: | :---: | :---: | :---: |
| **Identity** | Single sign-on and two-step sign-in in the software | R | | | |
| | Council accounts, groups and conditional access in Entra ID or another identity provider | S | | | R, A |
| | Who gets which role and access area; reviewing access; leavers | S | R, A | | S |
| | The installation superuser account and its two-step sign-in | | A | R | |
| **Network** | Server firewall, HTTPS certificate and web server set-up | S (installer) | | R, A | |
| | DNS, any council firewall, VPN or private network, and allowed addresses | | | S | R, A |
| | Settings in `.env` (host name, secrets, email, connectors) | S (checks) | | R, A | S |
| **Patching** | Security fixes to PHAEMA and its Python packages, as releases | R, A | | | |
| | Installing PHAEMA releases (`./phaema.sh update`) within the support period | | A | R | |
| | Operating system, Docker and database server updates, and the monthly `./phaema.sh refresh` | S (installer) | | R, A | |
| **Backups** | Nightly database and files backup on the server, and the restore-test command | R (software) | | R, A (running it) | |
| | Encrypted copies off the server, kept where and for as long as agreed | | A | R | S |
| | Recovery point and time objectives (RPO, RTO), and the recorded restore test | S | A | R | |
| **Monitoring** | Health checks, security log and alert emails in the software | R | | | |
| | Running `./phaema.sh health --alert` hourly and acting on alerts | | | R, A | S |
| | Uptime monitoring, disk and capacity, and the server's own logs | | | R, A | S |
| | Forwarding logs to the council's security monitoring (SIEM), if wanted | S | | R | A |
| **Incidents** | Fixing vulnerabilities reported to the project (targets in SECURITY.md) | R, A | | | |
| | Detecting and handling a security incident on the installation | S | S | R | A |
| | Personal data breaches: assessing, recording, reporting to the ICO within 72 hours | S | R, A | S | S |
| **Data and retention** | Lawful bases, DPIA, record of processing (templates in this pack) | S | R, A | | |
| | Setting retention periods and carrying out deletion | S (tools) | R, A | S | |
| | Secure deletion of backups and copies at the end of the retention period or on exit | | A | R | |
| | Exporting data on exit (Excel, CSV, Government Property Data Standard, database dump) | S (tools) | A | R | |
| **Assurance** | Automated security testing of every change | R, A | | | |
| | Independent penetration test and accessibility audit before 1.0 | R, A | S | | S |
| | The council's own testing of its installation, and risk acceptance for live use | | A | S | R |
| | Cyber Essentials Plus, ISO 27001, PSN | | | R (its own) | A |
| **Third parties** | GOV.UK Notify, Microsoft 365 and Ordnance Survey agreements, if switched on | S | A | | R |

## Points to put in a hosting contract

When a supplier hosts PHAEMA, the council's contract should say who does each Host task above, and at least the
points below. The [hosting schedule](hosting-schedule.md) is a template that covers them:

- the hosting location (UK or EU) and that disks and off-server backups are encrypted;
- how often backups are copied off the server, where they go, how long they are kept, and who can reach them;
- the recovery point and recovery time the council needs, and how often a restore is tested and recorded;
- how soon PHAEMA security releases and operating system updates are installed;
- uptime, support hours, and how alerts and incidents are passed to the council;
- what happens to the data, backups and copies when the contract ends.

The PHAEMA project does not host installations and holds no council data. It cannot see an installation, so it
relies on the host and the council to report problems.
