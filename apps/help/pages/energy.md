title: Energy and carbon
section: Key dates
order: 10
summary: Meters on each building, energy and water use from bills and readings, emissions worked out with the government's conversion factors, and the council's figures year by year.
---
# Energy and carbon

The energy and carbon module records the meters on each building and the energy and water they use, and works out
greenhouse gas emissions with the UK Government's conversion factors. It is off until an administrator ticks
**Energy and carbon** in **Module settings**. People need the **Energy and carbon** access area (or to be an
administrator) to open it; find it under **Buildings**, **Energy and carbon**, and on each property page under
**Building management**.

## Meters

On a property's energy page, select **Add a meter** and choose what it measures (grid electricity, natural gas,
oil, LPG, wood pellets, heat from a heat network, water, solar PV generated, or electricity exported), with:

| Field | Means |
|---|---|
| Meter point or serial number | The MPAN for electricity, the MPRN for gas, or the serial |
| Kind | A **main meter** is counted. A **sub-meter** sits behind a main meter: its use is shown but not counted again |
| Who pays | **The council**, **the council, recharged to the tenant**, or **the tenant, directly** |
| Green tariff | Recorded for information only (see below) |
| In use from, removed on | When the meter was fitted and taken out |

A building's page includes the meters on any of its parts, such as its units.

## Recording use

Record use in either of two ways for each meter:

- **From a bill or estimate:** the period, the quantity in the meter's unit, the cost excluding VAT, where it came
  from, and whether it is estimated.
- **From meter readings:** enter each reading with its date. PHAEMA works out the use between each reading and the
  one before. If a reading is lower than the one before (a new meter, or a mistake), no use is worked out for that
  period and PHAEMA says so.

Use that spans two financial years is shared between them by days.

### Importing meters and use

Administrators can import many meters, or a month's or quarter's use for every meter, at once: **Import**, then
**Meters and energy use**. The workbook has two sheets, and either can be left out:

- **Meters:** meter point or serial number, asset reference, fuel, name, kind, who pays, supplier, account and
  dates. A number PHAEMA already has updates that meter.
- **Energy use:** meter point or serial number, from, to, quantity in the meter's unit, cost excluding VAT,
  source and whether it is estimated. A row with the same meter and dates updates that period.

As with every import, choose **Try it first** to see what would happen, with the totals of quantity and cost to
check against the bill or the supplier's file, before importing for real. A supplier's or energy bureau's file in
its own layout can be matched to PHAEMA's columns when you upload it. A period that overlaps use already recorded
for the meter is flagged, so nothing is counted twice.

## How emissions are worked out

- **Conversion factors.** Each financial year uses the government's factors for the calendar year it starts in (the
  year covering most of it), or the latest earlier year PHAEMA has. An administrator imports them once a year from
  **Energy and carbon**, **Conversion factors**: download the year's **flat file** from GOV.UK ("Greenhouse gas
  reporting: conversion factors") and import it. PHAEMA finds each fuel's factors and lists any it could not find, to
  enter by hand. Check the figures against the government's tables. Importing a year again, with **Replace** ticked,
  removes every figure and note that year had first, including any entered by hand, so enter those again.
- **Scopes.** Fuels burnt on site are scope 1; electricity and heat bought in are scope 2; the transmission and
  distribution losses and the "well-to-tank" emissions of producing fuels, and water supply and treatment, are
  scope 3.
- **Electricity at the grid average** (location-based), as the Welsh public sector net zero guide and the LGA's
  greenhouse gas accounting tool expect. A green tariff does not change the figure.
- **Energy used** is the energy bought in, plus electricity generated on site less any exported.
- **Per person** uses each occupier's latest headcount on or before 31 March, from **Space and occupiers**.
- **Per square metre** uses the property's gross internal area (or IPMS 2, on the council's chosen basis), or its
  net area if that is all there is. kg CO2e per square metre counts scopes 1 and 2.
- **Fuel in litres or tonnes.** Fuels are set up in kWh. If the council's bills for oil or pellets are in litres or
  tonnes, an administrator changes the fuel's unit and enters the kWh in each unit (gross calorific value) from the
  government's fuel properties table, under **Administration**, **Fuels and utilities**.

## Targets

An administrator records the council's targets under **Energy and carbon**, **Targets** (in **Edit records**): a
name, the baseline year, the target year, the reduction (100% for net zero), whether it counts scopes 1 and 2 or all
three, and the decision that set it. The estate page shows, for each target, the latest complete year against the
baseline and whether the council is **on track** or **behind**: on track means at or below a straight line from the
baseline to the target.

