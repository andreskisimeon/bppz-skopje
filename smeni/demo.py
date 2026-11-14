"""DEMO employees: the same 240 fictional firefighters the commander's demo generates (tests/fixtures)."""

import json
from datetime import date
from pathlib import Path

from django.conf import settings

FIXTURE = Path(settings.BASE_DIR) / "tests" / "fixtures" / "commander_demo_2026_11.json"
LEAVE_TYPES = {"vacation": "GO", "sick": "B", "paid_leave": "PO"}


def load_fixture():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def create_demo_employees(with_absences=True):
    from .models import Otsustvo, Vraboten

    data = load_fixture()
    by_id = {}
    for i, e in enumerate(data["employees"]):
        v, _ = Vraboten.objects.get_or_create(
            sluzben_broj=e["badge"],
            defaults=dict(ime=e["first"], prezime=e["last"], smena_id=e["shift"], rabotno_mesto=e["role"],
                          stanica=e["station"], veroispoved=e["religion"], nacionalnost=e["nationality"],
                          redosled=i % 60 + 1),
        )
        by_id[e["id"]] = v
    if with_absences:
        for leave in data["leaves"]:
            v = by_id[leave["employeeId"]]
            od, do = date.fromisoformat(leave["startDate"]), date.fromisoformat(leave["endDate"])
            Otsustvo.objects.get_or_create(vraboten=v, od=od, do=do,
                                           defaults={"vid": LEAVE_TYPES[leave["type"]], "zabeleska": "DEMO"})
    return by_id


LEAVES = Path(settings.BASE_DIR) / "tests" / "fixtures" / "commander_leaves_2026_11.json"


def create_commander_leaves():
    """Absences entered in the commander's app (export of 14.11.2026, test data only).

    Skips records of people who are not among the 240 staff, and records that overlap one already entered
    (the app allowed two absences on the same day; this system does not, and keeps the longer one). Returns (created, skipped).
    """
    from .models import Otsustvo, Vraboten

    staff = {v.sluzben_broj: v for v in Vraboten.objects.all()}
    by_id = {e["id"]: staff.get(e["badge"]) for e in load_fixture()["employees"]}
    created, skipped = 0, []
    leaves = json.loads(LEAVES.read_text(encoding="utf-8"))
    # Longest first, so that of two overlapping records the one covering more days is kept.
    leaves.sort(key=lambda l: (date.fromisoformat(l["startDate"]) - date.fromisoformat(l["endDate"]), l["startDate"]))
    for leave in leaves:
        v = by_id.get(leave["employeeId"])
        if v is None:
            skipped.append((leave["employeeName"], leave["startDate"], "не е меѓу 240-те вработени"))
            continue
        od, do = date.fromisoformat(leave["startDate"]), date.fromisoformat(leave["endDate"])
        if Otsustvo.objects.filter(vraboten=v, od=od, do=do).exists():
            continue
        if Otsustvo.objects.filter(vraboten=v, od__lte=do, do__gte=od).exists():
            skipped.append((leave["employeeName"], leave["startDate"], "се преклопува со друго отсуство"))
            continue
        Otsustvo.objects.create(vraboten=v, od=od, do=do, vid=LEAVE_TYPES[leave["type"]],
                                zabeleska=leave["note"] or "DEMO")
        created += 1
    return created, skipped
