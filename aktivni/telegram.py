"""
Telegram: a new fire is sent to the Telegram group of its shift (the squad on duty), with a map pin.

Set up (docs/TELEGRAM.md): a bot from @BotFather, its token in .env (TELEGRAM_BOT_TOKEN, `bppz-telegram token`),
the bot added to each squad's group, and each group's id on its shift (`bppz-telegram groups` / `set`).
Without a token nothing is sent and nothing changes in the program.

Only new fires are sent (decided with the user, 13.12.2026): type, address, municipality, time, shift, who leads,
vehicles, description, a link to the fire in the program, and the pin. This goes through Telegram's servers
(an outside service, docs/QUESTIONS.md 30). Sent after the fire is saved, in the background: a slow or
unreachable Telegram never delays or blocks entering the fire; the result is shown on the fire's page.
"""

import html
import http.client
import json
import logging
import threading
import urllib.error
import urllib.request
from datetime import timedelta

from django.conf import settings
from django.db import close_old_connections, connection, transaction
from django.db.models import Q
from django.utils import timezone

log = logging.getLogger(__name__)
TIMEOUT = 8  # seconds per network step: "send again" waits for it
PENDING = "Се испраќа"  # saved on the fire until the background send finishes
RESEND_AFTER = 120  # seconds: a send still "on its way" after this has died (the server restarted meanwhile)
MAX_OPIS, MAX_VOZILA = 3000, 400  # Telegram takes at most 4096 characters per message
ICONS = {"objekt": "🏠", "vozilo": "🚗", "otvoren": "🌲", "drugo": "🔥"}


class TelegramError(Exception):
    def __init__(self, description, migrate_to=None, unknown=False):
        super().__init__(description)
        self.migrate_to = migrate_to
        self.unknown = unknown  # the request went out but no answer came: Telegram may have delivered it


def enabled():
    return bool(settings.TELEGRAM_BOT_TOKEN)


def can_resend(fire):
    """"Send again" is offered unless a send started under 2 minutes ago is still on its way (no double message)."""
    if not fire.telegram.startswith(PENDING):
        return True
    return (timezone.now() - (fire.telegram_pocetok or fire.created_at)).total_seconds() > RESEND_AFTER


def claim(fire):
    """Mark the fire as being sent. False when someone else is sending it now, or it was sent a few seconds ago (a
    double click): one update in the database, so of two requests at once only one gets it."""
    now = timezone.now()
    busy = (Q(telegram__startswith=PENDING, telegram_pocetok__gt=now - timedelta(seconds=RESEND_AFTER))
            | Q(telegram__startswith="Испратено", telegram_pocetok__gt=now - timedelta(seconds=10)))
    return bool(type(fire).objects.filter(pk=fire.pk).exclude(busy).update(
        telegram=f"{PENDING}… ({timezone.localtime(now):%H:%M})", telegram_pocetok=now))


