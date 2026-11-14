from datetime import datetime
from decimal import Decimal
from io import BytesIO

from django.contrib.auth.decorators import login_required, permission_required
from django.db import connection
from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone

from audit.log import log
from core.excel import as_text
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
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    rep = BY_KEY.get(key)
    if rep is None:
        raise Http404
    year = _year(request)
    rows, totals = run(rep, year)
    log(AuditEntry.Action.EXPORT, None, changes={"izvestaj": rep.access_name, "godina": year, "redovi": len(rows)})

    wb = Workbook()
    ws = wb.active
    ws.title = rep.title[:31]
    ws.append([f"{rep.form} · {rep.title}" + (f" · {year}" if year else "")])
    ws["A1"].font = Font(bold=True, size=12)
    ws.append([f"Извезено {timezone.localtime():%d.%m.%Y %H:%M}, {request.user.get_full_name() or request.user.username}"])
    ws.append([])
    ws.append([col.label for col in rep.columns])
    head = ws.max_row
    for cell in ws[head]:
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="E2E8F0")
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    for row in rows:
        out = []
        for col, v in zip(rep.columns, row):
            if isinstance(v, datetime):
                v = v.replace(tzinfo=None)  # Excel has no time zones; local time
            elif isinstance(v, Decimal):
                v = float(v)
            out.append(v)
        ws.append(out)
    if totals:
        ws.append(["Вкупно" if i == 0 else (float(t) if t is not None else None) for i, t in enumerate(totals)])
        for cell in ws[ws.max_row]:
            cell.font = Font(bold=True)
    for i, col in enumerate(rep.columns, start=1):
        letter = get_column_letter(i)
        ws.column_dimensions[letter].width = max(10, min(40, len(col.label) + 2))
        for cell in ws[letter][head:]:
            if col.kind == "dt":
                cell.number_format = "dd.mm.yyyy hh:mm"
            elif col.kind in ("num", "num1"):
                cell.number_format = "#,##0.0#" if col.kind == "num1" else "#,##0.##"
    ws.freeze_panes = ws.cell(row=head + 1, column=1)
    buf = BytesIO()
    as_text(wb).save(buf)
    name = f"{rep.access_name}{'_' + str(year) if year else ''}.xlsx"
    response = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = f'attachment; filename="{name}"'
    return response
