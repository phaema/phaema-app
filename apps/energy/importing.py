# SPDX-License-Identifier: AGPL-3.0-or-later
"""Importing meters and energy use: a council's meter list, and bills or a supplier's or bureau's file of use for
each meter and period. Through the import hub, so each file can be tried first, with control totals of the
quantities and costs."""
from apps.imports.engine import Column, Sheet, Workbook, to_date
from apps.properties.models import Property

from .models import Consumption, Fuel, Meter


def _fuel(text):
    t = text.strip().lower()
    found = Fuel.objects.filter(code__iexact=t.replace(" ", "_")).first() or Fuel.objects.filter(name__iexact=t).first()
    if found is None:
        names = ", ".join(Fuel.objects.filter(active=True).values_list("name", flat=True))
        raise ValueError(f"no fuel called {text} in PHAEMA. Use one of: {names}.")
    return found


def _meter(text, context=None):
    """The meter with this meter point or serial number, or one made earlier in the same file."""
    ref = text.strip()
    found = list(Meter.objects.filter(reference__iexact=ref)[:2])
    if len(found) > 1:
        raise ValueError(f"more than one meter has the number {ref}: give each meter its own number.")
    if found:
        return found[0]
    if context is not None and ref.lower() in context.get("new_meters", set()):
        return ref  # made by the Meters sheet in this file: found again when saving
    raise ValueError(f"no meter with the number {ref} in PHAEMA. Add it on the property's energy page, or on "
                     "the Meters sheet of this file.")


class MeterSheet(Sheet):
    name, label, model, reference_field = "Meters", "Meters", Meter, "reference"
    deferred_kinds = ("property_ref",)
    columns = [
        Column("Meter point or serial number", "reference", required=True, example="1200012345678",
               guidance="The MPAN for electricity, the MPRN for gas, or the meter serial. A row with a number "
                        "PHAEMA already has updates that meter."),
        Column("Asset reference", "property", "property_ref", required=True, example="DM-S30",
               guidance="The property the meter serves, by its asset reference in PHAEMA."),
        Column("Fuel", "fuel", "fuel", required=True, example="Grid electricity",
               guidance="One of the fuels and utilities in PHAEMA, such as Grid electricity, Natural gas or "
                        "Water."),
        Column("Name", "name", required=True, example="Main incomer"),
        Column("Kind", "kind", "choice", example="Main meter (counted)"),
        Column("Who pays", "paid_by", "choice", example="The council"),
        Column("Supplier", "supplier", example="Example Energy"),
        Column("Account number", "account", example="ACC-0001"),
        Column("Half-hourly or smart", "half_hourly", "bool", example="Yes"),
        Column("Green tariff", "green_tariff", "bool", example="No"),
        Column("In use from", "installed_on", "date", example="01/04/2023"),
        Column("Removed on", "removed_on", "date"),
        Column("Notes", "notes"),
    ]

    def find(self, values):
        ref = values.get("reference", ("", ""))[0].strip()
        if not ref:
            return None
        found = list(Meter.objects.filter(reference__iexact=ref)[:2])
        if len(found) > 1:
            raise ValueError(f"more than one meter has the number {ref}.")
        return found[0] if found else None

    def convert(self, column, text, raw):
        if column.kind == "property_ref":
            return text.strip()
        if column.kind == "fuel":
            return _fuel(text)
        return super().convert(column, text, raw)

    def check(self, obj, values, deferred, result):
        ref = deferred.pop("property", "")
        prop = Property.objects.filter(reference__iexact=ref).first() if ref else None
        if prop is None:
            result.errors.append(f"Asset reference: no property {ref} in PHAEMA.")
        elif obj.property_id != prop.pk:
            if obj.pk:
                result.changed.append("Asset reference")
            obj.property = prop
        if not obj.pk:
            self.context.setdefault("new_meters", set()).add(obj.reference.strip().lower())
        result.reference = f"{obj.reference} {ref}"

    def clean_exclude(self, obj):
        return [] if obj.property_id else ["property"]


