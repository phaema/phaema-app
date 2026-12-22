# Microsoft 365 email and calendar

PHAEMA can send its emails from the council's own shared mailbox (Microsoft 365 stage 2) and keep its key dates in
a shared Outlook calendar (stage 3). Both are optional and off until the steps below are done. With them off,
PHAEMA sends email as before (the server's SMTP settings, and GOV.UK Notify for tenants) and nothing reaches
Microsoft 365.

Single sign-on (stage 1) is separate: see [single-sign-on.md](single-sign-on.md). The same app registration can be
used for all three.

## What it does

**Email from the shared mailbox.** Reminders, account emails, approvals and emails to tenants (demands, sign-in
codes, replies) come from one shared mailbox, such as `estates@council.gov.uk`, and a copy of each is kept in its
Sent Items. When this is on it is used instead of GOV.UK Notify. If Microsoft 365 refuses an email, PHAEMA records
the error and does not quietly send it another way.

**Key dates in a shared Outlook calendar.** Every hour PHAEMA writes the council's key dates to the calendar of one
mailbox, for the next two years: open lease events, case target dates, certificate renewals, remedial actions,
planned maintenance, job target dates and document reviews. Entries are all-day, shown as free, with a link back to
PHAEMA. PHAEMA changes an entry when its date or title changes and removes it when it is done. Anyone the council
gives access to that calendar in Outlook sees the entries. People outside the council do not; they can use their
own calendar feed instead.

**Each person's own feed.** Separately, and without Microsoft 365, anyone can subscribe to their own key dates from
**Calendar** in PHAEMA, in Outlook or any calendar app, and choose which kinds of date to include.

## What PHAEMA can reach

PHAEMA signs in to Microsoft 365 as itself, not as a person. On their own, the Microsoft Graph permissions it needs
(Mail.Send and Calendars.ReadWrite) would let it send as, and change the calendar of, **every** mailbox in the
council. Step 2 limits both to the one shared mailbox using Exchange Online's role-based access for applications.
PHAEMA reads nothing: it sends email and writes the entries it made. It keeps no Microsoft password; the access
token it is given lasts about an hour and is kept only in the server's memory cache.

## Step 1: the council's IT team registers PHAEMA in Microsoft Entra

Skip to step 2 if PHAEMA is already registered for single sign-on and you want to use the same registration.

1. In the Microsoft Entra admin centre open **App registrations**, **New registration**.
2. Name: `PHAEMA`. Supported account types: **Accounts in this organizational directory only**. No redirect
   address is needed for email and calendar (add `https://YOUR-PHAEMA-ADDRESS/login/sso/callback/` if you will
   also use single sign-on).
3. Select **Register**. Note the **Application (client) ID** and the **Directory (tenant) ID**.
4. **Certificates & secrets**, **New client secret**. Note the secret's **Value** (shown once) and when it runs out.
5. Open **Enterprise applications**, find PHAEMA and note its **Object ID**. (This is not the same as the
   application ID.)

**Do not** add Mail.Send or Calendars.ReadWrite under **API permissions**. Granted there, they apply to every
mailbox, and the limit in step 2 would not hold.

## Step 2: limit PHAEMA to the one mailbox (Exchange Online PowerShell)

Choose or create the shared mailbox, for example `estates@council.gov.uk`. An Exchange administrator (Organization
Management role group) then runs:

```powershell
Connect-ExchangeOnline

# Tell Exchange about PHAEMA's app registration (application ID and the enterprise application's object ID)
New-ServicePrincipal -AppId <application-id> -ObjectId <enterprise-app-object-id> -DisplayName "PHAEMA"

# The one mailbox PHAEMA may use
New-ManagementScope -Name "PHAEMA mailbox" -RecipientRestrictionFilter "PrimarySmtpAddress -eq 'estates@council.gov.uk'"

# Send as that mailbox, and write to its calendar, and nothing else
New-ManagementRoleAssignment -Name "PHAEMA send" -App <application-id> -Role "Application Mail.Send" -CustomResourceScope "PHAEMA mailbox"
New-ManagementRoleAssignment -Name "PHAEMA calendar" -App <application-id> -Role "Application Calendars.ReadWrite" -CustomResourceScope "PHAEMA mailbox"

# Check: InScope should be True for the shared mailbox and False for anyone else's
Test-ServicePrincipalAuthorization -Identity <application-id> -Resource estates@council.gov.uk
Test-ServicePrincipalAuthorization -Identity <application-id> -Resource someone.else@council.gov.uk
```

Changes can take up to an hour to apply. Leave out the calendar assignment if only email is wanted. To use a
different mailbox's calendar, add it to the scope's filter (`-or PrimarySmtpAddress -eq '...'`) and set
`PHAEMA_M365_CALENDAR_MAILBOX` below.

## Step 3: the installer adds the settings to PHAEMA

In the server settings file (`/opt/phaema/.env`), then restart PHAEMA (`./phaema.sh start`):

```
PHAEMA_M365_TENANT_ID=<directory-tenant-id>
PHAEMA_M365_CLIENT_ID=<application-id>
PHAEMA_M365_CLIENT_SECRET=<secret value>
PHAEMA_M365_MAILBOX=estates@council.gov.uk
# Optional: a different mailbox for the shared calendar
PHAEMA_M365_CALENDAR_MAILBOX=
```

If single sign-on uses the same registration, the first three can be left blank: PHAEMA then uses the single
sign-on client ID and secret, and reads the tenant from `PHAEMA_SSO_ISSUER`. The client secret is never shown in
PHAEMA. Put a reminder in the IT team's diary for when it runs out.

## Step 4: an administrator tries it, then switches it on

1. Open **Settings, Microsoft 365** (`/settings/microsoft-365/`). It shows what the installer set (the secret only
   as "Set") and whether each option is on.
2. Select **Send me a test email**. It goes from the shared mailbox to your own address even with the option off.
   If Microsoft 365 refuses, the page shows why; most often the step 2 assignment has not applied yet, or the
   permission was added in Entra instead.
3. In **Administration, Module settings**, under **Microsoft 365 email and calendar**, tick **send emails from the
   council's Microsoft 365 mailbox** and, if wanted, **put key dates in a shared Outlook calendar**. Each takes
   effect at once.
4. Back on the Microsoft 365 page, **Update the calendar now** writes the entries straight away instead of waiting
   for the next hour. On a large estate the first update is spread over a few hours (400 changes an hour).
5. In Outlook, give the people who need it access to the shared mailbox's calendar.

To stop, untick the options. Entries already in the calendar stay until someone deletes them in Outlook.

## Trying it on a small Microsoft 365 account first

Any Microsoft 365 Business account with Exchange Online will do, such as the developer's own:

1. Create a shared mailbox (Microsoft 365 admin centre, **Teams & groups**, **Shared mailboxes**), for example
   `phaema-test@yourdomain`. Shared mailboxes need no licence.
2. Do steps 1 to 3 against that mailbox, on a test PHAEMA (`./phaema.sh` on a Mac, or the test site).
3. Send the test email, then switch on email and ask PHAEMA for a sign-in code on the tenant portal demo account:
   the code should arrive from the shared mailbox.
4. Switch on the calendar, select **Update the calendar now**, and open the shared mailbox's calendar in Outlook.
   Change a case's target date in PHAEMA, update again, and check the entry moved.
5. Check the limit: `Test-ServicePrincipalAuthorization` should show your own mailbox as out of scope.

## For the technical manual

- Code: `apps/connectors/graph.py` (token and calls), `apps/connectors/mail.py` (the email backend, chosen for
  each batch), `apps/connectors/outlook.py` (calendar sync, run from `daily_tasks`), `apps/core/keydates.py` (the
  key dates shared with each person's feed).
- Tests: `apps/connectors/test_m365.py`. Microsoft Graph is never called in the tests.
