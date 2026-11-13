from django.contrib.auth.decorators import login_required
from django.db.models import Count, Value
from django.http import Http404
from django.shortcuts import render

from .models import CODEBOOK_MODELS

BY_TABLE = {m.access_table.lower(): m for m in CODEBOOK_MODELS}
FORM_TITLES = [("", "Општи"), ("P-1", "Лист П-1"), ("P-2", "Лист П-2")]


def _visible(user):
    return [m for m in CODEBOOK_MODELS if user.has_perm(f"codebooks.view_{m._meta.model_name}")]


@login_required
def index(request):
    models = _visible(request.user)
    counts = _counts(models)
    groups = []
    for form, title in FORM_TITLES:
        items = [
            {
                "model": m,
                "slug": m.access_table.lower(),
                "name": m._meta.verbose_name.replace("П-2: ", ""),
                "count": counts[m],
                "admin_url": f"admin:codebooks_{m._meta.model_name}_changelist",
                "can_edit": request.user.has_perm(f"codebooks.change_{m._meta.model_name}"),
            }
            for m in models
            if m.form == form
        ]
        if items:
            groups.append((title, items))
    return render(request, "codebooks/index.html", {"groups": groups, "total": len(models)})


def _counts(models):
    """Row count of every codebook in one query (one UNION ALL) instead of one query per table."""
    if not models:
        return {}
    qs = [m.objects.order_by().annotate(t=Value(i)).values("t").annotate(n=Count("pk")).values("t", "n")
          for i, m in enumerate(models)]
    by_index = {row["t"]: row["n"] for row in qs[0].union(*qs[1:], all=True)}
    return {m: by_index.get(i, 0) for i, m in enumerate(models)}


@login_required
def detail(request, table):
    model = BY_TABLE.get(table.lower())
    if model is None or not request.user.has_perm(f"codebooks.view_{model._meta.model_name}"):
        raise Http404
    return render(
        request,
        "codebooks/detail.html",
        {
            "model": model,
            "name": model._meta.verbose_name.replace("П-2: ", ""),
            "rows": model.objects.all(),
            "can_edit": request.user.has_perm(f"codebooks.change_{model._meta.model_name}"),
            "admin_url": f"admin:codebooks_{model._meta.model_name}_changelist",
        },
    )
