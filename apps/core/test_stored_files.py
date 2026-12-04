# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stored files go when no record uses them any more, and orphan_files finds and removes the rest."""
import os
import time
from io import StringIO

import pytest
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management import call_command

from apps.core import stored_files
from apps.properties.models import Property, PropertyPlan


@pytest.fixture
def site(db):
    return Property.objects.create(reference="S-1", name="Business park")


def _plan(site, name="plan.pdf"):
    plan = PropertyPlan(property=site, title="Ground floor")
    plan.file.save(name, ContentFile(b"%PDF-1.4 test"), save=True)
    return plan


def test_deleting_a_record_removes_its_file(site, django_capture_on_commit_callbacks):
    plan = _plan(site)
    name = plan.file.name
    assert default_storage.exists(name)
    with django_capture_on_commit_callbacks(execute=True):
        plan.delete()
    assert not default_storage.exists(name)


def test_deleting_a_property_removes_the_files_of_its_records(site, django_capture_on_commit_callbacks):
    name = _plan(site).file.name
    with django_capture_on_commit_callbacks(execute=True):
        site.delete()
    assert not default_storage.exists(name)


def test_a_file_another_record_uses_is_kept(site, django_capture_on_commit_callbacks):
    plan = _plan(site)
    other = PropertyPlan.objects.create(property=site, title="Copy", file=plan.file.name)
    with django_capture_on_commit_callbacks(execute=True):
        plan.delete()
    assert default_storage.exists(other.file.name)


def test_replacing_a_file_removes_the_old_one(site, django_capture_on_commit_callbacks):
    plan = _plan(site)
    old = plan.file.name
    with django_capture_on_commit_callbacks(execute=True):
        plan.file.save("new.pdf", ContentFile(b"%PDF-1.4 new"), save=True)
    assert not default_storage.exists(old)
    assert default_storage.exists(plan.file.name)


def test_saving_without_changing_the_file_keeps_it(site, django_capture_on_commit_callbacks):
    plan = _plan(site)
    with django_capture_on_commit_callbacks(execute=True):
        plan.title = "First floor"
        plan.save()
    assert default_storage.exists(plan.file.name)


def test_a_rolled_back_delete_keeps_the_file(site):
    plan = _plan(site)
    name = plan.file.name
    plan.delete()  # inside the test's transaction, never committed: on_commit callbacks do not run
    assert default_storage.exists(name)


def _age(name, hours):
    path = default_storage.path(name)
    past = time.time() - hours * 3600
    os.utime(path, (past, past))


def test_orphans_lists_old_unused_files_only(site):
    used = _plan(site).file.name
    stray = default_storage.save("cases/stray.pdf", ContentFile(b"x" * 10))
    fresh = default_storage.save("imports/pending.xlsx", ContentFile(b"y"))
    for name in (used, stray):
        _age(name, 48)
    found = [name for name, _size in stored_files.orphans()]
    assert found == [stray]
    assert fresh not in found and used not in found


def test_orphan_files_command_lists_then_deletes(site):
    stray = default_storage.save("cases/stray.pdf", ContentFile(b"x" * 10))
    _age(stray, 48)
    out = StringIO()
    call_command("orphan_files", stdout=out)
    assert "1 unused files" in out.getvalue() and "Nothing was removed" in out.getvalue()
    assert default_storage.exists(stray)
    call_command("orphan_files", "--delete", stdout=out)
    assert not default_storage.exists(stray)


def test_orphan_files_with_nothing_to_do(db):
    out = StringIO()
    call_command("orphan_files", stdout=out)
    assert "No unused files." in out.getvalue()
