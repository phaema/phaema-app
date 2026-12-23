# SPDX-License-Identifier: AGPL-3.0-or-later
from django import forms, template
from django.core.exceptions import FieldDoesNotExist

register = template.Library()


@register.filter
def field_labels(entry):
    """Readable names of the fields an audit entry changed, e.g. "NIA (m²), managing surveyor"."""
    model = entry.content_type.model_class()
    labels = []
    for name in entry.changes or {}:
        try:
            labels.append(str(model._meta.get_field(name).verbose_name))
        except (FieldDoesNotExist, AttributeError):
            labels.append(name)
    return ", ".join(labels)


@register.filter
def get_item(sequence, index):
    """{{ list|get_item:i }}"""
    try:
        return sequence[index]
    except (IndexError, KeyError, TypeError):
        return None


@register.filter
def attr_type(field):
    return getattr(field, "type", "")


@register.filter
def file_size(fieldfile):
    """Size of a stored file, e.g. "1.2 MB", or "file missing" if it is no longer in storage."""
    from django.template.defaultfilters import filesizeformat

    try:
        return filesizeformat(fieldfile.size)
    except (OSError, ValueError):
        return "file missing"


@register.filter
def person(user, empty=""):
    """A user's full name, or their username, or `empty` if there is no user."""
    if not user:
        return empty
    return user.get_full_name() or user.get_username()


@register.filter
def percent(fraction, places=2):
    """0.12 → "12.00%"."""
    from decimal import Decimal, InvalidOperation

    try:
        return f"{Decimal(fraction) * 100:.{int(places)}f}%"
    except (InvalidOperation, TypeError, ValueError):
        return ""


@register.filter
def subtract(a, b):
    try:
        return a - b
    except TypeError:
        return None


@register.filter
def govuk(field):
    """A form field drawn with the GOV.UK Design System's class for its kind of box, unless the form chose its own,
    and tied to its hint and error message for screen readers. Used by core/_field.html, so no form can miss out."""
    widget, attrs = field.field.widget, {}
    if isinstance(widget, forms.CheckboxInput):
        kind = "govuk-checkboxes__input"
    elif isinstance(widget, forms.CheckboxSelectMultiple | forms.RadioSelect):
        kind = ""
    elif isinstance(widget, forms.Select):
        kind = "govuk-select"
    elif isinstance(widget, forms.Textarea):
        kind = "govuk-textarea"
    elif isinstance(widget, forms.FileInput):
        kind = "govuk-file-upload"
    elif isinstance(widget, forms.DateInput | forms.NumberInput):
        kind = "govuk-input govuk-input--width-10"
    else:
        kind = "govuk-input"
    kind = widget.attrs.get("class") or kind
    if field.errors and kind.split(" ")[0] in ("govuk-select", "govuk-textarea", "govuk-input", "govuk-file-upload"):
        kind += f" {kind.split(' ')[0]}--error"
    if kind:
        attrs["class"] = kind
    if kind.startswith("govuk-select") and getattr(field.field, "queryset", None) is not None:
        attrs["data-find"] = ""  # records, so perhaps thousands: static/js/phaema.js makes long ones a box to type in
    described = [f"{field.auto_id}-{part}" for part, there in (("hint", field.help_text), ("error", field.errors))
                 if there]
    if described and "aria-describedby" not in widget.attrs:
        attrs["aria-describedby"] = " ".join(described)
    return field.as_widget(attrs=attrs)
