from audit.log import log
from audit.models import AuditEntry


def teskotii_changed(sender, instance, action, pk_set, **kwargs):
    """Log 10.VII changes on the sheet itself (the Access log had no history at all)."""
    if action not in ("post_add", "post_remove") or not pk_set:
        return
    key = "teskotii_dodadeni" if action == "post_add" else "teskotii_otstraneti"
    log(AuditEntry.Action.UPDATE, instance, changes={key: sorted(pk_set)})
