"""Attach uploaded files to a P-1 or P-2 sheet (shared by both sheet apps)."""

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction

from . import storage
from .models import Dokument


def handle_upload(request, form, sheet, sheet_field, folder_prefix):
    """Validate every file first, then save all or none. Returns the number of files saved."""
    if not form.is_valid():
        for errors in form.errors.values():
            for e in errors:
                messages.error(request, e)
        return 0
    files = form.cleaned_data["datoteki"]
    if len(files) > settings.DOCUMENT_MAX_FILES:
        messages.error(request, f"Најмногу {settings.DOCUMENT_MAX_FILES} датотеки одеднаш.")
        return 0
    try:
        checked = [(f, storage.validate_upload(f)) for f in files]
    except ValidationError as exc:
        for m in exc.messages:
            messages.error(request, m)
        return 0
    folder = storage.folder_for(folder_prefix, sheet.godina, sheet.reden_broj)
    saved = []
    try:
        with transaction.atomic():
            for upload, content_type in checked:
                rel, size, digest = storage.save(upload, folder)
                saved.append(rel)
                Dokument.objects.create(
                    **{sheet_field: sheet}, tip=form.cleaned_data["tip"], opis=form.cleaned_data["opis"],
                    ime_datoteka=rel.rsplit("/", 1)[-1], pateka=rel, golemina=size,
                    content_type=content_type, sha256=digest, created_by=request.user,
                )
    except Exception:
        for rel in saved:  # keep disk and database in step
            storage.absolute(rel).unlink(missing_ok=True)
        raise
    messages.success(request, f"Додадени датотеки: {len(saved)}")
    return len(saved)

