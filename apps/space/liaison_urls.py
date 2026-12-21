# SPDX-License-Identifier: AGPL-3.0-or-later
from django.urls import path

from . import liaison_views

app_name = "occupier"
urlpatterns = [
    path("", liaison_views.home, name="home"),
    path("building/<int:pk>/", liaison_views.building, name="building"),
    path("building/<int:pk>/repair/", liaison_views.repair, name="repair"),
    path("building/<int:pk>/request/", liaison_views.request_new, name="request-new"),
    path("building/<int:pk>/count/", liaison_views.count, name="count"),
    path("building/<int:pk>/public-use/", liaison_views.public_use, name="public-use"),
    path("building/<int:pk>/confirm/", liaison_views.confirm, name="confirm"),
    path("building/<int:pk>/meter-reading/", liaison_views.meter_reading, name="meter-reading"),
    path("requests/<int:pk>/", liaison_views.request_detail, name="request"),
    path("requests/<int:pk>/documents/<int:doc>/", liaison_views.request_document, name="request-document"),
]