def call(method, **params):
    """One Bot API call; the result, or TelegramError with Telegram's own explanation."""
    url = f"{settings.TELEGRAM_API_BASE.rstrip('/')}/bot{settings.TELEGRAM_BOT_TOKEN}/{method}"
    req = urllib.request.Request(url, data=json.dumps(params).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310 (fixed Telegram URL from settings)
            data = json.load(r)
    except ValueError:  # a page that is not Telegram's answer (e.g. a proxy's error page)
        raise TelegramError("Telegram не одговара (неочекуван одговор)") from None
    except urllib.error.HTTPError as e:  # Telegram answers errors with a JSON body too
        try:
            data = json.load(e)
        except (ValueError, OSError, http.client.HTTPException):  # not JSON, or cut off
            raise TelegramError(f"HTTP {e.code}") from None
    except urllib.error.URLError as e:  # no connection: nothing went out
        raise TelegramError(f"Telegram не одговара ({e.reason})") from None
    except (OSError, http.client.HTTPException) as e:  # connected and sent, but the answer did not come (in time)
        raise TelegramError(f"Telegram не одговори навреме ({e or type(e).__name__})", unknown=True) from None
    if not isinstance(data, dict) or not data.get("ok"):
        data = data if isinstance(data, dict) else {}
        params_ = data.get("parameters") or {}
        raise TelegramError(data.get("description", "непозната грешка"), params_.get("migrate_to_chat_id"))
    return data["result"]


def message_text(fire, link=""):
    e = html.escape
    when = timezone.localtime(fire.prijaven).strftime("%d.%m.%Y %H:%M")
    place = ", ".join(x for x in (fire.adresa, fire.opstina.naziv if fire.opstina else "") if x) or "без адреса"
    lines = [f"{ICONS.get(fire.vid, '🔥')} <b>НОВ ПОЖАР: {e(fire.get_vid_display())}</b>",
             f"📍 <b>{e(place)}</b>",
             f"🕒 Пријавен: {when}"]
    if fire.smena:
        lines.append(f"👥 {e(str(fire.smena))}")
    if fire.rakovodi:
        lines.append(f"👤 Раководи: {e(fire.rakovodi)}")
    if fire.pozarnikari:
        lines.append(f"🧑‍🚒 Пожарникари: {fire.pozarnikari}")
    if fire.vozila_list:
        vozila = ", ".join(fire.vozila_list)
        lines.append(f"🚒 Возила: {e(vozila if len(vozila) <= MAX_VOZILA else vozila[:MAX_VOZILA].rstrip() + '…')}")
    if fire.opis:
        opis = fire.opis.strip()
        if len(opis) > MAX_OPIS:
            opis = opis[:MAX_OPIS].rstrip() + "… (целиот опис е во системот)"
        lines += ["", e(opis)]
    lines += ["", f'🧭 <a href="https://www.google.com/maps/dir/?api=1&amp;destination={fire.lat},{fire.lng}">Навигација до местото</a>']
    if link:
        lines.append(f'🔗 <a href="{e(link)}">Пожарот во системот</a>')
    return "\n".join(lines)


def _to_chat(smena, method, **params):
    """Call for the shift's group; a group Telegram moved to a new id (made a supergroup) is followed once."""
    try:
        return call(method, chat_id=smena.telegram_chat_id, **params)
    except TelegramError as err:
        if not err.migrate_to:
            raise
        type(smena).objects.filter(pk=smena.pk).update(telegram_chat_id=str(err.migrate_to))
        smena.telegram_chat_id = str(err.migrate_to)
        return call(method, chat_id=smena.telegram_chat_id, **params)


def send_fire(fire, link=""):
    """Send now; returns the text saved on the fire (shown on its page)."""
    from .models import AktivenPozar

    now = timezone.localtime().strftime("%d.%m.%Y %H:%M")
    if not enabled():
        result = ""
    elif not fire.smena:
        result = f"Не е испратено ({now}): пожарот нема смена."
    elif not fire.smena.telegram_chat_id:
        result = f"Не е испратено ({now}): {fire.smena} нема поставено Telegram група."
    else:
        try:
            msg = _to_chat(fire.smena, "sendMessage", text=message_text(fire, link), parse_mode="HTML",
                           link_preview_options={"is_disabled": True})
        except TelegramError as err:
            log.warning("Telegram: fire %s not sent: %s", fire.pk, err)
            result = (f"Можеби е испратено ({now}): {err}. Проверете во групата пред да испратите повторно."
                      if err.unknown else f"Не е испратено ({now}): {err}")[:250]
        else:
            try:
                _to_chat(fire.smena, "sendLocation", latitude=float(fire.lat), longitude=float(fire.lng),
                         reply_parameters={"message_id": msg["message_id"], "allow_sending_without_reply": True})
                result = f"Испратено во Telegram групата на {fire.smena}, {now}."
            except TelegramError as err:  # the message is there: say so, so it is not sent twice
                log.warning("Telegram: fire %s sent without its pin: %s", fire.pk, err)
                result = f"Испратено без пин во групата на {fire.smena}, {now} ({err})"[:250]
    if result:
        # update(): does not touch updated_at, so a form someone has open is not taken as changed meanwhile
        AktivenPozar.objects.filter(pk=fire.pk).update(telegram=result)
        fire.telegram = result
    return result


def _send_in_background(pk, link):
    from .models import AktivenPozar

    close_old_connections()
    try:
        fire = AktivenPozar.objects.select_related("smena", "opstina").filter(pk=pk).first()
        if fire:
            send_fire(fire, link)
    except Exception:  # never let the thread die silently
        log.exception("Telegram: fire %s", pk)
    finally:
        connection.close()


def send_after_save(fire, link=""):
    """After the transaction that saved the fire commits: send in a background thread (inline in tests)."""
    if not enabled():
        return
    claim(fire)  # in the same transaction: the fire's page says it is on its way (not "send now")
    if settings.TELEGRAM_BACKGROUND:
        transaction.on_commit(lambda: threading.Thread(target=_send_in_background, args=(fire.pk, link),
                                                       daemon=True).start())
    else:
        transaction.on_commit(lambda: send_fire(type(fire).objects.select_related("smena", "opstina").get(pk=fire.pk), link))
