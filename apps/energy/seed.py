# SPDX-License-Identifier: AGPL-3.0-or-later
"""The fuels and utilities PHAEMA ships with. Administrators can change them and add their own.

All are in kWh except water. Where a council's bills for oil or pellets are in litres or tonnes, an administrator
changes the unit and enters the kWh in each unit (gross calorific value) from the government's fuel properties
table."""

# code, name, kind, unit, scope
FUELS = [
    ("electricity", "Grid electricity", "electricity", "kWh", "2"),
    ("natural_gas", "Natural gas", "fuel", "kWh", "1"),
    ("gas_oil", "Gas oil (heating oil, red diesel)", "fuel", "kWh", "1"),
    ("burning_oil", "Burning oil (kerosene)", "fuel", "kWh", "1"),
    ("lpg", "LPG", "fuel", "kWh", "1"),
    ("wood_pellets", "Wood pellets", "fuel", "kWh", "1"),
    ("heat_network", "Heat from a heat network", "heat", "kWh", "2"),
    ("water", "Water", "water", "m3", "3"),
    ("solar_pv", "Solar PV generated", "generation", "kWh", ""),
    ("export", "Electricity exported", "export", "kWh", ""),
]


def ensure_fuels():
    from .models import Fuel

    for i, (code, name, kind, unit, scope) in enumerate(FUELS):
        Fuel.objects.get_or_create(code=code, defaults={"name": name, "kind": kind, "unit": unit, "scope": scope,
                                                        "order": i * 10})


def ensure_area():
    """An access area for energy or sustainability officers."""
    from apps.core.models import AccessArea

    area, created = AccessArea.objects.get_or_create(code="energy", defaults={
        "name": "Energy and carbon", "description": "Energy, sustainability or climate officers.",
        "modules": ["energy"], "order": 60})
    return area
