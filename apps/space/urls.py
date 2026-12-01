# SPDX-License-Identifier: AGPL-3.0-or-later
from django.urls import path

from . import liaison_views, views

app_name = "space"

urlpatterns = [
    path("", views.home, name="home"),
    path("building/<int:pk>/", views.building, name="building"),
    path("occupiers/", views.occupiers, name="occupiers"),
    path("occupiers/<int:pk>/", views.occupier, name="occupier"),
    path("costs/", views.estate_costs, name="costs"),
    path("headcount/<int:pk>/check/", liaison_views.check, name="headcount-check"),
    path("public-use/<int:pk>/check/", liaison_views.use_check, name="use-check"),
    path("confirmations/", views.confirmations, name="confirmations"),
    path("confirmations/<int:pk>/", liaison_views.confirmation, name="confirmation"),
]
