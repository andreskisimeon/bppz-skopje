from django.contrib.auth.models import Group
from django_otp import DEVICE_ID_SESSION_KEY
from django_otp.oath import TOTP
from django_otp.plugins.otp_totp.models import TOTPDevice

from accounts.models import User

PASSWORD = "Tocna-Lozinka-2026!"


def make_user(username="petar", roles=(), must_change_password=False, **extra):
    user = User.objects.create_user(username=username, password=PASSWORD, must_change_password=must_change_password, **extra)
    for role in roles:
        user.groups.add(Group.objects.get(name=role))
    return user


def add_device(user):
    return TOTPDevice.objects.create(user=user, name="test", confirmed=True)


def code_for(device, offset_steps=0):
    totp = TOTP(device.bin_key, device.step, device.t0, device.digits, device.drift + offset_steps)
    return f"{totp.token():0{device.digits}d}"


def login_fully(client, user):
    """Log in with both steps done, bypassing the forms."""
    device = TOTPDevice.objects.filter(user=user, confirmed=True).first() or add_device(user)
    client.force_login(user)
    session = client.session
    session[DEVICE_ID_SESSION_KEY] = device.persistent_id
    session.save()
    return device


def complete_fields(model, rules, times):
    """POST values that satisfy every completeness rule of a sheet: the first field of each rule gets a valid value.
    `times` gives the date-times (they must follow each other). Да / Не answers are "Не" (2), so no extra field
    becomes required."""
    from django.db import models as m

    data = dict(times)
    for rule in rules:
        if rule.conditions:
            continue
        name = rule.fields[0]
        if name in data:
            continue
        f = model._meta.get_field(name)
        if isinstance(f, m.ForeignKey):
            target = f.related_model
            data[name] = "2" if target.__name__ == "DaNe" else str(
                target.objects.filter(aktiven=True).order_by("sifra").values_list("pk", flat=True).first())
        elif isinstance(f, m.DateTimeField):
            raise KeyError(f"time for {name}")
        elif isinstance(f, m.DateField):
            data[name] = "2026-05-02"
        elif isinstance(f, (m.CharField, m.TextField)):
            data[name] = "Тест"
        else:
            data[name] = "1"
    return data
