# Making a PHAEMA release

Councils update from numbered releases, not from whatever is on `main`. Each release has a tag, a GitHub release
with notes, and an entry in [CHANGELOG.md](../CHANGELOG.md).

## Numbering

`MAJOR.MINOR.PATCH`, as in [semantic versioning](https://semver.org/):

- **Patch** (0.10.1): fixes only, no migrations that change data, nothing to do but update.
- **Minor** (0.11.0): new features. Below 1.0 a minor release may also need action when updating; say so under
  **Before updating**.
- **1.0.0**: the first version a council runs live, after the independent security test. Betas are
  `1.0.0-beta.1` and so on.

## Steps

1. Make sure `main` is green: tests, coverage minimum, Ruff, CodeQL and the dependency check.
2. Move the **Unreleased** entries in `CHANGELOG.md` under a new heading with the number and date. Keep
   **Before updating** at the top of the entry if anything needs action.
3. Set `PHAEMA_VERSION` in `phaema/settings.py` to the same number.
4. Check the documents in [docs/procurement/document-control.md](procurement/document-control.md) against the
   release, and update the release they describe and the review date there.
5. Merge those changes in one pull request titled `Release 0.10.0`.
6. Tag the merge commit and push the tag: `git tag -a V0.10.0 -m "PHAEMA 0.10.0"` then `git push origin V0.10.0`. Tags use a
   capital V, as `V0.9.0` and `V0.10.0` do.
7. On GitHub, create a release from the tag. Paste the changelog entry as the notes.
8. Update the test site, then tell early adopters (mailing list or user group) with a link to the notes.

## Support periods

How long each release gets security fixes is in [SECURITY.md](../SECURITY.md#supported-versions). When a release
comes out, update the table there in the same pull request: the new version becomes current, and the previous one
gets fixes for critical and high-severity problems for three months (while below 1.0).

## Security fixes

A fix for a reported vulnerability goes out as a patch release as soon as it is ready, with a short note in the
release and in SECURITY.md once councils have had time to update. The reporter is credited if they agree.

## What each release runs on

| Part | Version | Notes |
| --- | --- | --- |
| Python | 3.12 | In the application image (`python:3.12-slim-trixie`, Debian 13) |
| Django | 5.2 (long-term support) | Security fixes from the Django project until April 2028; PHAEMA moves to the next long-term release before then |
| PostgreSQL with PostGIS | 17 with PostGIS 3 | In the database image (`docker/db`); every change is tested on PostgreSQL 17 with PostGIS 3.5 |
| GDAL, Tesseract | As in Debian 13 | Checked by the image build on every change |
| Python packages | Pinned to a range in `requirements.txt` | Checked against known vulnerabilities on every change (pip-audit); Dependabot proposes updates monthly |

A council running PHAEMA without Docker should use the same major versions. A new major version of PostgreSQL is
adopted in a minor release, with the steps to move the database under **Before updating**.

## Updating an installation

**When.** Install a patch release (0.10.1) soon after it comes out, and a security release within days: they change
nothing that needs action. Plan a minor release (0.11.0): read its **Before updating** notes, update the test site
first if there is one, and pick a quiet time, as PHAEMA is unavailable for a few minutes while it restarts and
applies database changes. Stay on a version that still gets security fixes (SECURITY.md).

**How.** Take a backup, update, and check:

```
./phaema.sh backup
./phaema.sh update
./phaema.sh health
```

`./phaema.sh update` goes to the newest release (the newest `V` tag), rebuilds the image and applies any database
changes on start. Help, "About this installation" then shows the new version, and the commit and time it was built.
It does nothing if the installation is already on the newest release, and refuses to go back to an older release if
the installation runs newer code (for example a site that has been following `main`), because the database may
already have changes that release does not know. To go to a particular release, use `git fetch --tags`,
`git checkout V0.10.1` and `./phaema.sh start`.

Test sites follow `main` instead: `PHAEMA_DEMO_SITE=True` makes that the default, and `PHAEMA_UPDATE_FROM=main` or
`releases` in `.env` (or `./phaema.sh update --main` or `--release` once) chooses either way.

**Skipping releases.** Each release is tested by upgrading a copy of the previous release, with its demo data, to
the new one (the `upgrade` job in GitHub Actions). Updating across several releases at once should work, because
database changes are applied in order, but it is not tested: when more than one minor release behind, update one
minor release at a time and read each one's **Before updating**.

**Going back.** Database changes are applied forwards only. To go back to the previous version, restore the backup
taken before updating (`./phaema.sh restore`, see [backup and recovery](backups.md)) and check out the previous
release's tag; anything entered since the update is lost. That is why the backup comes first. A patch release can
usually be reversed by checking out the previous tag alone, because it makes no database changes that alter data.
