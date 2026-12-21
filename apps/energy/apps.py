# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.db import connection
from django.db.models.signals import post_migrate


class EnergyConfig(AppConfig):
    name = "apps.energy"
    label = "energy"
    verbose_name = "Energy and carbon"

    def ready(self):
        from apps.core import audit

        from .models import (
            CarbonTarget,
            Consumption,
            EnergyMeasure,
            EnergySettings,
            Factor,
            FactorSet,
            Fuel,
            Meter,
            MeterReading,
        )

        for model in (CarbonTarget, Consumption, EnergyMeasure, EnergySettings, Factor, FactorSet, Fuel, Meter,
                      MeterReading):
            audit.register(model)

        def seed(sender, **kwargs):
            tables = connection.introspection.table_names()
            if sender.label == "energy" and "energy_fuel" in tables:
                from .seed import ensure_area, ensure_fuels

                ensure_fuels()
                if "core_accessarea" in tables:
                    ensure_area()

        post_migrate.connect(seed, dispatch_uid="phaema_energy_fuels", weak=False)
