# SPDX-License-Identifier: AGPL-3.0-or-later
"""Energy and carbon: the estate's figures for a year, each building's meters and use, and importing the
government's conversion factors."""
from datetime import date

from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from apps.core import places
from apps.core.access import module_view
from apps.core.roles import ADMINISTRATORS, SURVEYORS, is_administrator, role_of
from apps.leases.forms import DateInput, GovukMixin
from apps.properties.models import Property

from . import carbon, factors, readings
from .models import Consumption, EnergySettings, FactorSet, Fuel, Meter, MeterReading

energy_view = module_view("energy", "energy/off.html")


def _can_record(user):
    return role_of(user) in (ADMINISTRATORS, SURVEYORS)


def _year(get, default):
    try:
        year = int(get.get("year", default))
    except ValueError:
        return default
    return year if 1990 <= year <= 2200 else default


# ------------------------------------------------------------------ the estate

@energy_view
def home(request):
    settings = EnergySettings.load()
    latest = carbon.last_complete_year()
    year = _year(request.GET, latest)
    figures = carbon.estate(year, settings)
    buildings = [(p, y) for p, y in figures["buildings"] if places.keep(p, request.GET, request.user)]
    ranked = sorted([b for b in buildings if b[1].intensity], key=lambda b: -b[1].intensity)[:20]
    years = list(range(latest - 4, latest + 2))
    counted = [m for m in Meter.objects.select_related("fuel") if carbon.counted(m, settings)]
    trend = [carbon.summarise(counted, y, None, settings) for y in years]
    baseline = None
    if settings.baseline_year:
        baseline = next((t for t in trend if t.start == settings.baseline_year), None) or carbon.summarise(
            counted, settings.baseline_year, None, settings)
        if not baseline.fuels:
            baseline = None
    base12 = baseline.scope1 + baseline.scope2 if baseline else None
    rows = []
    for t in trend:
        if t.fuels:
            s12 = t.scope1 + t.scope2
            change = ((s12 - base12) / base12 * 100).quantize(carbon.Decimal("0.1")) \
                if base12 and t.complete else None  # a part year is not comparable
            rows.append((t, s12, change))
    council = figures["council"]
    return render(request, "energy/home.html", {
        "year": year, "label": carbon.year_label(year), "years": years, "council": council,
        "tenant": figures["tenant"], "ranked": ranked, "buildings": len(buildings), "area": figures["area"],
        "intensity": (council.kwh / figures["area"]).quantize(carbon.Decimal("0.1"))
        if figures["area"] and council.kwh else None,
        "trend": rows, "baseline": baseline, "settings": settings,
        "gaps": [m for m in carbon.gaps() if places.keep(m.property, request.GET, request.user)][:50],
        "no_meters": [b for b in carbon.buildings_without_meters() if places.keep(b, request.GET, request.user)],
        "factor_sets": FactorSet.objects.all()[:3], "place_filters": places.filters(request.GET),
        "is_admin": is_administrator(request.user),
    })


# ------------------------------------------------------------------ a property

class MeterForm(GovukMixin, forms.ModelForm):
    class Meta:
        model = Meter
        fields = ["fuel", "name", "reference", "kind", "paid_by", "supplier", "account", "half_hourly",
                  "green_tariff", "installed_on", "removed_on", "notes"]
        widgets = {"installed_on": DateInput(), "removed_on": DateInput(), "kind": forms.RadioSelect,
                   "paid_by": forms.RadioSelect}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["fuel"].queryset = Fuel.objects.filter(active=True)
        for name in ("half_hourly", "green_tariff"):
            self.fields[name].widget.attrs["class"] = ""


