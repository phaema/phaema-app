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
    path("annual-return/", views.annual_return, name="return"),
]
