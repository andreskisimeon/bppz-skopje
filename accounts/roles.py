"""
The five roles from PLAN.md, kept as Django groups.

ROLES is the single source of truth: `sync_roles()` runs after every migrate and
makes each group's permissions match exactly what is listed here. Permissions
for P-1 / P-2 / shifts are added here as those modules are built.
"""

from django.contrib.auth.models import Group, Permission

ADMINISTRATOR = "Администратор"
COMMANDER = "Командант"  # on top: all shifts
SHIFT_LEADER = "Командир на смена"  # one shift (User.smena)

# Earlier names, renamed in place so existing accounts keep their role.
RENAMED = [("Командир", COMMANDER), ("Раководител на смена", SHIFT_LEADER)]
DATA_ENTRY = "Внесувач на податоци"
READ_ONLY = "Само читање (статистика)"


def _codebook_perms(*actions):
    from codebooks.models import CODEBOOK_MODELS

    return [f"codebooks.{action}_{m._meta.model_name}" for m in CODEBOOK_MODELS for action in actions]


SHEETS_READ = [
    "statistika.view_statistika",
    "p1.view_pozar", "p1.print_pozar", "p2.view_pozar2", "p2.print_pozar2", "dokumenti.view_dokument",
]
SHEETS_WRITE = SHEETS_READ + [
    "p1.add_pozar", "p1.change_pozar", "p2.add_pozar2", "p2.change_pozar2", "dokumenti.add_dokument",
]
SHEETS_ALL = SHEETS_WRITE + ["p1.delete_pozar", "p2.delete_pozar2", "dokumenti.delete_dokument"]


SHIFTS_VIEW = ["smeni.view_raspored", "smeni.view_praznik"]

# Active fires: everyone sees the map; administrators, the Commandant and shift commanders add and update fires.
FIRES_VIEW = ["aktivni.view_aktivenpozar"]
FIRES_EDIT = FIRES_VIEW + ["aktivni.add_aktivenpozar", "aktivni.change_aktivenpozar"]
FIRES_ALL = FIRES_EDIT + ["aktivni.delete_aktivenpozar"]
# Vehicle log: everyone sees it; those who enter fires enter trips; the Commandant and administrators keep the list.
VEHICLES_VIEW = ["vozila.view_vozilo", "vozila.view_izlez"]
VEHICLES_EDIT = VEHICLES_VIEW + ["vozila.add_izlez", "vozila.change_izlez"]
VEHICLES_ALL = VEHICLES_EDIT + ["vozila.delete_izlez", "vozila.add_vozilo", "vozila.change_vozilo"]
# Shift commander: hours, staff, absences and sick-leave notes of their own shift only (views filter by User.smena).
SHIFTS_LEADER = SHIFTS_VIEW + [
    "smeni.view_casovi", "smeni.view_vraboten", "smeni.view_otsustvo", "smeni.view_bolovanje_detali",
]
# Commandant: every shift, manages staff and absences.
SHIFTS_COMMANDER = SHIFTS_LEADER + [
    "smeni.view_site_smeni", "smeni.add_otsustvo", "smeni.change_otsustvo", "smeni.delete_otsustvo",
    "smeni.add_vraboten", "smeni.change_vraboten", "smeni.view_smena", "smeni.view_licni_podatoci",
]
# The assistant (asistent/) shows each person only what their own role shows.
ASSISTANT = ["asistent.koristi"]
SHIFTS_ADMIN = SHIFTS_COMMANDER + [
    "smeni.change_smena", "smeni.add_praznik", "smeni.change_praznik", "smeni.delete_praznik",
    "smeni.view_postavki", "smeni.change_postavki",
]


def role_definitions():
    view_codebooks = _codebook_perms("view")
    return {
        ADMINISTRATOR: (
            _codebook_perms("view", "add", "change")  # no delete: start.sh re-imports deleted codes; deactivate instead
            + SHEETS_ALL
            + SHIFTS_ADMIN
            + FIRES_ALL
            + VEHICLES_ALL
            + ASSISTANT
            + [
                "accounts.view_user",
                "accounts.add_user",
                "accounts.change_user",
                "auth.view_group",
                "audit.view_auditentry",
            ]
        ),
        COMMANDER: view_codebooks + SHEETS_WRITE + SHIFTS_COMMANDER + FIRES_EDIT + VEHICLES_ALL + ASSISTANT + ["audit.view_auditentry"],
        SHIFT_LEADER: view_codebooks + SHEETS_WRITE + SHIFTS_LEADER + FIRES_EDIT + VEHICLES_EDIT + ASSISTANT,
        DATA_ENTRY: view_codebooks + SHEETS_WRITE + SHIFTS_VIEW + FIRES_VIEW + VEHICLES_VIEW,
        READ_ONLY: view_codebooks + SHEETS_READ + SHIFTS_VIEW + FIRES_VIEW + VEHICLES_VIEW,
    }


ROLE_ORDER = [ADMINISTRATOR, COMMANDER, SHIFT_LEADER, DATA_ENTRY, READ_ONLY]


def sync_roles(**kwargs):
    for old, new in RENAMED:
        if Group.objects.filter(name=old).exists() and not Group.objects.filter(name=new).exists():
            Group.objects.filter(name=old).update(name=new)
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
