from axes.signals import user_locked_out
from django.contrib.auth import get_user_model
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

from .log import log
from .models import AuditEntry


@receiver(user_logged_in, dispatch_uid="audit.logged_in")
def on_logged_in(sender, request, user, **kwargs):
    log(AuditEntry.Action.LOGIN_PASSWORD, user, request=request, user=user)


@receiver(user_logged_out, dispatch_uid="audit.logged_out")
def on_logged_out(sender, request, user, **kwargs):
    if user is not None:
        log(AuditEntry.Action.LOGOUT, user, request=request, user=user)


@receiver(user_login_failed, dispatch_uid="audit.login_failed")
def on_login_failed(sender, credentials, request=None, **kwargs):
    username = (credentials or {}).get("username", "")[:150]
    user = get_user_model().objects.filter(username=username).first()
    log(AuditEntry.Action.LOGIN_FAILED, user, request=request, user=None, username=username)


@receiver(user_locked_out, dispatch_uid="audit.locked_out")
def on_locked_out(sender, request, username=None, ip_address=None, **kwargs):
    username = (username or "")[:150]
    user = get_user_model().objects.filter(username=username).first()
    log(AuditEntry.Action.LOCKED_OUT, user, request=request, user=None, username=username)


def roles_changed(field):
    """m2m_changed handler for User.groups / User.user_permissions: who got or lost which role or permission."""

    def handler(sender, instance, action, pk_set, model, reverse, **kwargs):
        if reverse or action not in ("post_add", "post_remove", "pre_clear"):
            return
        if action == "pre_clear":  # clear() gives no pk_set afterwards: log what is being removed
            pk_set, action = set(getattr(instance, field).values_list("pk", flat=True)), "post_remove"
        if not pk_set:
            return
        names = sorted(str(o) for o in model.objects.filter(pk__in=pk_set))
        log(AuditEntry.Action.UPDATE, instance,
            changes={f"{field}_{'dodadeni' if action == 'post_add' else 'otstraneti'}": names})

    return handler
