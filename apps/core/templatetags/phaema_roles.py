# SPDX-License-Identifier: AGPL-3.0-or-later
from django import template

from apps.core import levels
from apps.core.roles import can_edit as _can_edit

register = template.Library()


@register.filter
def can_edit(user, obj):
    """{% if user|can_edit:object %} ... {% endif %}"""
    return _can_edit(user, obj)


@register.filter
def may(user, right):
    """{% if user|may:"can_share_with_tenants" %}: a right on the surveyor's level."""
    return levels.may(user, right)


@register.filter
def can_change_agreement(user, lease):
    return levels.can_change_agreement(user, lease)
