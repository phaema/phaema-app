# SPDX-License-Identifier: AGPL-3.0-or-later
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import serializers, viewsets
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.core.api_validation import ModelCleanSerializer
from apps.core.roles import is_administrator

from .models import Property, Title


class PropertySerializer(ModelCleanSerializer):
    portfolio_name = serializers.CharField(source="portfolio.name", read_only=True, default=None,
                                           help_text="The portfolio's name (portfolio is its id).")
    boundary = serializers.SerializerMethodField(help_text="Boundary as GeoJSON (EPSG:27700).")

    class Meta:
        model = Property
        exclude = ["created_by", "updated_by"]
        read_only_fields = ["created_at", "updated_at"]

    def get_boundary(self, obj) -> dict | None:
        import json

        return json.loads(obj.boundary.geojson) if obj.boundary else None


class TitleSerializer(ModelCleanSerializer):
    class Meta:
        model = Title
        exclude = ["created_by", "updated_by"]
        read_only_fields = ["created_at", "updated_at"]


FILTERS = {
    "property_type": (str, "Only this type, as the code used in the property's own property_type field."),
    "holding_purpose": (str, "Only this purpose, as the code used in holding_purpose."),
    "portfolio": (int, "Only this portfolio (its id)."),
    "occupation": (str, "Only this occupation, as the code used in occupation."),
    "uprn": (str, "Only the property with this UPRN."),
}


@extend_schema_view(list=extend_schema(parameters=[
    OpenApiParameter(name, kind, description=text) for name, (kind, text) in FILTERS.items()]))
class PropertyViewSet(viewsets.ModelViewSet):
    """Property register. Everyone with a role can read; changes follow the user's role."""

    queryset = Property.objects.all()
    serializer_class = PropertySerializer

    def perform_update(self, serializer):
        surveyor = serializer.validated_data.get("managing_surveyor", serializer.instance.managing_surveyor)
        if not is_administrator(self.request.user) and surveyor != serializer.instance.managing_surveyor:
            raise PermissionDenied("Only administrators can change the managing surveyor.")
        serializer.save()

    def get_queryset(self):
        qs = super().get_queryset()
        for param in FILTERS:
            value = self.request.query_params.get(param)
            if value:
                try:
                    if "\x00" in value:
                        raise ValueError
                    qs = qs.filter(**{param: value})
                except (ValueError, OverflowError):
                    raise ValidationError({param: ["Not a valid value."]}) from None
        return qs


class TitleViewSet(viewsets.ModelViewSet):
    queryset = Title.objects.prefetch_related("properties")
    serializer_class = TitleSerializer
