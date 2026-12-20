# SPDX-License-Identifier: AGPL-3.0-or-later
"""Energy and carbon: the meters on each building, the energy and water they record, and the government's yearly
conversion factors that turn them into greenhouse gas emissions."""
import builtins
from datetime import date

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from apps.core.models import TimeStampedModel
from apps.properties.models import Property


class EnergySettings(models.Model):
    """One row: how the council reports."""

    baseline_year = models.PositiveSmallIntegerField(
        _("baseline financial year (starting)"), null=True, blank=True,
        validators=[MinValueValidator(1990), MaxValueValidator(2200)],
        help_text=_("The year the council measures progress from: 2019 for 2019-20. Leave blank until agreed."))
    include_tenant_paid = models.BooleanField(
        _("include let buildings where the tenant pays in the council's totals"), default=False,
        help_text=_("Off: they are reported as a separate group (downstream leased assets), as the Welsh public "
                    "sector net zero guide and the GHG Protocol allow."))

    class Meta:
        verbose_name = _("energy and carbon settings")
        verbose_name_plural = _("energy and carbon settings")

    def __str__(self):
        return "Energy and carbon settings"

    @classmethod
    def load(cls):
        obj, _created = cls.objects.get_or_create(pk=1)
        return obj


class Fuel(models.Model):
    """Something a meter measures: grid electricity, natural gas, oil, heat from a network, water, on-site
    generation. Each fuel matches rows in the government's conversion factors."""

    class Kind(models.TextChoices):
        ELECTRICITY = "electricity", _("Grid electricity")
        FUEL = "fuel", _("Fuel burnt on site")
        HEAT = "heat", _("Heat or steam bought in")
        WATER = "water", _("Water")
        GENERATION = "generation", _("Generated on site")
        EXPORT = "export", _("Exported to the grid")

    class Unit(models.TextChoices):
        KWH = "kWh", _("kWh")
        CUBIC_METRES = "m3", _("cubic metres")
        LITRES = "litres", _("litres")
        TONNES = "tonnes", _("tonnes")

    code = models.SlugField(_("code"), max_length=40, unique=True)
    name = models.CharField(_("name"), max_length=100)
    kind = models.CharField(_("kind"), max_length=12, choices=Kind.choices)
    unit = models.CharField(_("unit meters record in"), max_length=8, choices=Unit.choices, default=Unit.KWH)
    kwh_per_unit = models.DecimalField(
        _("kWh per unit (gross calorific value)"), max_digits=10, decimal_places=4, default=1,
        validators=[MinValueValidator(0)],
        help_text=_("1 for meters that record kWh. For litres of oil or tonnes of pellets, the energy in each unit. "
                    "Not used for water."))
    scope = models.CharField(
        _("scope of the direct emissions"), max_length=1, choices=[("1", "1"), ("2", "2"), ("3", "3")], blank=True,
        help_text=_("1 for fuels burnt on site, 2 for electricity, heat and steam bought in, 3 for water. Blank for "
                    "generation and export, which have no emissions of their own here."))
    order = models.PositiveSmallIntegerField(default=0)
    active = models.BooleanField(_("active"), default=True)

    class Meta:
        ordering = ["order", "name"]
        verbose_name = _("fuel or utility")
        verbose_name_plural = _("fuels and utilities")

    def __str__(self):
        return self.name

    @property
    def energy(self):
        return self.kind != self.Kind.WATER


class FactorSet(TimeStampedModel):
    """One year's conversion factors."""

    year = models.PositiveSmallIntegerField(_("year"), unique=True,
                                            validators=[MinValueValidator(1990), MaxValueValidator(2200)])
    source = models.CharField(_("source"), max_length=255,
                              default="UK Government GHG Conversion Factors for Company Reporting (DESNZ)")
    published_on = models.DateField(_("published"), null=True, blank=True)
    notes = models.TextField(_("notes"), blank=True)

    class Meta:
        ordering = ["-year"]
        verbose_name = _("conversion factor set")
        verbose_name_plural = _("conversion factor sets")

    def __str__(self):
        return f"{self.year} conversion factors"


class Factor(models.Model):
    """kg CO2e for each kWh (each cubic metre for water) of a fuel, in parts as the government publishes them."""

    factor_set = models.ForeignKey(FactorSet, on_delete=models.CASCADE, related_name="factors")
    fuel = models.ForeignKey(Fuel, on_delete=models.CASCADE, related_name="factors", verbose_name=_("fuel"))
    direct = models.DecimalField(_("direct (kg CO2e)"), max_digits=12, decimal_places=6, default=0,
                                 help_text=_("Scope 1 for fuels, scope 2 for electricity and heat, water supply and "
                                             "treatment for water."))
    transmission = models.DecimalField(_("transmission and distribution (kg CO2e)"), max_digits=12,
                                       decimal_places=6, default=0, help_text=_("Scope 3. Electricity and heat."))
    well_to_tank = models.DecimalField(_("well-to-tank (kg CO2e)"), max_digits=12, decimal_places=6, default=0,
                                       help_text=_("Scope 3: producing and delivering the fuel."))

    class Meta:
        ordering = ["factor_set", "fuel__order"]
        constraints = [models.UniqueConstraint(fields=["factor_set", "fuel"], name="energy_one_factor_per_fuel")]
        verbose_name = _("conversion factor")
        verbose_name_plural = _("conversion factors")

    def __str__(self):
        return f"{self.fuel} {self.factor_set.year}"


