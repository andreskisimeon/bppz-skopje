"""Saving and reading attached files under DOCUMENTS_ROOT."""

import hashlib
from contextlib import contextmanager
import re
import unicodedata
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone

# Extension -> (content type, magic-byte prefixes). Only these can be uploaded.
ALLOWED = {
    ".pdf": ("application/pdf", [b"%PDF-"]),
    ".jpg": ("image/jpeg", [b"\xff\xd8\xff"]),
    ".jpeg": ("image/jpeg", [b"\xff\xd8\xff"]),
    ".png": ("image/png", [b"\x89PNG\r\n\x1a\n"]),
    ".tif": ("image/tiff", [b"II*\x00", b"MM\x00*"]),
    ".tiff": ("image/tiff", [b"II*\x00", b"MM\x00*"]),
}
# Shown in the browser; everything else is downloaded.
INLINE_TYPES = {"application/pdf", "image/jpeg", "image/png"}


def in_database():
    return getattr(settings, "DOCUMENTS_IN_DATABASE", False)


def root():
    return Path(settings.DOCUMENTS_ROOT)


def safe_name(name):
    """Keep letters (Cyrillic too), digits, dot, dash, underscore; no path parts."""
    name = unicodedata.normalize("NFC", Path(name).name).strip()
    stem, dot, ext = name.rpartition(".")
    if not dot:
        stem, ext = name, ""
    stem = re.sub(r"[^\w\-]+", "_", stem, flags=re.UNICODE).strip("._") or "datoteka"
    ext = re.sub(r"[^\w]+", "", ext)
    # The disk allows 255 bytes per name and a Cyrillic letter takes two; room is left for the time added in save().
    stem = stem[:120].encode()[:200].decode(errors="ignore")
    return stem + ("." + ext.lower()[:10] if ext else "")


def validate_upload(upload):
    ext = Path(upload.name).suffix.lower()
    if ext not in ALLOWED:
        raise ValidationError(
            f"„{upload.name}“: дозволени се само {', '.join(sorted(e.lstrip('.') for e in ALLOWED))}."
        )
    if upload.size > settings.DOCUMENT_MAX_BYTES:
        raise ValidationError(
            f"„{upload.name}“ е поголема од {settings.DOCUMENT_MAX_BYTES // (1024 * 1024)} MB."
        )
    content_type, magics = ALLOWED[ext]
    head = upload.read(16)
    upload.seek(0)
    if not any(head.startswith(m) for m in magics):
        raise ValidationError(f"„{upload.name}“: содржината не одговара на видот на датотеката.")
    return content_type


def folder_for(sheet_prefix, godina, broj):
    parts = ([sheet_prefix] if sheet_prefix else []) + [str(godina), str(broj)]
    return Path(*parts)


def save(upload, relative_folder):
    """Write the upload; return (relative path, size, sha256). Never overwrites."""
    folder = root() / relative_folder
    folder.mkdir(parents=True, exist_ok=True)
    name = safe_name(upload.name)
    target = folder / name
    if target.exists():
        target = folder / f"{timezone.localtime():%Y%m%d_%H%M%S}_{name}"
    n = 1
    while True:  # "xb" claims the name atomically: two uploads of scan.pdf at once get two files
        try:
            out = open(target, "xb")
            break
        except FileExistsError:
            target = folder / f"{timezone.localtime():%Y%m%d_%H%M%S}_{n}_{name}"
            n += 1
    digest = hashlib.sha256()
    size = 0
    try:  # from here on the file is ours: cleanup can never remove another upload's file
        with out:
            for chunk in upload.chunks():
                digest.update(chunk)
                size += len(chunk)
                out.write(chunk)
    except BaseException:
        target.unlink(missing_ok=True)  # no half-written file without a database row
        raise
    rel = target.relative_to(root()).as_posix()
    if in_database():
        from .models import SodrzinaDokument

        SodrzinaDokument.objects.create(pateka=rel, sodrzina=target.read_bytes())
    return rel, size, digest.hexdigest()


@contextmanager
def removed_on_error():
    """Collect the paths of files saved inside a database transaction; if anything fails they are deleted,
    because a rollback does not undo writes to disk."""
    saved = []
    try:
        yield saved
    except BaseException:
        for rel in saved:
            delete(rel)
        raise


def _checked(relative):
    path = (root() / relative).resolve()
    if root().resolve() not in path.parents:
        raise ValueError("Path outside the documents folder")
    return path


def absolute(relative):
    """Path of the file on disk; restored from the database copy first if the disk lost it."""
    path = _checked(relative)
    if not path.exists() and in_database():
        from .models import SodrzinaDokument

        copy = SodrzinaDokument.objects.filter(pateka=relative).first()
        if copy is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(bytes(copy.sodrzina))
    return path


def delete(relative):
    """Remove the file from disk and its database copy."""
    _checked(relative).unlink(missing_ok=True)
    from .models import SodrzinaDokument

    SodrzinaDokument.objects.filter(pateka=relative).delete()
