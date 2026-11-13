from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from accounts.roles import ROLE_ORDER


@require_GET
def robots_txt(request):
    return HttpResponse("User-agent: *\nDisallow: /\n", content_type="text/plain")


@login_required
def home(request):
    roles = sorted(request.user.role_names, key=lambda r: ROLE_ORDER.index(r) if r in ROLE_ORDER else 99)
    return render(request, "core/home.html", {"roles": roles})