class Meter(TimeStampedModel):
    class Kind(models.TextChoices):
        MAIN = "main", _("Main meter (counted)")
        SUB = "sub", _("Sub-meter (shown, not counted again)")

    class Payer(models.TextChoices):
        COUNCIL = "council", _("The council")
        RECHARGED = "recharged", _("The council, recharged to the tenant")
        TENANT = "tenant", _("The tenant, directly")

    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="meters",
                                 verbose_name=_("property"))
    fuel = models.ForeignKey(Fuel, on_delete=models.PROTECT, related_name="meters", verbose_name=_("measures"))
    name = models.CharField(_("name"), max_length=100, help_text=_("For example \"Main incomer\" or \"Kitchen\"."))
    reference = models.CharField(_("meter point or serial number"), max_length=40, blank=True,
                                 help_text=_("The MPAN for electricity, the MPRN for gas, or the meter serial."))
    kind = models.CharField(_("kind"), max_length=4, choices=Kind.choices, default=Kind.MAIN)
    paid_by = models.CharField(_("who pays"), max_length=9, choices=Payer.choices, default=Payer.COUNCIL)
    supplier = models.CharField(_("supplier"), max_length=100, blank=True)
    account = models.CharField(_("account number"), max_length=60, blank=True)
    half_hourly = models.BooleanField(_("half-hourly or smart meter"), default=False)
    green_tariff = models.BooleanField(
        _("green tariff"), default=False,
        help_text=_("Recorded for information. Emissions are worked out at the grid average (location-based)."))
    installed_on = models.DateField(_("in use from"), null=True, blank=True)
    removed_on = models.DateField(_("removed on"), null=True, blank=True)
    notes = models.TextField(_("notes"), blank=True)

    class Meta:
        ordering = ["property__reference", "fuel__order", "name"]
        verbose_name = _("meter")
        verbose_name_plural = _("meters")

    def __str__(self):
        return f"{self.property.reference} {self.fuel}: {self.name}"

    def get_absolute_url(self):
        return reverse("energy:property", args=[self.property_id]) + f"#meter-{self.pk}"

    @builtins.property
    def unit(self):
        return self.fuel.unit

    def in_use(self, on=None):
        on = on or date.today()
        return (self.installed_on is None or self.installed_on <= on) and (self.removed_on is None
                                                                          or self.removed_on >= on)

    def clean(self):
        super().clean()
        if self.installed_on and self.removed_on and self.removed_on < self.installed_on:
            raise ValidationError({"removed_on": _("The meter cannot be removed before it was in use.")})


class MeterReading(TimeStampedModel):
    meter = models.ForeignKey(Meter, on_delete=models.CASCADE, related_name="readings")
    read_on = models.DateField(_("read on"))
    value = models.DecimalField(_("reading"), max_digits=14, decimal_places=2, validators=[MinValueValidator(0)])
    estimated = models.BooleanField(_("estimated"), default=False)
    notes = models.CharField(_("notes"), max_length=200, blank=True)
    entered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="+", verbose_name=_("entered by"))

    class Meta:
        ordering = ["meter", "-read_on"]
        constraints = [models.UniqueConstraint(fields=["meter", "read_on"], name="energy_one_reading_a_day")]
        verbose_name = _("meter reading")
        verbose_name_plural = _("meter readings")

    def __str__(self):
        return f"{self.meter}: {self.value} on {self.read_on:%d %b %Y}"

    def get_absolute_url(self):
        return self.meter.get_absolute_url()


class Consumption(TimeStampedModel):
    """What a meter recorded over a period, from a bill, a supplier's file, readings or an estimate."""

    class Source(models.TextChoices):
        BILL = "bill", _("Bill")
        READINGS = "readings", _("Meter readings")
        SUPPLIER = "supplier", _("Supplier or bureau file")
        ESTIMATE = "estimate", _("Estimate")

    meter = models.ForeignKey(Meter, on_delete=models.CASCADE, related_name="consumption")
    period_from = models.DateField(_("from"))
    period_to = models.DateField(_("to (inclusive)"))
    quantity = models.DecimalField(_("quantity"), max_digits=14, decimal_places=2,
                                   validators=[MinValueValidator(0)], help_text=_("In the meter's unit."))
    cost = models.DecimalField(_("cost (£, excluding VAT)"), max_digits=12, decimal_places=2, null=True, blank=True,
                               validators=[MinValueValidator(0)])
    source = models.CharField(_("source"), max_length=9, choices=Source.choices, default=Source.BILL)
    estimated = models.BooleanField(_("estimated"), default=False,
                                    help_text=_("Tick for estimated bills or readings, and for estimates."))
    notes = models.CharField(_("notes"), max_length=200, blank=True)

    class Meta:
        ordering = ["meter", "-period_from"]
        verbose_name = _("energy use")
        verbose_name_plural = _("energy use")

    def __str__(self):
        return f"{self.meter}: {self.quantity} {self.meter.unit}, {self.period_from:%d %b %Y} to " \
               f"{self.period_to:%d %b %Y}"

    def get_absolute_url(self):
        return self.meter.get_absolute_url()

    @property
    def days(self):
        return (self.period_to - self.period_from).days + 1

    def clean(self):
        super().clean()
        if self.period_from and self.period_to and self.period_to < self.period_from:
            raise ValidationError({"period_to": _("The period cannot end before it starts.")})
