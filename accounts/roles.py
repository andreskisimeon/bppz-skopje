"""
The five roles from PLAN.md, kept as Django groups.

ROLES is the single source of truth: `sync_roles()` runs after every migrate and
makes each group's permissions match exactly what is listed here. Permissions
for P-1 / P-2 / shifts are added here as those modules are built.
"""

from django.contrib.auth.models import Group, Permission

ADMINISTRATOR = "Администратор"
COMMANDER = "Командир"
SHIFT_LEADER = "Раководител на смена"
DATA_ENTRY = "Внесувач на податоци"
READ_ONLY = "Само читање (статистика)"


def _codebook_perms(*actions):
    from codebooks.models import CODEBOOK_MODELS

    return [f"codebooks.{action}_{m._meta.model_name}" for m in CODEBOOK_MODELS for action in actions]


P1_READ = ["p1.view_pozar", "p1.print_pozar", "dokumenti.view_dokument"]
P1_WRITE = P1_READ + ["p1.add_pozar", "p1.change_pozar", "dokumenti.add_dokument"]
P1_ALL = P1_WRITE + ["p1.delete_pozar", "dokumenti.delete_dokument"]


def role_definitions():
    view_codebooks = _codebook_perms("view")
    return {
        ADMINISTRATOR: (
            _codebook_perms("view", "add", "change", "delete")
            + P1_ALL
            + [
                "accounts.view_user",
                "accounts.add_user",
                "accounts.change_user",
                "auth.view_group",
                "audit.view_auditentry",
            ]
        ),
        COMMANDER: view_codebooks + P1_WRITE + ["audit.view_auditentry"],
        SHIFT_LEADER: view_codebooks + P1_WRITE,
        DATA_ENTRY: view_codebooks + P1_WRITE,
        READ_ONLY: view_codebooks + P1_READ,
    }


ROLE_ORDER = [ADMINISTRATOR, COMMANDER, SHIFT_LEADER, DATA_ENTRY, READ_ONLY]


def sync_roles(**kwargs):
    for name, perm_names in role_definitions().items():
        group, _ = Group.objects.get_or_create(name=name)
        perms = []
        for full in perm_names:
            app_label, codename = full.split(".", 1)
            try:
                perms.append(Permission.objects.get(content_type__app_label=app_label, codename=codename))
            except Permission.DoesNotExist as exc:
                raise RuntimeError(f"Role {name!r} refers to unknown permission {full!r}") from exc
        group.permissions.set(perms)
