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
