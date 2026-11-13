"""
Writing to the audit log.

`log()` records one event. `track(Model)` makes every create / update / delete of
that model write an entry with the changed fields (old -> new).
"""

from django.contrib.contenttypes.models import ContentType
from django.db.models.signals import post_delete, post_save, pre_save

from core.net import client_ip

from .context import current_request, system_actor
from .models import AuditEntry

_tracked = {}


def _actor(request, user):
    if user is None and request is not None:
        u = getattr(request, "user", None)
        if u is not None and u.is_authenticated:
            user = u
    return user


def log(action, obj=None, *, request=None, user=None, username="", changes=None):
    request = request or current_request.get()
    user = _actor(request, user)
    entry = AuditEntry(
        action=action,
        user=user,
        username=(username or (user.get_username() if user else "") or system_actor.get())[:150],
        changes=changes or {},
        ip_address=client_ip(request),
        path=(request.path[:255] if request is not None else ""),
    )
    if obj is not None:
        entry.content_type = ContentType.objects.get_for_model(obj, for_concrete_model=False)
        entry.object_id = str(obj.pk)
        entry.object_repr = str(obj)[:255]
    entry.save()
    return entry


def _serialize(value):
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return str(value)


def _snapshot(instance, fields):
    return {f.name: _serialize(getattr(instance, f.attname)) for f in fields}


def track(model, exclude=()):
    """
    Register a model for automatic change logging. Fields in `exclude` are never
    written to the log (use it for secrets such as password hashes).
    """
    _tracked[model] = [f for f in model._meta.concrete_fields if f.name not in exclude]
    uid = f"audit.{model._meta.label}"
    pre_save.connect(_pre_save, sender=model, dispatch_uid=uid + ".pre", weak=False)
    post_save.connect(_post_save, sender=model, dispatch_uid=uid + ".post", weak=False)
    post_delete.connect(_post_delete, sender=model, dispatch_uid=uid + ".del", weak=False)


def is_tracked(model):
    return model in _tracked


def _pre_save(sender, instance, raw=False, **kwargs):
    instance._audit_before = None
    if raw or instance._state.adding or instance.pk is None:
        return
    try:
        old = sender._default_manager.get(pk=instance.pk)
    except sender.DoesNotExist:
        return
    instance._audit_before = _snapshot(old, _tracked[sender])


def _post_save(sender, instance, created, raw=False, **kwargs):
    if raw:
        return
    after = _snapshot(instance, _tracked[sender])
    before = getattr(instance, "_audit_before", None)
    if created or before is None:
        log(AuditEntry.Action.CREATE, instance, changes={k: [None, v] for k, v in after.items()})
        return
    diff = {k: [before.get(k), v] for k, v in after.items() if before.get(k) != v}
    if diff:
        log(AuditEntry.Action.UPDATE, instance, changes=diff)


def _post_delete(sender, instance, **kwargs):
    before = _snapshot(instance, _tracked[sender])
    log(AuditEntry.Action.DELETE, instance, changes={k: [v, None] for k, v in before.items()})