## Energy-saving works

Record work to save energy or carbon on each building's energy page, under **Energy-saving works**: the kind of
work (LED lighting, insulation, heating controls, heat pump, solar PV and so on), its status (idea, planned,
funded, installed, saving checked, dropped), cost and funding, the expected yearly saving in kWh, £ and tonnes
CO2e, the date installed, and the project or repair job it belongs to.

A year after installation, PHAEMA compares the building's counted meters for the year before and the year after,
and shows the difference. Weather and changes in how the building is used are not allowed for, so treat it as a
guide and record what you conclude under **What the check found**. **Energy and carbon**, **All energy-saving works**
lists them all, with filters and an Excel download.

The annual health check's report includes an energy and carbon section: the last three years' kWh and tonnes, each
target's progress, and the works installed and planned.

## Let buildings

Meters the tenant pays for directly are not in the council's totals: they are shown as a separate group
(downstream leased assets), from figures tenants give. An administrator can include them in **Energy and carbon
settings**. Meters the council pays and recharges are counted.

## The estate page

![The Energy and carbon page for 2025-26](/static/help/energy.jpg)
*The council's buildings for one year, by scope.*

**Energy and carbon** shows, for the financial year chosen:

- tonnes of CO2e for scopes 1, 2 and 3, kWh, kWh per square metre, cost and water;
- a table by fuel;
- year by year, with the change in scopes 1 and 2 against the council's baseline year (set in **Energy and carbon
  settings**);
- the properties with the highest energy use per square metre;
- **gaps in the data:** meters with nothing recorded in the last 90 days, and buildings in use with no meters.

**Download each property's figures** gives the year's figures for every property with meters, in Excel or CSV:
floor area, each fuel, kWh, kWh/m², people and kWh per person, tonnes CO2e by scope, kg CO2e/m², cost, and whether
the year is complete or includes estimates, with let buildings where the tenant pays as their own group. The
dashboard's **Energy and carbon** panel shows meters with nothing recorded in 90 days, and buildings with no
meters.

Figures marked **part year** do not cover every day of the year for every fuel; **includes estimates** means some
use came from estimated bills or readings.

## Annual returns

From the estate page, for the year chosen:

- **Welsh public sector net zero return** (Excel): a workbook laid out like the tabs of the Welsh Government's
  reporting template (site information, grid electricity, heat and fuels, water, renewables), one row for each
  property with meters, with its data tier (metered or estimated). Check each row and copy the figures into the
  template, which applies its own conversion factors. The floor area is the gross area PHAEMA holds: the template
  asks for occupied floor area, so change it where they differ. PHAEMA suggests each site's ownership from its
  tenure and who pays; for buildings let out, choose whether they are let to deliver services or to another public
  body. Sites of 500 m² or less are marked, as the template lets them be reported together.
- **Figures for the LGA greenhouse gas accounting tool** (Excel or CSV): the council's buildings for the year by
  scope and fuel, with the activity (kWh or cubic metres) and tonnes CO2e, for entering into the tool.

Neither is the return itself: an officer checks the figures and completes the return.

## Departments

Two settings in **Energy and carbon settings** (Administration) let departments take part, as they do for headcount:

- **Show departments their buildings' energy:** each department's property liaison, and its read-only contacts, see
  each building's energy use, kWh per square metre and tonnes CO2e for the last three years on their own building
  page.
- **Let departments send meter readings:** property liaisons can **Send a meter reading** from their building page
  on a phone. The reading counts at once; the building's managing surveyor sees **Meter reading from a department
  to check** in My work, and marks it checked or removes it. Readings from departments are marked on the building's
  energy page.

Where a meter already has bills, a supplier's file or an estimate for a period, readings add no use for that period:
they are kept as a check, so nothing is counted twice.

## Worked example

On the test site, **DM-S30 Exampleton Civic Centre** has an electricity meter, a gas meter, a water meter, a solar
PV array and a sub-meter for the staff restaurant. Its page shows each year's kWh, kWh per square metre and
emissions; the restaurant's sub-meter is shown but not counted again. **DM-N04 Northfield Leisure Centre** is let
to a leisure trust that pays its own bills, so its use appears under **Let buildings where the tenant pays**.
**DM-K03 Kingsmere Library**'s gas meter is read each month by the caretaker; its readings stopped some months ago,
so it is listed under **Gaps in the data**.

On the test site, the Housing Services liaison at the civic centre has sent an electricity reading, waiting for the
managing surveyor to check. The demonstration conversion factors are illustrative, not the published government
values.
