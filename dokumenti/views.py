from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from audit.log import log
from audit.models import AuditEntry

from . import storage
from .models import Dokument


def _can_see(user, doc):
    sheet_perm = "p1.view_pozar" if doc.pozar_id else "p2.view_pozar2"
    return user.has_perm("dokumenti.view_dokument") and user.has_perm(sheet_perm)


@login_required
def otvori(request, pk):
    doc = get_object_or_404(Dokument, pk=pk)
    if not _can_see(request.user, doc):
        raise Http404
    try:
        path = storage.absolute(doc.pateka)
        handle = open(path, "rb")
    except (OSError, ValueError):
        raise Http404("Датотеката не постои или не е достапна.")
    log(AuditEntry.Action.VIEW, doc)
    inline = doc.content_type in storage.INLINE_TYPES and request.GET.get("download") is None
    response = FileResponse(handle, as_attachment=not inline, filename=doc.ime_datoteka,
                            content_type=doc.content_type or "application/octet-stream")
    response["Content-Security-Policy"] = "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; sandbox"
    response["Cache-Control"] = "private, no-store"
    return response


@login_required
@permission_required("dokumenti.delete_dokument", raise_exception=True)
@require_POST
def izbrisi(request, pk):
    doc = get_object_or_404(Dokument, pk=pk)
    rel = doc.pateka
    doc.delete()
    storage.absolute(rel).unlink(missing_ok=True)
    messages.success(request, f"Избришан е документот „{doc.ime_datoteka}“.")
    return redirect(f"{doc.sheet_url()}#{'t7' if doc.pozar_id else 't9'}")
