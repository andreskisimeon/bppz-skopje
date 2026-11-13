"""Writing .xlsx downloads (one sheet per table) for the Преглед во Excel buttons."""

import re
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO

from django.http import HttpResponse
from django.utils import timezone


def cell(value):
    if isinstance(value, datetime):
        if timezone.is_aware(value):
            value = timezone.localtime(value)
        return value.replace(tzinfo=None)  # Excel has no time zones: local time
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, bool):
        return "Да" if value else "Не"
    return value


def workbook_response(tabs, filename, title=""):
    """tabs: [(sheet name, [column headers], [rows])]. Returns an HttpResponse with the .xlsx."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    wb.remove(wb.active)
    for name, headers, rows in tabs:
        # Excel tab names: max 31 characters, none of []:*?/\
        ws = wb.create_sheet(re.sub(r"[\[\]:*?/\\]", "-", name)[:31].strip())
        start = 1
        if title:
            ws.append([title])
            ws["A1"].font = Font(bold=True)
            ws.append([])
            start = 3
        ws.append(headers)
        for c in ws[start]:
            c.font = Font(bold=True)
            c.fill = PatternFill("solid", fgColor="E2E8F0")
            c.alignment = Alignment(wrap_text=True, vertical="top")
        for row in rows:
            ws.append([cell(v) for v in row])
        for i, h in enumerate(headers, start=1):
            col = get_column_letter(i)
            ws.column_dimensions[col].width = max(10, min(36, len(str(h)) + 2))
            for c in ws[col][start:]:
                if isinstance(c.value, datetime):
                    c.number_format = "dd.mm.yyyy hh:mm"
                elif isinstance(c.value, date):
                    c.number_format = "dd.mm.yyyy"
        ws.freeze_panes = ws.cell(row=start + 1, column=3)
        ws.auto_filter.ref = f"A{start}:{get_column_letter(len(headers))}{max(start, ws.max_row)}"
    buf = BytesIO()
    wb.save(buf)
    response = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response
