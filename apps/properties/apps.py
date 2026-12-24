# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig


class PropertiesConfig(AppConfig):
    name = "apps.properties"
    label = "properties"
    verbose_name = "Property register"

    def ready(self):
        from apps.core import audit

        from .models import (
            AssetStrategy,
            AssetStrategyOption,
            Portfolio,
            Property,
            PropertyPhoto,
            PropertyPlan,
            PurposeCategory,
            SuitabilityAssessment,
            Title,
            TitleDocument,
        )

        for model in (Property, Title, PropertyPhoto, TitleDocument, PropertyPlan, AssetStrategy, AssetStrategyOption,
                      PurposeCategory, SuitabilityAssessment, Portfolio):
            audit.register(model)
