# How PHAEMA is run

This page says who looks after PHAEMA, how decisions are made, and what happens to a council's system if the
project's maintainer stops. Councils assessing PHAEMA will want to read it alongside the
[procurement and information governance pack](docs/procurement/README.md).

## Who maintains it

PHAEMA has one maintainer at present: Stuart (stuart@phaema.co.uk), a chartered surveyor (MRICS). He decides what
is merged and when releases are made, and answers security reports.

Much of the code and documentation is written with an AI coding assistant. Every change goes through a pull request,
the automated checks (tests, linting, CodeQL code analysis and dependency audits) and the maintainer's
review before it is merged. Pull requests say when an AI assistant wrote them. Each week an OWASP ZAP scan also
checks the running application, signed out and signed in as each role (a passive scan, not a penetration test).

One maintainer is a risk, and it is recorded as one (R14 in the
[assurance register](docs/procurement/assurance-register.md)). Before release 1.0 the project aims to have a second
maintainer, or a support partner who can take on maintenance, releases and security fixes.

## How decisions are made

- Ideas, problems and requests are raised as [issues](https://github.com/phaema/phaema-app/issues) or by email, and
  discussed in the open where possible.
- What goes into each release is set out in the [roadmap](docs/roadmap.md). Councils taking part in a trial have the
  most say in what comes next.
- Changes are made on a branch and proposed as a pull request. Nothing is merged unless the tests pass.
- Security reports are handled privately, as set out in [SECURITY.md](SECURITY.md).

As more people and councils take part, decisions will move to a small group of maintainers, including at least one
person from a council using PHAEMA. This page will be updated when that happens.

## If the maintainer stops

PHAEMA is built so a council is never stranded:

- The code is open under the [AGPL](LICENSE). Any council or supplier can take a copy, run it, change it and carry it
  on, without anyone's permission.
- A read-only mirror is kept on GitLab (https://gitlab.com/phaema1/phaema-app), so the code does not depend on one
  host.
- Each council runs PHAEMA on its own servers or a hosting service it chooses. It keeps its database, documents and
  backups, and can hand them to any supplier.
- The data is in a standard PostgreSQL database. Every list downloads as Excel or CSV, the REST API is documented,
  and the [backup and recovery guide](docs/backups.md) explains how to copy everything, so another supplier can take
  over or move the data elsewhere. The [data lifecycle](docs/procurement/data-lifecycle.md) covers getting the data out
  and leaving PHAEMA.
- The [technical manual](https://phaema.co.uk/docs/) describes how the application is built and run.

## Contributing

Contributions are welcome from councils, suppliers and individuals. See [CONTRIBUTING.md](CONTRIBUTING.md). There is
no copyright assignment: each contribution is signed off under the Developer Certificate of Origin.
