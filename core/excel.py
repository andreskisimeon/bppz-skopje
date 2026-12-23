"""Writing .xlsx downloads (one sheet per table) for the Преглед во Excel buttons."""

import re
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO

from django.http import HttpResponse
from django.utils import timezone
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE


def cell(value):
    if isinstance(value, datetime):
        if timezone.is_aware(value):
            value = timezone.localtime(value)
        return value.replace(tzinfo=None)  # Excel has no time zones: local time
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, bool):
        return "Да" if value else "Не"
    if isinstance(value, str):  # control characters (from pasted text) are not allowed in .xlsx
        return ILLEGAL_CHARACTERS_RE.sub("", value)
    return value


def as_text(wb):
    """User-typed text that starts with "=" must stay text: openpyxl would store it as a live formula
    (a broken cell, or a HYPERLINK someone typed into a note running on the reader's PC)."""
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if c.data_type == "f":
                    c.data_type = "s"
    return wb


def workbook_response(tabs, filename, title="", number_formats=None, bold_last_row=False):
    """tabs: [(sheet name, [column headers], [rows])]. Returns an HttpResponse with the .xlsx.
    number_formats: {column index: Excel number format} for the first tab, or a list with one per tab.
    bold_last_row: a totals row; True, or the list of tabs that have one."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    wb.remove(wb.active)
    if not isinstance(number_formats, list):
        number_formats = [number_formats]
    for tab, (name, headers, rows) in enumerate(tabs):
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
        if rows and (tab in bold_last_row if isinstance(bold_last_row, list) else bold_last_row):
            for c in ws[ws.max_row]:
                c.font = Font(bold=True)
        formats = number_formats[tab] if tab < len(number_formats) else None
        for i, h in enumerate(headers, start=1):
            col = get_column_letter(i)
            ws.column_dimensions[col].width = max(10, min(36, len(str(h)) + 2))
            for c in ws[col][start:]:
                if isinstance(c.value, datetime):
                    c.number_format = "dd.mm.yyyy hh:mm"
                elif isinstance(c.value, date):
                    c.number_format = "dd.mm.yyyy"
                elif formats and (i - 1) in formats:
                    c.number_format = formats[i - 1]
        ws.freeze_panes = ws.cell(row=start + 1, column=3)
        ws.auto_filter.ref = f"A{start}:{get_column_letter(len(headers))}{max(start, ws.max_row)}"
    buf = BytesIO()
    as_text(wb).save(buf)
    response = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response
