# Moving to PHAEMA from another system

A written method for a council moving its property records from another system (a commercial estates package, a
finance system's property module, spreadsheets or an Access database) into PHAEMA. It is for the person leading the
move, usually an estates systems officer working with an administrator, and for the manager who signs it off.

It describes what PHAEMA provides and the order to use it in. The decisions (what to bring across, how far back, who
signs off) are the council's: the parts in **[square brackets]** are for the council to complete. The tools are in
PHAEMA under **Import**, for administrators; how each screen works is in the user manual, section Importing.

## What PHAEMA provides

- **Import templates**: an Excel workbook for each kind of record, with drop-downs, an example row and a Guidance
  sheet.
- **Files as they come from the old system**: if a file's columns are not PHAEMA's, PHAEMA asks which PHAEMA column
  each one fills, or to ignore it. A matching can be saved under a name and is used again for the next file with the
  same columns.
- **A preview** of every row before anything is saved: added, updated or unchanged, with problems that stop the
  import and warnings (such as a possible duplicate) that do not.
- **Control totals**: the number of rows on each sheet and the totals of the rent, amount, value and area columns,
  shown three ways: as the old system reports them (typed in from its own reports), as they are in the file, and as
  PHAEMA holds them after the import.
- **Trial runs**: the file is imported and then undone, so the figures can be checked with nothing saved.
- **An exception report** in Excel: every row with what happened to it, its problems and warnings.
- **Migration runs**: every trial and import is kept with its report, the file's SHA-256 fingerprint (which proves
  which file was used), who ran it and its control totals; an administrator other than the person who ran it signs
  it off.
- **Documents in bulk**: a zip of up to 500 documents with an index saying which record each belongs to.

Importing the same file again is safe: existing records are matched by reference and updated, and empty cells leave
values as they are.

## The stages

### 1. Plan

| Decision | Council's answer |
| --- | --- |
| Which records come across (properties, parties, agreements, rents, service charges, maintenance, valuations, projects, documents) | [ ] |
| How much history: open agreements only, or ended ones too; receipts from which date | [ ] |
| Who extracts the data from the old system | [ ] |
| Who checks each kind of record (normally the surveyor or officer who uses it) | [ ] |
| Who signs off each run (an administrator other than the person running it) | [ ] |
| Who accepts the move as complete, and on what evidence | [ ] |
| The cut-over date, and how long the old system stays readable afterwards | [ ] |
| Where the extracts are kept during the move, and when they are deleted | [ ] |

Extracts from the old system hold personal data (tenants, contacts). Keep them in a place the council's information
governance allows, and delete them when the move is accepted. Record the move in the council's DPIA if it is not
already covered.

### 2. Set up PHAEMA first

Before importing, an administrator sets up what the records refer to: the council's property uses, access areas,
users and their roles, managing surveyors and module settings. Records that name a person (such as a managing
surveyor) are matched to a PHAEMA user, so the users must exist first.

### 3. Extract and map

For each kind of record, take an export from the old system and either:

- copy it into PHAEMA's template, or
- upload it as it is and match its columns to PHAEMA's on screen, saving the matching under a name such as
  "Old system: lease export".

Write down, for each export, the old system's own report that gives its totals (for example "rent roll at
31 March, total passing rent"). These are the figures typed in as control totals.

Where a field has no home in PHAEMA, decide whether to drop it, put it in a notes column, or keep the old system's
report as a document. Record the decision in the mapping log (below).

### 4. Import in order

Records must be imported after the records they refer to. Import in this order:

| Order | Import | Refers to |
| --- | --- | --- |
| 1 | Properties (sites, buildings, units) | Users (managing surveyor) |
| 2 | Parties (tenants, landlords, contacts) | — |
| 3 | Leases and licences, with their breaks | Properties, parties |
| 4 | Land Registry boundaries (INSPIRE index polygons) | Properties |
| 5 | Rent receipts | Agreements |
| 6 | Service charge spending | Service charge schedules |
| 7 | Contractors and components | Properties |
| 8 | Condition surveys | Properties, components |
| 9 | Valuer's returned figures | Properties |
| 10 | Project spending | Projects |
| 11 | Documents (zip with index) | Any of the above |

Agreements' rents are imported as they stand at cut-over. Later rent changes are made on the agreement's rent
schedule, never by import, so that the history is right.

### 5. Trial, check and correct

For each import:

1. Upload the file. If the preview shows problems, nothing can be imported: correct the file (or the old system)
   and upload it again. Repeat until the preview is clean.
2. Type in the old system's figures for the control totals.
3. Select **Trial run first**. Check that each total reads **Matches**. A total that does not match means either a
   value changed on the way in (rounding, or a blank cell that kept a value already in PHAEMA) or the file is not the
   whole of the old system's records.
4. Download the exception report and have the person who uses those records check the warnings, particularly
   possible duplicates, and a sample of rows against the old system. **[Council's sample size, for example 5% of
   rows and every row over £50,000 a year.]**
5. When the trial is right, import the same file for real from the trial's page.

### 6. Sign off

An administrator other than the person who ran the import opens it under **Migration runs**, checks the control
totals and the report, and signs it off with a note of what was checked. Sign-off records the name and date and
cannot be undone. Each migration run keeps the file's fingerprint, so it is clear which file was signed off.

### 7. Cut over

1. Agree a cut-over date and stop changes in the old system, or record them for re-keying.
2. Take the final extracts and repeat stages 4 to 6 with them. Saved matchings make this quicker than the trial.
3. Check the final control totals against the old system's reports at the cut-over date.
4. Have the users who own each kind of record check their own records in PHAEMA.
5. **[Named person]** accepts the move, on the evidence of the signed-off migration runs.
6. Make the old system read-only, keep it **[for how long]**, then retire it and delete the extracts.

Take a backup of PHAEMA (`./phaema.sh backup`) before the final imports and after acceptance.

## Migration log

Keep one log for the whole move, so that a later reviewer can see what was moved and why. A spreadsheet with these
columns is enough:

| Column | What goes in it |
| --- | --- |
| Kind of record | Properties, parties, leases and so on |
| Old system export | The export or report used, and the date it was taken |
| Old system totals | The figures from the old system's own reports |
| Column matching | The saved matching's name, and any fields dropped or put in notes |
| Trial runs | The migration run numbers, and what was corrected after each |
| Final run | Its migration run number and file fingerprint |
| Checked by | The person who checked the records and the sample |
| Signed off by | The administrator who signed it off, and the date |
| Open points | Anything left to correct after cut-over, with an owner |

## Common problems

| Problem | What to do |
| --- | --- |
| A party appears under two spellings ("Smith Ltd", "Smith Limited") | PHAEMA warns about likely duplicates. Correct the file to one spelling before importing; PHAEMA has no way to merge two parties afterwards |
| Two properties at the same address | Warned as a possible duplicate. Check whether they are separate units; give each its own reference |
| Dates in different formats | PHAEMA reads Excel dates and dates written day first (25/03/2026, 25-03-2026, 25 March 2026) or as 2026-03-25. American dates (month first) are read wrongly or refused: convert them before importing |
| A total does not match by pennies | Usually rounding in the old system's report. Note it in the log |
| A total does not match by whole records | The extract is missing records (often ended agreements or a filter in the old report). Take the export again |
| A person named in the file is not found | Add the user in PHAEMA first, or correct the name |
| A document is too large for the zip | Add it on the record's own page (up to 50 MB) |
