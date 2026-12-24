# SPDX-License-Identifier: AGPL-3.0-or-later
from django.urls import path

from . import new_property, portfolio_views, strategy_views, views

app_name = "properties"

urlpatterns = [
    path("", views.PropertyListView.as_view(), name="list"),
    path("new/", new_property.new_property, name="new"),
    path("map/", views.register_map, name="map"),
    path("map.geojson", views.register_geojson, name="geojson"),
    path("inspire.geojson", views.inspire_geojson, name="inspire-geojson"),
    path("inspire/import/", views.inspire_upload, name="inspire-upload"),
    path("import/", views.import_properties, name="import"),
    path("import/template.xlsx", views.import_template, name="import-template"),
    path("data-standard/", views.data_standard, name="data-standard"),
    path("strategy/", views.estate_strategy, name="estate-strategy"),
    path("portfolios/", portfolio_views.portfolio_list, name="portfolios"),
    path("portfolios/<int:pk>/", portfolio_views.portfolio, name="portfolio"),
    path("data-standard/estate.xlsx", views.data_standard_download, name="data-standard-download"),
    path("<int:pk>/", views.PropertyDetailView.as_view(), name="detail"),
    path("<int:pk>/report/", views.property_report, name="report"),
    path("<int:pk>/strategy/", strategy_views.record_strategy, name="record-strategy"),
    path("<int:pk>/suitability/", strategy_views.record_suitability, name="record-suitability"),
    path("<int:pk>/itza/", strategy_views.itza_calculator, name="itza"),
    path("<int:pk>/files/", views.property_files, name="files"),
    path("<int:pk>/map.geojson", views.property_geojson, name="detail-geojson"),
    path("<int:pk>/boundary/", views.boundary_from_inspire, name="boundary"),
    path("titles/<int:pk>/", views.TitleDetailView.as_view(), name="title"),
]
