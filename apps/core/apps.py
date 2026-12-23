# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.db.models.signals import m2m_changed, post_migrate, post_save


class CoreConfig(AppConfig):
    name = "apps.core"
    label = "core"
    verbose_name = "PHAEMA core"

    def ready(self):
        from django.contrib.auth import get_user_model
        from django.core import signals

        from . import checks  # noqa: F401 - registers the live-settings checks
        from . import models as core_models

        signals.request_started.connect(core_models.request_started, dispatch_uid="phaema-settings-start")
        signals.request_finished.connect(core_models.request_finished, dispatch_uid="phaema-settings-finish")

        from django.apps import apps as installed

        from .roles import PHAEMA_APPS, ensure_roles, sync_staff_status

        last = [config.label for config in installed.get_app_configs() if config.label in PHAEMA_APPS][-1]

        def create_roles(sender, **kwargs):
            if sender.label == last:  # every module's permissions now exist
                ensure_roles()

        post_migrate.connect(create_roles, dispatch_uid="phaema_create_roles", weak=False)

        User = get_user_model()

        def groups_changed(sender, instance, action, reverse, pk_set, **kwargs):
            if action not in ("post_add", "post_remove", "post_clear"):
                return
            if not reverse:  # user.groups changed
                sync_staff_status(instance)
            else:  # group.user_set changed
                users = User.objects.filter(pk__in=pk_set) if pk_set else instance.user_set.all()
                for user in users:
                    sync_staff_status(user)

        m2m_changed.connect(groups_changed, sender=User.groups.through, dispatch_uid="phaema_sync_staff", weak=False)

        def password_changed(sender, instance, created, raw=False, **kwargs):
            # Django sets _password only for a new password, not when it re-hashes the same one at sign-in, and clears
            # it after this signal.
            if created or raw or getattr(instance, "_password", None) is None:
                return
            from apps.ai.models import Connection

            for connection in Connection.objects.filter(user=instance, revoked_at__isnull=True):
                connection.end(reason="password changed")

        post_save.connect(password_changed, sender=User, dispatch_uid="phaema_password_changed", weak=False)

        # Any PDF saved on any record is queued to have the text in its scanned pages recognised.
        from .ocr import queue_record

        post_save.connect(queue_record, dispatch_uid="phaema_ocr_queue", weak=False)

        # A stored file goes when the last record using it is deleted or given another file.
        from django.db.models.signals import post_delete, pre_save

        from . import stored_files as files

        pre_save.connect(files.remember_old_files, dispatch_uid="phaema_files_old", weak=False)
        post_save.connect(files.remove_replaced, dispatch_uid="phaema_files_replaced", weak=False)
        post_delete.connect(files.remove_deleted, dispatch_uid="phaema_files_deleted", weak=False)

        # Access areas and cover go in the change log, so it is clear who could see what, and when.
        from . import audit
        from .models import AccessArea, ApiToken, Cover, SurveyorLevel

        audit.register(Cover)
        audit.register(AccessArea)
        audit.register(SurveyorLevel)
        audit.register(ApiToken)  # made, renamed and cancelled; the key's hash and last use are not logged

        def members_changed(sender, instance, action, reverse, pk_set, **kwargs):
            if action not in ("post_add", "post_remove") or not pk_set:
                return
            verb = "added" if action == "post_add" else "removed"
            if reverse:  # user.access_areas changed: instance is the user
                names = ", ".join(AccessArea.objects.filter(pk__in=pk_set).values_list("name", flat=True))
                audit._record(instance, "update", {"access areas": [None, f"{verb}: {names}"]})
            else:  # area.members changed
                for user in User.objects.filter(pk__in=pk_set):
                    audit._record(user, "update", {"access areas": [None, f"{verb}: {instance.name}"]})

        m2m_changed.connect(members_changed, sender=AccessArea.members.through, dispatch_uid="phaema_area_members",
                            weak=False)