class UseForm(GovukMixin, forms.ModelForm):
    class Meta:
        model = Consumption
        fields = ["period_from", "period_to", "quantity", "cost", "source", "estimated", "notes"]
        widgets = {"period_from": DateInput(), "period_to": DateInput()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["source"].choices = [c for c in Consumption.Source.choices if c[0] != "readings"]
        self.fields["estimated"].widget.attrs["class"] = ""


class ReadingForm(GovukMixin, forms.ModelForm):
    class Meta:
        model = MeterReading
        fields = ["read_on", "value", "estimated", "notes"]
        widgets = {"read_on": DateInput()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["estimated"].widget.attrs["class"] = ""


@energy_view
def property_energy(request, pk):
    prop = get_object_or_404(Property, pk=pk)
    can = _can_record(request.user)
    meter_form = MeterForm(prefix="meter")
    failed = {}
    if request.method == "POST":
        if not can:
            raise PermissionDenied
        done = _do(request, prop, failed)
        if done:
            return redirect(done)
        meter_form = failed.get("meter", meter_form)
    settings = EnergySettings.load()
    latest = carbon.last_complete_year()
    years = [latest - 2, latest - 1, latest, latest + 1]
    meters = list(carbon.meters_for(prop))
    for m in meters:
        m.recent = list(m.consumption.all()[:6])
        m.latest_readings = list(m.readings.all()[:3])
        m.counted = carbon.counted(m, settings)
        m.use_form = failed.get(("use", m.pk)) or UseForm(prefix=f"use{m.pk}", initial={"source": "bill"})
        m.reading_form = failed.get(("reading", m.pk)) or ReadingForm(prefix=f"reading{m.pk}",
                                                                      initial={"read_on": date.today()})
        m.edit_form = failed.get(("edit", m.pk)) or MeterForm(prefix=f"edit{m.pk}", instance=m)
    return render(request, "energy/property.html", {
        "property": prop, "meters": meters, "can_record": can, "meter_form": meter_form,
        "years": [(y, *_people(prop, y)) for y in carbon.property_years(prop, years, settings) if y.fuels],
        "area": carbon.floor_area(prop), "settings": settings,
        "has_factors": FactorSet.objects.exists(), "is_admin": is_administrator(request.user),
    })


def _people(prop, year):
    count = carbon.people(prop, year.start)
    return count, carbon.per_person(year, count)


def _meter(request, prop):
    meter = get_object_or_404(Meter, pk=request.POST.get("meter"))
    if meter.property_id != prop.pk and meter.property_id not in prop._descendant_ids():
        raise PermissionDenied
    return meter


def _do(request, prop, failed):
    """Carry out a POST. Returns where to go next, or None with the failed form in `failed`."""
    action = request.POST.get("action", "")
    anchor = reverse("energy:property", args=[prop.pk])  # never the request's own path
    if action == "add_meter":
        form = MeterForm(request.POST, prefix="meter", instance=Meter(property=prop))
        if form.is_valid():
            meter = form.save(commit=False)
            meter.created_by = request.user
            meter.save()
            messages.success(request, _("Meter added."))
            return f"{anchor}#meter-{meter.pk}"
        failed["meter"] = form
        return None
    meter = _meter(request, prop)
    if action == "edit_meter":
        form = MeterForm(request.POST, prefix=f"edit{meter.pk}", instance=meter)
        if form.is_valid():
            form.save()
            messages.success(request, _("Meter updated."))
            return f"{anchor}#meter-{meter.pk}"
        failed[("edit", meter.pk)] = form
    elif action == "add_use":
        form = UseForm(request.POST, prefix=f"use{meter.pk}", instance=Consumption(meter=meter))
        if form.is_valid():
            use = form.save(commit=False)
            use.created_by = request.user
            use.save()
            messages.success(request, _("Energy use recorded."))
            return f"{anchor}#meter-{meter.pk}"
        failed[("use", meter.pk)] = form
    elif action == "delete_use":
        use = get_object_or_404(Consumption, pk=request.POST.get("use"), meter=meter)
        if use.source == Consumption.Source.READINGS:
            raise PermissionDenied  # remove the reading instead
        use.delete()
        messages.success(request, _("Removed."))
        return f"{anchor}#meter-{meter.pk}"
    elif action == "add_reading":
        form = ReadingForm(request.POST, prefix=f"reading{meter.pk}", instance=MeterReading(meter=meter))
        if form.is_valid():
            if meter.readings.filter(read_on=form.cleaned_data["read_on"]).exists():
                form.add_error("read_on", _("There is already a reading on that day."))
            else:
                reading = form.save(commit=False)
                reading.entered_by = reading.created_by = request.user
                reading.save()
                _rebuilt(request, meter)
                return f"{anchor}#meter-{meter.pk}"
        failed[("reading", meter.pk)] = form
    elif action == "delete_reading":
        get_object_or_404(MeterReading, pk=request.POST.get("reading"), meter=meter).delete()
        _rebuilt(request, meter)
        return f"{anchor}#meter-{meter.pk}"
    return None


def _rebuilt(request, meter):
    backwards = readings.rebuild(meter)
    if backwards:
        messages.warning(request, _("A reading is lower than the one before it (%(d)s), so no use is worked out "
                                    "for that period. Check it, or record a meter change in the notes.")
                         % {"d": ", ".join(r.read_on.strftime("%-d %b %Y") for r in backwards)})
    else:
        messages.success(request, _("Reading recorded."))


# ------------------------------------------------------------------ conversion factors

class FactorFileForm(forms.Form):
    file = forms.FileField(label=gettext_lazy("The government's flat file (Excel)"))
    year = forms.IntegerField(label=gettext_lazy("Year"), required=False, min_value=1990, max_value=2200,
                              help_text=gettext_lazy("Leave blank to take it from the file."))
    replace = forms.BooleanField(label=gettext_lazy("Replace the year's factors if they are already here"),
                                 required=False)


@energy_view
def conversion_factors(request):
    if not is_administrator(request.user):
        raise PermissionDenied
    form = FactorFileForm()
    result = None
    if request.method == "POST":
        form = FactorFileForm(request.POST, request.FILES)
        if form.is_valid():
            upload = form.cleaned_data["file"]
            if not upload.name.lower().endswith(".xlsx") or upload.size > 20 * 1024 * 1024:
                form.add_error("file", _("Choose the flat file as an Excel (.xlsx) file under 20 MB."))
            else:
                try:
                    result = factors.import_file(upload, year=form.cleaned_data["year"],
                                                 replace=form.cleaned_data["replace"])
                except ValueError as e:
                    form.add_error("file", str(e))
                except Exception:  # a damaged or unexpected workbook
                    form.add_error("file", _("The file could not be read as an Excel workbook."))
    return render(request, "energy/factors.html", {
        "form": form, "result": result, "sets": FactorSet.objects.prefetch_related("factors__fuel"),
        "fuels": Fuel.objects.all(),
    })


# ------------------------------------------------------------------ download

@energy_view
def export(request):
    """The year's figures for every property with meters, for the council's own reporting."""
    from collections import namedtuple

    from apps.reports.export import csv_response, xlsx_response

    Col = namedtuple("Col", "label type")
    settings = EnergySettings.load()
    year = _year(request.GET, carbon.last_complete_year())
    rows = []
    meters = list(Meter.objects.select_related("fuel", "property"))
    groups = [("Council", [m for m in meters if carbon.counted(m, settings)]),
              ("Tenant pays", [m for m in meters if m.kind == Meter.Kind.MAIN and m.paid_by == Meter.Payer.TENANT
                               and not settings.include_tenant_paid])]
    fuels = list(Fuel.objects.filter(pk__in={m.fuel_id for m in meters}))
    for group, chosen in groups:
        for pid in sorted({m.property_id for m in chosen}):
            prop = next(m.property for m in chosen if m.property_id == pid)
            if not places.keep(prop, request.GET, request.user):
                continue
            y = carbon.summarise([m for m in chosen if m.property_id == pid], year, carbon.floor_area(prop), settings)
            if not y.fuels:
                continue
            count = carbon.people(prop, year)
            by_fuel = {f.fuel.pk: f.kwh for f in y.fuels}
            rows.append([prop.reference, prop.name, group, y.area, *[by_fuel.get(f.pk) for f in fuels], y.kwh,
                         y.intensity, count, carbon.per_person(y, count), y.scope1, y.scope2, y.scope3, y.total,
                         y.carbon_m2, y.cost, "Yes" if y.complete else "No", "Yes" if y.estimated else "No",
                         y.factor_set.year if y.factor_set else None])
    columns = [Col("Asset reference", "text"), Col("Name", "text"), Col("Group", "text"),
               Col("Floor area m²", "number"),
               *[Col(f"{f.name} ({'m³' if f.kind == Fuel.Kind.WATER else 'kWh'})", "number") for f in fuels],
               Col("Energy kWh", "number"), Col("kWh/m²", "number"), Col("People", "number"),
               Col("kWh per person", "number"), Col("Scope 1 t CO2e", "number"), Col("Scope 2 t CO2e", "number"),
               Col("Scope 3 t CO2e", "number"), Col("Total t CO2e", "number"), Col("kg CO2e/m² (scopes 1 and 2)",
                                                                                    "number"),
               Col("Cost £", "money"), Col("Whole year", "text"), Col("Includes estimates", "text"),
               Col("Factors year", "number")]
    title = f"Energy and carbon {carbon.year_label(year)}"
    if request.GET.get("format") == "csv":
        return csv_response(title, columns, rows)
    return xlsx_response(title, columns, rows, totals=True)
