# SPDX-License-Identifier: AGPL-3.0-or-later
"""Keeping the files folder in step with the records.

A stored file is removed from disk when the record holding it is deleted, or when the record is given a different
file, as long as no other record still uses the same stored file. Removal waits until the database change is
committed, so a change that is rolled back keeps its file.

``orphans()`` finds files that no record uses: left by deletions before this was in place, by uploads that were
never finished, or by anything else. ``./phaema.sh orphan-files`` lists them and, with ``--delete``, removes them.
"""
import os
import time
from functools import lru_cache

from django.apps import apps
from django.core.files.storage import default_storage
from django.db import models, transaction

# Files younger than this are left alone, as an upload may still be on its way to its record.
MIN_AGE_HOURS = 24


@lru_cache(maxsize=None)
def _fields(model):
    return tuple(f.name for f in model._meta.get_fields()
                 if isinstance(f, models.FileField) and not f.many_to_many and f.concrete)


def file_models():
    """(model, field names) for every model that stores files."""
    return [(m, _fields(m)) for m in apps.get_models() if _fields(m)]


def in_use(name, ignore=None):
    """Is the stored file ``name`` used by any record (other than ``ignore``, a (model, pk) pair)?"""
    if not name:
        return False
    for model, names in file_models():
        for field in names:
            qs = model._default_manager.filter(**{field: name})
            if ignore and ignore[0] is model:
                qs = qs.exclude(pk=ignore[1])
            if qs.exists():
                return True
    return False


def _remove_later(names, ignore=None):
    names = [n for n in names if n]
    if not names:
        return

    def remove():
        for name in names:
            if not in_use(name, ignore) and default_storage.exists(name):
                default_storage.delete(name)

    transaction.on_commit(remove)


def remember_old_files(sender, instance, raw=False, **kwargs):
    """pre_save: note the files a record had, so ones it no longer uses can be removed after saving."""
    names = _fields(sender)
    if not names or raw or instance.pk is None:
        return
    old = sender._default_manager.filter(pk=instance.pk).values(*names).first()
    if old:
        instance._phaema_old_files = old


def remove_replaced(sender, instance, raw=False, **kwargs):
    """post_save: remove a file the record has replaced, once no record uses it."""
    old = getattr(instance, "_phaema_old_files", None)
    if not old or raw:
        return
    del instance._phaema_old_files
    gone = [old[f] for f in _fields(sender) if old[f] and old[f] != getattr(instance, f).name]
    _remove_later(gone)


def remove_deleted(sender, instance, **kwargs):
    """post_delete: remove the record's files, once no other record uses them."""
    names = _fields(sender)
    if names:
        _remove_later([getattr(instance, f).name for f in names])


def referenced():
    """Every stored file a record uses, including searchable copies of scanned documents."""
    from .models import TextCopy

    used = set()
    for model, names in file_models():
        for row in model._default_manager.values_list(*names):
            used.update(n for n in row if n)
    used.update(TextCopy.objects.exclude(copy="").values_list("copy", flat=True))
    return used


def _walk(storage):
    root = storage.location
    for folder, _dirs, files in os.walk(root):
        for filename in files:
            path = os.path.join(folder, filename)
            yield os.path.relpath(path, root).replace(os.sep, "/"), path


def orphans(min_age_hours=MIN_AGE_HOURS):
    """Stored files no record uses, older than ``min_age_hours``: a list of (name, bytes), largest first."""
    used = referenced()
    cutoff = time.time() - min_age_hours * 3600
    found = []
    for name, path in _walk(default_storage):
        if name in used or os.path.basename(name).startswith("."):
            continue
        try:
            stat = os.stat(path)
        except OSError:
            continue
        if stat.st_mtime <= cutoff:
            found.append((name, stat.st_size))
    return sorted(found, key=lambda item: -item[1])
