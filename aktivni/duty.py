"""Which squad was on duty at a given moment, with its commander and how many of its people were at work."""

from datetime import timedelta

from django.utils import timezone

from smeni import days, raspored
from smeni.models import Postavki, Smena


def on_duty(moment):
    local = timezone.localtime(moment)
    duty = raspored.now_on_duty(local, Postavki.current().anchor)
    night = duty["phase"] == raspored.NIGHT
    # A night shift belongs to the day it started: 02:00 on the 27th is the night shift of the 26th.
    start = local.date() - timedelta(days=1) if night and local.hour < 7 else local.date()
    shift = Smena.objects.select_related("komandir").get(broj=duty["shift"])
    # Who worked that shift on that date: shift history, day changes and swaps included (as the day view).
    working = days.day_roster(start, [1, 2, 3, 4])["night" if night else "day"]
    away = len(days.day_roster(start, [shift.broj])["away"])
    total = len(working) + away
    return {
        "smena": shift.broj, "naziv": str(shift), "smena_vid": "ноќна" if night else "дневна",
        "rakovodi": shift.komandir.polno_ime if shift.komandir else "",
        "vo_smena": total, "otsutni": away, "prisutni": total - away,
        "text": (f"Во {local:%d.%m. %H:%M} на должност е {shift}, {'ноќна' if night else 'дневна'} смена: "
                 f"{total - away} од {total} пожарникари на работа"
                 + (f", {away} на отсуство" if away else "") + "."
                 + (f" Командир: {shift.komandir.polno_ime}." if shift.komandir else
                    " Командирот на смената не е внесен во Смени.")),
    }
