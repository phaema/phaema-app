title: Users and roles
section: Running PHAEMA
order: 1
summary: What administrators, surveyors and viewers can do, and how to add users.
---
# Users and roles

Everyone who uses PHAEMA has a user account, one **role** and one or more **access areas**. The role decides what
they can change. The access areas decide which optional modules they can open (see [Access areas](#access-areas)).
Anyone with a role can see the core of PHAEMA: properties, leases, events, cases and documents.

| | Administrator | Surveyor | Contributor | Viewer |
|---|---|---|---|---|
| See the core of PHAEMA, run reports | Yes | Yes | Yes | Yes |
| Download reports and lists | Yes | Depends on [level](#surveyor-levels) | If the council allows it | If the council allows it |
| Start cases and work on them | All | Their own, or on properties they manage | No | No |
| Add notes, documents and emails to cases | All | As above | Cases they are added to | No |
| See confidential case notes | Yes | Cases they own | No | No |
| Change properties | All | Those they manage | No | No |
| Change leases, breaks, rents, documents and events | All | On properties they manage | No | No |
| Change parties' details | Yes | Yes | No | No |
| Titles, INSPIRE boundaries, settings | Yes | No | No | No |
| Import from spreadsheets | Yes | Receipts and service charge spending, in the Finance area | No | No |
| Raise rent, credit notes and finance exports | Yes | In the Finance area | No | No |
| Add users and give roles | Yes | No | No | No |
| Change ready-made reports | Yes | No | No | No |

A surveyor **manages** a property when they are its managing surveyor. They can change the agreements that include
that property and the events on those agreements.

**Contributors** are colleagues outside the estates team, such as the legal officer, who work on particular
cases. Add them to a case in its **People** section.

Someone who can sign in but has no role sees a "no access" page until an administrator gives them one.

## Surveyor levels

Each surveyor is at one of three levels, for example junior, surveyor and senior. The council gives the levels its own
names and decides what each can do. Levels never change which records a person sees, or which properties they work on.

**To name the levels and set what they can do**, an administrator opens **Administration**, **Surveyor levels**. All three are
on one page: change the names and ticks, then select **Save**. To begin with:

| | First: Junior Surveyor | Second: Surveyor | Third: Senior Surveyor |
|---|---|---|---|
| Download reports and lists | No | Yes | Yes |
| Share reports with everyone | No | Yes | Yes |
| Add agreements and change their terms | No | Yes | Yes |
| Record outcomes of reviews, breaks, options and expiries | No | Yes | Yes |
| Share with tenants | No | Yes | Yes |
| Give out their team's work | No | No | Yes |
| Works orders without approval, up to | £0 | The council's limit | The council's limit |
| Approve orders, up to | £0 | The council's limit | The council's limit |

![The three surveyor levels on one page](/static/help/levels.jpg)

**To set a person's level**, open their user record and choose it under **Staff details**. Everyone starts at the second.
The person sees the name of their level beside their own name at the top of each page.

- **Download reports and lists** covers Excel and CSV files of records, finance exports, and Word reports on the whole estate
  such as the pipeline and the board report. Everything is still there on screen. A finance officer who sends exports to
  finance needs a level with this ticked.
- **Add agreements and change their terms** covers rent, term, breaks, dealings, deposits and who demands go to. Without it,
  a surveyor can still add notes, documents and dates to agreements on the properties they manage, and start cases.
  An administrator makes the changes, or another surveyor who manages one of the agreement's properties.
- **Record outcomes**: without it, a surveyor prepares the review or break on the case, and their supervisor or an
  administrator records it on the event's page. The supervisor's own level must include it.
- **Share with tenants** covers documents in the tenant portal and giving tenants portal accounts. Anyone who works on the
  agreement can stop sharing a document, or stop an account.
- **Works orders without approval**: type an amount for the level. **0** means every order with a price needs the supervisor's
  approval. Leave it blank to use the council's limit in **Module settings**. An emergency can still be ordered at once
  without an estimate; its final cost then needs approval. Once someone has ordered work within their own limit, a
  colleague with a lower limit can finish the job up to that amount.
- **Approve orders, up to**: the largest order someone at this level can approve for the people they supervise. Left blank, it
  is the same as they can order without approval. **Set it for the level of whoever approves large orders**, such as £50,000
  for the head of estates. An order above a supervisor's amount goes to their own supervisor, and so on up. If nobody in the
  line can approve it, it goes to the administrators.
- **Give out their team's work**: see [below](#giving-out-your-teams-work).
- Letters, site visit sheets, a report on one property and documents stored in PHAEMA are always open: they are everyday
  work.
- Stopping downloads limits copying in bulk. It cannot stop someone copying or printing what is on their screen.
- For contributors and viewers there is one setting, in **Module settings**, **Security**.

## Giving out your team's work

Surveyors whose level allows it can pass work between themselves and the people they supervise. On **My work**, select
**Give work to your team**, or choose a person under **Show the work of** and select **Give some of this work to someone
else**. Tick the open cases, case tasks, agreement events and repairs to pass on, choose who to give them to, and select
**Give out work**. Every change is in the [change log](change-log.md).

![Giving out some of a colleague's work](/static/help/give-work.jpg)

- The managing surveyor of the property stays the same. An administrator changes that, or uses
  [Hand over work](#handing-over-work) to move everything a person holds.
- A case with confidential notes is not listed: only its owner or an administrator can pass it on.
- Repairs can go only to people whose access areas include maintenance.

## Portfolio managers

A surveyor or administrator can also be the **portfolio manager** for one or more portfolios: they report on the portfolio
and are the contact for the departments it serves, while other surveyors manage the properties. It is set on the
portfolio, not on the user record, and gives no rights to change anything. See
[Portfolio managers](properties.md#portfolio-managers).

## Access areas

Not everyone needs every module. Access areas are named groups that open the optional modules. A person can be in
more than one, and administrators can always open everything the council has switched on.

| Area | Opens | Typical people |
|---|---|---|
| Estates | Rent, arrears and service charges for their own patch (below) | Surveyors, Head of Estates |
| Finance | Rent ledger, all rents payable, service charges, asset valuation, and maintenance to read. Surveyors in Finance can raise rent, credit notes and finance exports, approve service charge budgets and import receipts | Finance officers |
| Maintenance and compliance | Maintenance and compliance | Building and facilities staff |
| Valuation | Asset valuation | Internal valuers |
| Legal | Nothing beyond the core; contributors work on the cases they are added to | The legal team |

Put finance officers in Finance but not Estates, so their **My work** shows the rent and service charge tasks. A surveyor
or head of estates in both keeps the surveyor's My work, and can still raise rent.

Tick a person's areas on their user record, under **Access areas**. Administrators can change what each area opens
under **Administration**, **Access areas**. When access areas arrived, everyone was put in all of them, so nothing
disappeared; narrow each person's access from there.

If someone opens a module their areas do not include, even by typing its address, PHAEMA refuses and tells them to
ask an administrator. Menus, dashboards, reports, the change log and
**Edit records** only show what they can open. In Edit records and the change log, that means people who can open the
whole module, not only their own patch.

**Their own patch.** People in the Estates area see rent, arrears and service charges, and every surveyor sees rents
payable, for:

- the properties they manage, and every part of them;
- the properties managed by everyone below them in the supervision chain, so a Head of Estates sees their whole
  team's, and the director above them sees all of that too;
- the patch of anyone they are covering for (below);
- the properties in any portfolio they are [portfolio manager](properties.md#portfolio-managers) or deputy for, to see
  but not to change.

A lease over several properties appears for every surveyor whose patch includes one of them. Properties with no
managing surveyor appear only for Finance and administrators. Demand runs and finance exports need the whole rent
ledger.

Changes to a person's areas are recorded in the [change log](change-log.md).

## Cover for absence

While someone is away, another person can cover their patch. Administrators can arrange cover for anyone;
supervisors for anyone in their supervision chain. Use **Arrange cover for absence** on My work, or the link on
Hand over work.

Choose who is away, who is covering, and the first and last days. The person covering sees the absent person's
patch as their own until the end of the last day, then it stops automatically. **End now** stops cover early,
and **Cancel** removes cover that has not started. Cover is recorded in the change log.

Cover adds what someone can see; it does not move work. To move properties, cases and tasks, use Hand over work.

## Two-step sign-in

Two-step sign-in (multi-factor authentication) protects an account if someone learns its password. After the
password, PHAEMA asks for a 6-digit code from an authenticator app on the person's phone, such as Microsoft
Authenticator, Google Authenticator, FreeOTP or Aegis. Codes change every 30 seconds and each works only once.

**To set it up**, select **Two-step sign-in** at the top of any page, then **Set up two-step sign-in**. Scan the QR
code with the app (or type the key it shows) and enter the code the app gives. PHAEMA then shows ten **recovery
codes**. Each one signs you in once without your phone. Save them somewhere safe, such as a password manager:
they are not shown again. From the same page you can make new recovery codes, which cancels the old ones.

**Who must use it** is a council setting under **Administration**, **Module settings**, **Security**:

- **Required for administrators** (the default): administrators and superusers must set it up the next time they
  sign in, before they can do anything else.
- **Required for everyone**: every user must set it up.
- **Optional for everyone**: anyone may turn it on for themselves.

It is never required on a public test site. People it is required for cannot turn it off themselves.

**Too many wrong codes.** After 10 wrong codes in 15 minutes (your council can change these limits), PHAEMA pauses codes
for the account, and refuses even the right one until the time has passed. If that happens and you were not entering
codes, someone may know your password: change it and tell an administrator.

**Lost phone.** An administrator opens **Administration**, **Users**, ticks the person, and chooses **Reset two-step
sign-in (lost phone)** from the actions list. The person then sets it up again. Only superusers can reset a
superuser. Turning two-step sign-in on, off and resetting it are recorded in the [change log](change-log.md).

**The API.** People with two-step sign-in cannot use the API with only their username and password; they use it
from a signed-in browser. Other systems use [API tokens](#api-tokens).

## API tokens

Other systems (a GIS server, a finance or reporting tool, a script) reach PHAEMA's API with an API token, not with
a person's password. Only administrators make and cancel tokens, in **Administration**, **API tokens**.

To make one, select **Add API token** and fill in:

- **Name:** what it is for, such as "GIS layers for QGIS".
- **Acts as:** the account the token works for. It can never do more than that account's role allows. For a system
  that only reads, make a separate account with the Viewer role, such as "gis.service", and choose that.
- **Access:** **Read only**, or **Read and change** for a system that updates records.
- **Parts of the API:** tick only what the system needs (properties, titles, leases and licences, parties). Leave
  all unticked for every part.
- **Ends on:** the last day it works, at most two years ahead (a year is suggested).

Select **Save**. The token is shown **once**: copy it and give it to the person setting up the other system through
your password manager, not by email or chat. PHAEMA keeps only a scrambled copy, so it cannot show it again. If it
is lost, cancel the token and make another.

**Cancelling.** Tick the token in the list and choose **Cancel the selected tokens**. It stops working at once.
Cancelled tokens stay in the list so the change log can be traced; they cannot be deleted.

**What is recorded.** The list shows when each token was last used and from where. Changes made with a token
appear in the [change log](change-log.md) under the account it acts as, with "API token" and its name. Making,
renaming and cancelling tokens are recorded too. A token also stops when its account is closed, loses its role or
reaches its access end date. A month before a token ends, the administrator who made it sees it under **Coming up** on their
dashboard, to make a new one in time.

**Signing in to the API with a password** is off. Your IT team can switch it on
(`PHAEMA_API_PASSWORD_SIGN_IN`) for older scripts while they move to tokens; it never works for accounts with
two-step sign-in.

## Signing in with your council account

If your council has turned on single sign-on, the sign-in page has a **Sign in with Microsoft** button (the name
may differ). Select it and sign in as you do for email: your council's own password and security checks apply, so
PHAEMA does not ask for a two-step code as well. People outside the council, such as consultants, valuers and
solicitors, either sign in below the button with a PHAEMA password, or use the button if the council has given
them a guest account.

**For administrators.** Single sign-on works with Microsoft 365 (Entra ID) and other OpenID Connect services. Your
IT team and the installer set it up first: see `docs/single-sign-on.md` in the PHAEMA code. Then, in **Manage
data**, **Module settings**, **Single sign-on**:

| Setting | What it does |
|---|---|
| Sign in with the council's own accounts | Shows the button. People are matched to their PHAEMA account by email address the first time they use it, so check each account has the person's work email address. |
| Who can still sign in with a PHAEMA password | *Only people without a council account, and administrators as a fallback* (the default): once someone has used the button, their PHAEMA password stops working. *Anyone*: both work. Administrators and the superuser can always use a PHAEMA password, in case the council's sign-in service is unavailable. |
| Create a PHAEMA account at first council sign-in | Off: only people you have added can sign in. On: anyone the council's service lets through gets an account, but sees nothing until they have a role. |

**Roles from groups.** Under **Administration**, **Sign-in group mappings**, you can give everyone in one of the
council's groups a role, an access area or both. PHAEMA applies this each time a person signs in: they gain what
their groups give and lose what groups they have left gave. Roles and access areas that no mapping mentions stay
as you set them. Changes are in the [change log](change-log.md).

**Leavers.** When IT closes a person's council account they can no longer sign in. Someone already signed in stays
so until their session ends, so still use [Hand over work](#handing-over-work) to stop access at
once and move their work. Close outside consultants' accounts in PHAEMA yourself when their work ends.

**Unlinking.** To connect a person to a different council account, open them in **Administration**, **Users**, tick
**Delete** in the **Council sign-in** box and save.

## Adding a user

Administrators: select **Administration**, then **Users**, then **Add user**. Set a username and a starting password,
add their name and email address, and choose one **Role**. Choose their [access areas](#access-areas) as well. After you
save, PHAEMA says if the role, email address or access areas are missing. Their email address is used for
[reminders](reminders.md).

People can **sign in with their email address or their username**. Give each person their own email address: if
two accounts share one address, neither can sign in with it and both must use their usernames.

**Forgotten passwords.** People reset their own password from **Forgotten your password?** on the sign-in page.
PHAEMA emails a link, valid once and for one hour, to the address on their account, so the account needs a
correct email address and the site needs [email set up](reminders.md). The page never says whether an account
was found, closed accounts get no email, and a reset does not switch off two-step sign-in. Where PHAEMA cannot
send email, set a new password for the person in **Administration**, **Users**.

![Administration](/static/help/admin.jpg)
*Administration, where administrators add users and change settings.*


## Outside users

Consultants, contractors, tenants' agents and other people who are not council staff can be given a PHAEMA
account for a limited time. On their user record, under **Staff details**, tick **Outside user** and add their
**organisation**. Leave **Access ends** blank and PHAEMA fills it in from **Module settings**, **Security**
("outside users' access lasts", six months to start with), or enter a date. Council staff can also be given an
access end date, for example a temporary post.

- The person can sign in up to and including the end date. From the next day, sign-in with a password, the
  council's own account or the API is refused, and anyone still signed in is signed out at their next click and
  told why.
- In their last 14 days, they see a notice at the top of every page.
- Each night the account is closed (Active unticked), and the change log records why.
- The users list shows outside users, their organisation and end date, and can be filtered to them.

To extend someone's access, change the date (and tick **Active** again if the account has already been closed).
Give outside users the narrowest role and [access areas](#access-areas) their work needs.

## Supervisors

Each surveyor needs a **supervisor and approver**, who approves their recommendations on [cases](cases.md#approvals).
On the user record, under **Staff details**, choose the supervisor and add a job title. The supervisor can be a
surveyor or an administrator, but nobody can approve their own work. The users
list shows each person's supervisor, and the dashboard tells administrators about any surveyor without one.

To stop someone using PHAEMA, untick **Active** on their user record rather than deleting it, so their name stays
on the records they changed. Hand their open work to colleagues first, as below.

## Handing over work

When someone leaves, changes job or a new starter takes over part of a patch, administrators can move their work
in one step with **Hand over work** in the menu (also linked from each user record).

![Hand over work](/static/help/hand-over.jpg)
*Handing over Lena Chen's work to Rob Baker in the demonstration data.*

1. Choose who the work comes **from**, who it goes **to**, and optionally **Only work on** one estate, site or
   building to hand over just that part of their patch.
2. Select **Show their work**. PHAEMA counts what they hold: properties they manage, open cases they own, case
   tasks not yet done, case approvals waiting for them, open cases they contribute to, lease events assigned to
   them, maintenance jobs they own, works orders waiting for their approval, valuation audit queries, projects they lead, their places on
   project teams, project tasks and risks they own, portfolios they manage or are deputy for, and the staff they supervise.
3. For each kind of work, keep the person you chose, pick someone else, or choose **Leave with** to keep it where
   it is. Properties, cases and approvals can only go to surveyors and administrators, and maintenance jobs and valuation
   queries only to people whose access areas open those modules; contributors can also take
   over case contributions and project team places, tasks and risks.
4. For a leaver, tick **Also stop them signing in**. Then select **Hand over work**.

Closed cases, stopped or closed projects, completed tasks and past approvals keep the original names, so the history stays true. Every record
moved is listed in the [change log](change-log.md) under your name. To undo a hand-over, hand the same work back.
If the person is also an internal valuer, change the valuer record under **Administration**, **Valuers**.
