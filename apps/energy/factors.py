# SPDX-License-Identifier: AGPL-3.0-or-later
"""Importing a year's conversion factors from the government's flat file ("UK Government GHG Conversion Factors
for Company Reporting", flat format, published by DESNZ each June under the Open Government Licence).

Each part of each fuel's factor is the sum of the matching rows. A row matches on its Level 1, Level 2 and Level 3
names, its column text and its unit, compared without case, spaces or punctuation; a blank part of the pattern
matches anything. The result says which parts were found, so an administrator can check, and enter by hand anything
the file names differently."""
import re
from collections import namedtuple
from decimal import Decimal, InvalidOperation

from django.db import transaction

from .models import Factor, FactorSet, Fuel

Row = namedtuple("Row", "scope level1 level2 level3 level4 column unit ghg value")
Result = namedtuple("Result", "factor_set found missing rows")

# fuel code: {part: [(level 1, level 2, level 3, column text, unit), ...]}
MATCHES = {
    "electricity": {
        "direct": [("UK electricity", "Electricity: UK", "Electricity: UK", "", "kWh")],
        "transmission": [("Transmission and distribution", "T&D- UK electricity", "Electricity: UK", "", "kWh")],
        "well_to_tank": [("WTT- UK electricity", "WTT- UK electricity (generation)", "Electricity: UK", "", "kWh"),
                         ("WTT- UK electricity", "WTT- UK electricity (T&D)", "Electricity: UK", "", "kWh")],
    },
    "natural_gas": {
        "direct": [("Fuels", "Gaseous fuels", "Natural gas", "Gross CV", "kWh")],
        "well_to_tank": [("WTT- fuels", "WTT- gaseous fuels", "Natural gas", "Gross CV", "kWh")],
    },
    "gas_oil": {
        "direct": [("Fuels", "Liquid fuels", "Gas oil", "Gross CV", "kWh")],
        "well_to_tank": [("WTT- fuels", "WTT- liquid fuels", "Gas oil", "Gross CV", "kWh")],
    },
    "burning_oil": {
        "direct": [("Fuels", "Liquid fuels", "Burning oil", "Gross CV", "kWh")],
        "well_to_tank": [("WTT- fuels", "WTT- liquid fuels", "Burning oil", "Gross CV", "kWh")],
    },
    "lpg": {
        "direct": [("Fuels", "Liquid fuels", "LPG", "Gross CV", "kWh")],
        "well_to_tank": [("WTT- fuels", "WTT- liquid fuels", "LPG", "Gross CV", "kWh")],
    },
    "wood_pellets": {
        "direct": [("Bioenergy", "Biomass", "Wood pellets", "", "kWh")],
        "well_to_tank": [("WTT- bioenergy", "WTT- biomass", "Wood pellets", "", "kWh")],
    },
    "heat_network": {
        "direct": [("Heat and steam", "Heat and steam", "District heat and steam", "", "kWh")],
        "transmission": [("Transmission and distribution", "Distribution - district heat & steam",
                          "District heat and steam", "", "kWh")],
        "well_to_tank": [("WTT- heat and steam", "WTT- heat and steam", "District heat and steam", "", "kWh")],
    },
    "water": {
        "direct": [("Water supply", "Water supply", "", "", "cubic metres"),
                   ("Water treatment", "Water treatment", "", "", "cubic metres")],
    },
}


def _norm(text):
    return re.sub(r"[^a-z0-9]", "", str(text or "").lower())


def _header(ws):
    """The header row's number and the columns of interest."""
    for n, row in enumerate(ws.iter_rows(min_row=1, max_row=40, values_only=True), start=1):
        names = [_norm(c) for c in row]
        if "level1" in names and "uom" in names:
            value = next((i for i, c in enumerate(names) if c.startswith("ghgconversionfactor")), None)
            if value is None:
                continue
            col = {key: names.index(key) if key in names else None
                   for key in ("scope", "level1", "level2", "level3", "level4", "columntext", "uom", "ghgunit")}
            year = re.search(r"(\d{4})", str(row[value]))
            return n, col, value, int(year.group(1)) if year else None
    raise ValueError("This does not look like the government's flat file: no row with Level 1, UOM and "
                     "GHG Conversion Factor columns.")


def read_rows(path_or_file):
    from openpyxl import load_workbook

    wb = load_workbook(path_or_file, read_only=True, data_only=True)
    rows, year = [], None
    for ws in wb.worksheets:
        try:
            n, col, value, year_here = _header(ws)
        except ValueError:
            continue
        year = year or year_here
        def get(r, key, col=col):
            return r[col[key]] if col[key] is not None and col[key] < len(r) else ""

        for r in ws.iter_rows(min_row=n + 1, values_only=True):
            if value >= len(r) or r[value] in (None, ""):
                continue
            try:
                amount = Decimal(str(r[value]))
            except InvalidOperation:
                continue
            rows.append(Row(get(r, "scope"), get(r, "level1"), get(r, "level2"), get(r, "level3"),
                            get(r, "level4"), get(r, "columntext"), get(r, "uom"), get(r, "ghgunit"), amount))
        break
    if not rows:
        raise ValueError("No factors were found in the file.")
    return year, rows


def _matches(row, pattern):
    if row.ghg and _norm(row.ghg) not in ("kgco2e", ""):
        return False
    fields = (row.level1, row.level2, row.level3, row.column, row.unit)
    return all(not want or _norm(have) == _norm(want) for have, want in zip(fields, pattern))


def import_file(path_or_file, year=None, published_on=None, replace=False):
    """Create (or, with replace, refill) the factor set for the year. Replacing removes every figure and note the
    year had, so the set holds only what the file gives. Returns a Result."""
    file_year, rows = read_rows(path_or_file)
    year = year or file_year
    if not year:
        raise ValueError("The year could not be read from the file: give it.")
    found, missing = [], []
    with transaction.atomic():
        factor_set, created = FactorSet.objects.get_or_create(year=year)
        if not created and not replace:
            raise ValueError(f"There is already a {year} factor set. Choose to replace it.")
        if published_on:
            factor_set.published_on = published_on
        factor_set.source = "UK Government GHG Conversion Factors for Company Reporting (DESNZ), flat file"
        factor_set.notes = ""  # anything said about the old figures (such as the demonstration note) no longer holds
        factor_set.save()
        factor_set.factors.all().delete()  # only what the file gives; anything not found is entered again by hand
        for fuel in Fuel.objects.filter(code__in=MATCHES):
            parts = {}
            for part, patterns in MATCHES[fuel.code].items():
                total, hit = Decimal("0"), 0
                for pattern in patterns:
                    for row in rows:
                        if _matches(row, pattern):
                            total += row.value
                            hit += 1
                            break  # one row for each pattern
                if hit == len(patterns):
                    parts[part] = total
                    found.append((fuel, part))
                else:
                    missing.append((fuel, part))
            if parts:
                Factor.objects.update_or_create(factor_set=factor_set, fuel=fuel, defaults=parts)
    return Result(factor_set, found, missing, len(rows))


def for_year(year):
    """{fuel id: Factor} from the set for the year, or else the latest earlier set, or else the earliest set."""
    sets = list(FactorSet.objects.order_by("year"))
    if not sets:
        return None, {}
    chosen = next((s for s in reversed(sets) if s.year <= year), sets[0])
    return chosen, {f.fuel_id: f for f in chosen.factors.all()}