class UseSheet(Sheet):
    name, label, model, reference_field = "Energy use", "Energy use", Consumption, "meter"
    deferred_kinds = ("meter_ref",)
    columns = [
        Column("Meter point or serial number", "meter", "meter_ref", required=True, example="1200012345678",
               guidance="The meter's number as recorded in PHAEMA (or on the Meters sheet of this file)."),
        Column("From", "period_from", "date", required=True, example="01/04/2026"),
        Column("To", "period_to", "date", required=True, example="30/04/2026",
               guidance="The last day of the period. A row with the same meter, from and to dates updates that "
                        "period; otherwise it is added."),
        Column("Quantity", "quantity", "decimal", required=True, total=True, example="21500",
               guidance="In the meter's unit: kWh for energy, cubic metres for water."),
        Column("Cost (£, excluding VAT)", "cost", "decimal", total=True, example="5805.00"),
        Column("Source", "source", "choice", example="Supplier or bureau file"),
        Column("Estimated", "estimated", "bool", example="No"),
        Column("Notes", "notes"),
    ]

    def duplicate_key(self, values):
        return tuple(values.get(f, ("", ""))[0].strip().lower() for f in ("meter", "period_from", "period_to"))

    def _key(self, values):
        ref = values.get("meter", ("", ""))[0].strip()
        try:
            start = to_date(values.get("period_from", ("", None))[1], values.get("period_from", ("", ""))[0])
            end = to_date(values.get("period_to", ("", None))[1], values.get("period_to", ("", ""))[0])
        except ValueError:
            return None
        return ref, start, end

    def find(self, values):
        key = self._key(values)
        if key is None or not key[0]:
            return None
        ref, start, end = key
        return Consumption.objects.filter(meter__reference__iexact=ref, period_from=start, period_to=end) \
            .exclude(source=Consumption.Source.READINGS).first()

    def new(self, values):
        return Consumption(source=Consumption.Source.SUPPLIER)

    def convert(self, column, text, raw):
        if column.kind == "meter_ref":
            return _meter(text, self.context)
        if column.kind == "choice" and column.field == "source":
            value = super().convert(column, text, raw)
            if value == Consumption.Source.READINGS:
                raise ValueError("use from meter readings is worked out from the readings; choose Bill, Supplier "
                                 "or bureau file, or Estimate.")
            return value
        return super().convert(column, text, raw)

    def check(self, obj, values, deferred, result):
        meter = deferred.get("meter")
        if isinstance(meter, Meter):
            obj.meter = meter
            deferred.pop("meter")
            result.reference = f"{meter.reference} {meter.property.reference}"
        elif meter:
            result.reference = str(meter)  # a meter added by this file: linked when saving
        if obj.period_from and obj.period_to and obj.period_to < obj.period_from:
            result.errors.append("To: the period cannot end before it starts.")

    def warn(self, obj, values, result):
        meter = obj.meter if obj.meter_id else None
        if meter is None or not obj.period_from or not obj.period_to:
            return
        overlap = Consumption.objects.filter(meter=meter, period_to__gte=obj.period_from,
                                             period_from__lte=obj.period_to)
        if obj.pk:
            overlap = overlap.exclude(pk=obj.pk)
        if overlap.exists():
            result.warnings.append("This period overlaps use already recorded for the meter: check it is not "
                                   "counted twice.")

    def clean_exclude(self, obj):
        return [] if obj.meter_id else ["meter"]

    def save(self, prepared):
        ref = prepared.deferred.get("meter")
        if ref and not prepared.obj.meter_id:
            prepared.obj.meter = Meter.objects.get(reference__iexact=str(ref))
        prepared.obj.save()


class EnergyWorkbook(Workbook):
    key, title = "energy", "Meters and energy use"
    description = ("The council's meters, and energy and water use from bills or a supplier's or energy bureau's "
                   "file. Needs the energy and carbon module.")
    sheets = [MeterSheet, UseSheet]
    optional = ("Meters", "Energy use")
    notes = Workbook.notes + [
        "Either sheet can be left out: import the meters once, then each month's or quarter's use.",
        "Meters are found by their meter point or serial number, so give each meter its own number.",
        "Quantities are in each meter's unit: kWh for energy, cubic metres for water. Costs exclude VAT.",
        "A file from another system can be matched to PHAEMA's columns when you upload it.",
    ]
