# SPDX-License-Identifier: AGPL-3.0-or-later
"""The "Mine / Everyone's" switch on the list pages.

?whose=mine keeps the person's own records. Choosing on the switch is remembered in a cookie, and used when a list is
opened with nothing else asked for, such as from the menu. A link that asks for something (the dashboard's counts, a
filter) always shows what it says."""
from django.shortcuts import redirect
from django.utils.http import urlencode

from .roles import VIEWERS, role_of

COOKIE = "phaema_whose"


class WhoseMixin:
    """For a ListView, first in its bases after LoginRequiredMixin. Give `mine(user)`, a Q for the person's records."""

    def mine(self, user):
        raise NotImplementedError

    def get(self, request, *args, **kwargs):
        get = request.GET
        if get.get("keep") and get.get("whose") in ("mine", "all"):  # chosen on the switch
            params = get.copy()
            params.pop("keep")
            response = redirect(f"{request.path}?{params.urlencode()}")
            response.set_cookie(COOKIE, get["whose"], max_age=365 * 24 * 3600, samesite="Lax")
            return response
        if not get and request.COOKIES.get(COOKIE) == "mine":
            return redirect(f"{request.path}?whose=mine")
        return super().get(request, *args, **kwargs)

    def only_mine(self, qs):
        """Keep the person's own, if the switch says so. The inner query stops joins repeating a record."""
        if self.request.GET.get("whose") != "mine":
            return qs
        mine = self.model._default_manager.filter(self.mine(self.request.user)).order_by().values("pk")
        return qs.filter(pk__in=mine)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        others = [(key, value) for key, value in self.request.GET.items() if key not in ("whose", "page", "keep")]
        ctx["whose"] = "mine" if self.request.GET.get("whose") == "mine" else "all"
        ctx["whose_offered"] = role_of(self.request.user) != VIEWERS
        ctx["whose_links"] = {key: "?" + urlencode([("whose", key), *others]) for key in ("mine", "all")}
        return ctx

