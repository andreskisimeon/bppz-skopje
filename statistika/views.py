from datetime import datetime

from django.contrib.auth.decorators import login_required, permission_required
from django.db import connection
from django.http import Http404
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone

from audit.log import log
from audit.models import AuditEntry
from p1.models import Pozar
from p2.models import Pozar2

from .reports import BY_KEY, REPORTS

MONTHS = ["", "јануари", "февруари", "март", "април", "мај", "јуни", "јули", "август", "септември", "октомври",
          "ноември", "декември"]


def _year(request):
    try:
        y = int(request.GET.get("godina", ""))
        return y if 1990 <= y <= 2100 else None
    except ValueError:
        return None


def run(report, year=None):
    sql, params = report.query(year)
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        rows = [list(r) for r in cursor.fetchall()]
    for row in rows:
        for i, v in enumerate(row):
            if isinstance(v, datetime):
                row[i] = timezone.localtime(v)
    totals = None
    if any(col.total for col in report.columns):
        totals = [sum((r[i] or 0) for r in rows) if col.total else None for i, col in enumerate(report.columns)]
    return rows, totals


def _years():
    years = set(Pozar.objects.values_list("godina", flat=True)) | set(Pozar2.objects.values_list("godina", flat=True))
    return sorted(years, reverse=True)


@login_required
@permission_required("statistika.view_statistika", raise_exception=True)
def index(request):
    groups = [("П-1 Пожари во објекти", [r for r in REPORTS if r.form == "P-1"]),
              ("П-2 Пожари на отворени простори", [r for r in REPORTS if r.form == "P-2"])]
    return render(request, "statistika/index.html", {"groups": groups})


@login_required
@permission_required("statistika.view_statistika", raise_exception=True)
def report(request, key):
    rep = BY_KEY.get(key)
    if rep is None:
        raise Http404
    year = _year(request)
    rows, totals = run(rep, year)
    sheet_url = "p1:uredi" if rep.form == "P-1" else "p2:uredi"
    # On screen a sheet link shows as "3/2026", so the separate year and number columns are left out
    # (the Excel file keeps them).
    links = bool(rep.columns) and rep.columns[0].kind == "link"
    shown = [i for i in range(len(rep.columns)) if not (links and i in (1, 2))]
    table = [[(rep.columns[i], row[i]) for i in shown] for row in rows]
    foot = [totals[i] for i in shown] if totals and any(t is not None for t in totals) else None
    return render(request, "statistika/report.html", {
        "r": rep, "rows": rows, "table": table, "heads": [rep.columns[i] for i in shown], "foot": foot,
        "totals": totals, "year": year, "years": _years(),
        "link_base": reverse(sheet_url, args=[0])[:-2], "month_col": [c.label for c in rep.columns].index("Месец")
        if "Месец" in [c.label for c in rep.columns] else -1, "months": MONTHS,
    })


@login_required
@permission_required("statistika.view_statistika", raise_exception=True)
def excel(request, key):
    from core.excel import workbook_response

    rep = BY_KEY.get(key)
    if rep is None:
        raise Http404
    year = _year(request)
    rows, totals = run(rep, year)
    log(AuditEntry.Action.EXPORT, None, changes={"izvestaj": rep.access_name, "godina": year, "redovi": len(rows)})
    if totals:
        rows = rows + [["Вкупно" if i == 0 else t for i, t in enumerate(totals)]]
    formats = {i: "#,##0.0#" if c.kind == "num1" else "#,##0.##" for i, c in enumerate(rep.columns) if c.kind in ("num", "num1")}
    title = (f"{rep.form} · {rep.title}" + (f" · {year}" if year else "")
             + f" · извезено {timezone.localtime():%d.%m.%Y %H:%M}, {request.user.get_full_name() or request.user.username}")
    return workbook_response([(rep.title, [c.label for c in rep.columns], rows)],
                             f"{rep.access_name}{'_' + str(year) if year else ''}.xlsx", title=title,
                             number_formats=formats, bold_last_row=bool(totals))
