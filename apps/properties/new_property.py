# SPDX-License-Identifier: AGPL-3.0-or-later
"""Add a property: one page with what every record needs. The rest is added afterwards with Edit this property."""
from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from apps.core.roles import is_administrator, role_of

from .models import Portfolio, Property, PropertyUse


class NewPropertyForm(forms.ModelForm):
    class Meta:
        model = Property
        fields = ("reference", "name", "property_type", "parent", "address_line_1", "address_line_2", "town",
                  "postcode", "uprn", "tenure", "holding_purpose", "portfolio", "managing_surveyor", "occupation",
                  "vacant_since", "use_type", "use_description", "nia_sqm", "gia_sqm", "site_area_ha",
                  "site_hazards", "exclude_from_publication")
        widgets = {"vacant_since": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
                   "site_hazards": forms.Textarea(attrs={"rows": 3})}

    SECTIONS = (
        (gettext_lazy("What it is"), "", ("reference", "name", "property_type", "parent")),
        (gettext_lazy("Where it is"), "", ("address_line_1", "address_line_2", "town", "postcode", "uprn")),
        (gettext_lazy("How the council holds it"), "",
         ("tenure", "holding_purpose", "portfolio", "managing_surveyor")),
        (gettext_lazy("Use and size"), gettext_lazy("Leave blank anything not known."),
         ("occupation", "vacant_since", "use_type", "use_description", "nia_sqm", "gia_sqm", "site_area_ha")),
        (gettext_lazy("Safety and publication"), "", ("site_hazards", "exclude_from_publication")),
    )

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        parents = Property.objects.filter(disposed_on__isnull=True).only("reference", "name").order_by("reference")
        self.fields["parent"].queryset = parents if is_administrator(user) else parents.filter(managing_surveyor=user)
        self.fields["parent"].help_text = _("The estate, site or building it belongs to, if any.")
        self.fields["portfolio"].queryset = Portfolio.objects.filter(active=True)
        self.fields["use_type"].queryset = PropertyUse.objects.filter(active=True)
        self.fields["vacant_since"].help_text = _("Only if it is vacant.")
        if is_administrator(user):
            from apps.leases.forms import officer_choices

            self.fields["managing_surveyor"].queryset = officer_choices()
            self.fields["managing_surveyor"].label_from_instance = lambda u: u.get_full_name() or u.username
        else:
            del self.fields["managing_surveyor"]  # a surveyor's new properties are their own
            self.instance.managing_surveyor = user

    def sections(self):
        return [(title, intro, [self[n] for n in names if n in self.fields]) for title, intro, names in self.SECTIONS]

    def problems(self):
        return [(f"id_{f.name}", f.label, e) for _title, _intro, fields in self.sections() for f in fields
                for e in f.errors]

    def clean(self):
        data = super().clean()
        if data.get("vacant_since") and data.get("occupation") != Property.Occupation.VACANT:
            self.add_error("vacant_since", _("Only a vacant property has this date. Choose Vacant, or remove the date."))
        return data


@login_required
def new_property(request):
    if role_of(request.user) is None or not request.user.has_perm("properties.add_property"):
        raise PermissionDenied
    part_of = request.GET.get("part_of", "")
    form = NewPropertyForm(request.POST or None, user=request.user,
                           initial={"parent": part_of} if part_of.isdecimal() else {})
    if request.method == "POST" and form.is_valid():
        prop = form.save()
        messages.success(request, _("%(p)s added. Use Edit this property to add anything else: photos, plans, titles, "
                                    "the boundary, condition or services.") % {"p": prop})
        return redirect(prop)
    return render(request, "properties/property_new.html", {"form": form})
