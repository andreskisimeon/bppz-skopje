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
