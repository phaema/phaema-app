# SPDX-License-Identifier: AGPL-3.0-or-later
from django.urls import path

from . import views

app_name = "energy"

urlpatterns = [
    path("", views.home, name="home"),
    path("property/<int:pk>/", views.property_energy, name="property"),
    path("conversion-factors/", views.conversion_factors, name="factors"),
    path("download/", views.export, name="export"),
    path("works/", views.works, name="works"),
    path("returns/wales/", views.welsh_return, name="welsh-return"),
    path("returns/lga/", views.lga_return, name="lga-return"),
    path("reading/<int:pk>/check/", views.reading_check, name="reading-check"),
]
