from datetime import datetime, timedelta
from io import BytesIO
from zoneinfo import ZoneInfo

from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from aktivni.models import AktivenPozar
from audit.models import AuditEntry
from vozila import izvestaj
from vozila.demo import create_demo_vehicles
from vozila.models import Izlez, Vozilo
from vozila.templatetags.vozila_tags import casmin

from .helpers import login_fully
from .test_aktivni import FireBase, fire, post_data

SK = ZoneInfo("Europe/Skopje")


def at(*a):
    return datetime(*a, tzinfo=SK)


def fmt(m):
    return timezone.localtime(m).strftime("%d.%m.%Y %H:%M")


class VehicleBase(FireBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.stara = Vozilo.objects.create(ime="Стара 3та", registracija="SK-100")
        cls.skala = Vozilo.objects.create(ime="Автоскала")

    def trip(self, left, back, vozilo=None, **kw):
        return Izlez.objects.create(vozilo=vozilo or self.stara, trgna=left, vrati=back, **kw)

    def data(self, **kw):
        d = {"vozilo": self.stara.pk, "namena": "pozar", "trgna": "10.03.2026 08:00", "vrati": "10.03.2026 09:30", "pozar": "",
             "smena": "", "vozac": "", "motocasovi": "", "km_pocetok": "", "km_kraj": "", "zabeleska": ""}
        d.update(kw)
        return d


class AccessTests(VehicleBase):
    def test_who_sees_and_who_changes(self):
        t = self.trip(at(2026, 3, 1, 8), at(2026, 3, 1, 9))
        for user, trips, cars in ((self.reader, 403, 403), (self.writer, 403, 403), (self.leader, 200, 403), (self.admin, 200, 200)):
            login_fully(self.client, user)
            for name in ("dnevnik", "casovi", "casovi_excel", "spisok"):
                self.assertEqual(self.client.get(reverse(f"vozila:{name}")).status_code, 200, (user, name))
            self.assertEqual(self.client.get(reverse("vozila:izlez_nov")).status_code, trips)
            self.assertEqual(self.client.get(reverse("vozila:izlez_uredi", args=[t.pk])).status_code, trips)
            self.assertEqual(self.client.get(reverse("vozila:vozilo_novo")).status_code, cars)
            self.assertEqual(self.client.get(reverse("vozila:vozilo_uredi", args=[self.stara.pk])).status_code, cars)
        login_fully(self.client, self.leader)
        self.assertEqual(self.client.post(reverse("vozila:izlez_izbrisi", args=[t.pk])).status_code, 403)
        login_fully(self.client, self.admin)
        self.client.post(reverse("vozila:izlez_izbrisi", args=[t.pk]))
        self.assertFalse(Izlez.objects.exists())

    def test_login_needed(self):
        for name in ("dnevnik", "casovi", "casovi_excel", "spisok"):
            self.assertEqual(self.client.get(reverse(f"vozila:{name}")).status_code, 302)


class TripFormTests(VehicleBase):
    def setUp(self):
        login_fully(self.client, self.leader)

    def post(self, **kw):
        return self.client.post(reverse("vozila:izlez_nov"), self.data(**kw))

    def test_saved_with_the_shift_on_duty_and_logged(self):
        self.assertRedirects(self.post(motocasovi="1,5", km_pocetok="85.000", km_kraj="85.012"), reverse("vozila:dnevnik"))
        t = Izlez.objects.get()
        self.assertEqual((t.traenje, float(t.motocasovi), t.km, t.created_by), (timedelta(minutes=90), 1.5, 12, self.leader))
        from aktivni.duty import on_duty
        self.assertEqual(t.smena_id, on_duty(at(2026, 3, 10, 8))["smena"])
        self.assertTrue(AuditEntry.objects.filter(object_id=str(t.pk), content_type__model="izlez").exists())

    def test_refused(self):
        self.trip(at(2026, 3, 10, 7), at(2026, 3, 10, 8, 30))
        tomorrow = fmt(timezone.now() + timedelta(days=1))
        for kw, text in (({}, "се преклопува"), ({"vrati": ""}, "се преклопува"),
                         ({"vrati": "10.03.2026 07:00"}, "пред да тргне"),
                         ({"trgna": "10.01.2026 08:00"}, "31 ден"),
                         ({"trgna": tomorrow, "vrati": ""}, "иднина"),
                         ({"trgna": "10.03.0026 08:00"}, "годината"),
                         ({"trgna": "11.03.2026 08:00", "vrati": "11.03.2026 09:00", "km_pocetok": "10", "km_kraj": "9"}, "Помалку"),
                         ({"trgna": "11.03.2026 08:00", "vrati": "11.03.2026 09:00", "motocasovi": "-1"}, "негативна"),
                         ({"trgna": "11.03.2026 08:00", "vrati": "11.03.2026 09:00", "namena": "vezba", "pozar": fire().pk}, "намената")):
            r = self.post(**kw)
            self.assertContains(r, text, msg_prefix=str(kw))
        self.assertEqual(Izlez.objects.count(), 1)

    def test_next_trip_may_start_when_the_last_one_ended(self):
        self.trip(at(2026, 3, 10, 7), at(2026, 3, 10, 8))
        self.assertEqual(self.post().status_code, 302)
        self.assertEqual(self.post(vozilo=self.skala.pk).status_code, 302)  # another vehicle at the same time

    def test_database_refuses_overlap_too(self):
        self.trip(at(2026, 3, 10, 7), None)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.trip(at(2026, 3, 12, 7), at(2026, 3, 12, 8))

    def test_back_now_only_once(self):
        t = self.trip(timezone.now() - timedelta(hours=2), None)
        self.client.post(reverse("vozila:izlez_vrati", args=[t.pk]))
        t.refresh_from_db()
        first = t.vrati
        self.assertIsNotNone(first)
        Izlez.objects.filter(pk=t.pk).update(vrati=first - timedelta(minutes=30))
        self.client.post(reverse("vozila:izlez_vrati", args=[t.pk]))
        t.refresh_from_db()
        self.assertEqual(t.vrati, first - timedelta(minutes=30))

    def test_strange_addresses(self):
        for q in ("?pozar=abc&vozilo=x", "?pozar=999999999999999999999&vozilo=99999999999999999999", "?pozar=²&vozilo=²", "?pozar=5"):
            self.assertEqual(self.client.get(reverse("vozila:izlez_nov") + q).status_code, 200, q)
        self.assertContains(self.client.post(reverse("vozila:izlez_nov"), self.data(pozar="9" * 30)), "field-error")
        for q in ("?od=xx", "?od=01.01.0001", "?od=05.03.2026&do=01.03.2026", "?vozilo=999999", "?namena=zz", "?do=31.12.2100", "?od=01.01.1990&do=31.12.2100"):
            for name in ("dnevnik", "casovi", "casovi_excel"):
                self.assertEqual(self.client.get(reverse(f"vozila:{name}") + q).status_code, 200, (name, q))


class VehicleListTests(VehicleBase):
    def setUp(self):
        login_fully(self.client, self.admin)

    def test_names_are_unique_and_without_commas(self):
        url = reverse("vozila:vozilo_novo")
        self.assertContains(self.client.post(url, {"ime": " СТАРА  3та", "aktivno": "on"}), "Веќе постои")
        self.assertContains(self.client.post(url, {"ime": "Нова, стара", "aktivno": "on"}), "запирка")
        self.assertRedirects(self.client.post(url, {"ime": " Нова   цистерна ", "aktivno": "on"}), reverse("vozila:spisok"))
        self.assertTrue(Vozilo.objects.filter(ime="Нова цистерна").exists())

    def test_retired_vehicle_keeps_its_hours(self):
        t = self.trip(at(2026, 3, 1, 8), at(2026, 3, 1, 9))
        Vozilo.objects.filter(pk=self.stara.pk).update(aktivno=False)
        page = self.client.get(reverse("vozila:casovi") + "?od=01.03.2026&do=31.03.2026")
        self.assertContains(page, "Стара 3та")
        self.assertNotContains(self.client.get(reverse("vozila:izlez_nov")), "Стара 3та")
        self.assertContains(self.client.get(reverse("vozila:izlez_uredi", args=[t.pk])), "Стара 3та")


class FireTests(VehicleBase):
    def setUp(self):
        login_fully(self.client, self.leader)

    def new_fire(self, **kw):
        r = self.client.post(reverse("aktivni:nov"), post_data(**kw), follow=True)
        self.assertEqual(r.status_code, 200)
        return AktivenPozar.objects.order_by("-pk").first(), r

    def edit(self, f, **kw):
        f.refresh_from_db()
        data = post_data(prijaven=fmt(f.prijaven), vozila=f.vozila, loaded_version=f.updated_at.isoformat())
        data.update(kw)
        r = self.client.post(reverse("aktivni:uredi", args=[f.pk]), data, follow=True)
        self.assertNotContains(r, "error-box")
        return r

    def test_vehicles_from_the_list_get_a_trip(self):
        f, page = self.new_fire(vozila="стара  3ТА\nПозајмена цистерна, Стара 3та")
        t = Izlez.objects.get()
        self.assertEqual((t.vozilo, t.trgna, t.vrati, t.smena_id, t.namena), (self.stara, f.prijaven, None, f.smena_id, "pozar"))
        self.assertContains(page, "Позајмена цистерна")
        self.assertContains(page, reverse("vozila:izlez_vrati", args=[t.pk]))
        r = self.client.post(reverse("vozila:izlez_vrati", args=[t.pk]), {"nazad": "pozar"})
        self.assertRedirects(r, reverse("aktivni:detali", args=[f.pk]))

    def test_corrections_on_the_fire_follow(self):
        f, _ = self.new_fire(vozila="Стара 3та")
        earlier = f.prijaven - timedelta(minutes=30)
        self.edit(f, prijaven=fmt(earlier), smena="2", vozila="Стара 3та\nАвтоскала")
        self.assertEqual({(t.vozilo_id, t.trgna, t.smena_id) for t in Izlez.objects.all()},
                         {(self.stara.pk, earlier, 2), (self.skala.pk, earlier, 2)})
        self.edit(f, vozila="Автоскала")
        self.assertEqual(Izlez.objects.get().vozilo, self.skala)

    def test_what_a_person_entered_stays(self):
        f, _ = self.new_fire(vozila="Стара 3та")
        Izlez.objects.update(vozac="Тест Возач")
        by_hand = self.trip(f.prijaven, None, self.skala, pozar=f)  # not typed on the fire
        self.edit(f, opis="Друг опис")
        self.edit(f, vozila="")
        self.assertEqual(Izlez.objects.count(), 2)
        by_hand.delete()
        Izlez.objects.all().delete()
        self.edit(f, vozila="Стара 3та")
        Izlez.objects.all().delete()  # deleted by a person: an unrelated change does not bring it back
        self.edit(f, opis="Трет опис")
        self.assertFalse(Izlez.objects.exists())

    def test_still_out_is_said_and_the_fire_is_saved(self):
        self.trip(timezone.now() - timedelta(hours=5), None)
        f, page = self.new_fire(vozila="Стара 3та\nАвтоскала")
        self.assertContains(page, "Стара 3та: излезот не е запишан")
        self.assertEqual(f.izlezi.get().vozilo, self.skala)
        self.assertContains(page, f"{reverse('vozila:izlez_nov')}?pozar={f.pk}&amp;vozilo={self.stara.pk}".replace("&amp;", "&"))

    def test_deleting_a_fire(self):
        f, _ = self.new_fire(vozila="Стара 3та\nАвтоскала")
        Izlez.objects.filter(vozilo=self.skala).update(vrati=timezone.now())
        login_fully(self.client, self.admin)
        self.client.post(reverse("aktivni:izbrisi", args=[f.pk]))
        t = Izlez.objects.get()  # the finished trip stays, the one nobody completed goes with the fire
        self.assertEqual((t.vozilo, t.pozar), (self.skala, None))


class HoursTests(VehicleBase):
    def test_totals_and_excel(self):
        self.trip(at(2026, 3, 31, 23), at(2026, 4, 1, 2, 30), km_pocetok=100, km_kraj=130, motocasovi="1.25")
        self.trip(at(2026, 4, 2, 8), at(2026, 4, 2, 8, 20), namena="vezba")
        self.trip(at(2026, 4, 5, 8), None, self.skala)
        rep = izvestaj.report(at(2026, 3, 1).date(), at(2026, 4, 30).date())
        self.assertEqual([(r.vozilo.ime, r.izlezi, casmin(r.vreme), casmin(r.pozar), casmin(r.drugo), r.km, r.nadvor) for r in rep["rows"]],
                         [("Автоскала", 1, "0:00", "0:00", "0:00", 0, 1), ("Стара 3та", 2, "3:50", "3:30", "0:20", 30, 0)])
        april = izvestaj.report(at(2026, 4, 1).date(), at(2026, 4, 30).date())
        self.assertEqual(casmin(april["total"].vreme), "0:20")  # a trip counts on the day it started

        login_fully(self.client, self.reader)
        r = self.client.get(reverse("vozila:casovi_excel") + "?od=01.03.2026&do=30.04.2026")
        wb = load_workbook(BytesIO(r.content))
        self.assertEqual(wb.sheetnames, ["По возило", "По месец (часови)", "По намена (часови)", "Сите излези"])
        rows = {n: [[c.value for c in row] for row in wb[n].iter_rows(min_row=3)] for n in wb.sheetnames}
        self.assertEqual(rows["По возило"][2][:8], ["Стара 3та", "SK-100", 2, 3.83, 3.5, 0.33, 1.25, 30])
        self.assertEqual(rows["По возило"][-1][:4], ["Вкупно", None, 3, 3.83])
        self.assertEqual(rows["По месец (часови)"][0], ["Возило", "03.2026", "04.2026", "Вкупно"])
        self.assertEqual(rows["По месец (часови)"][2], ["Стара 3та", 3.5, 0.33, 3.83])
        self.assertEqual(rows["Сите излези"][1][2:5], [datetime(2026, 3, 31, 23), datetime(2026, 4, 1, 2, 30), 3.5])
        self.assertEqual(rows["Сите излези"][3][3], "надвор")
        self.assertTrue(wb["По намена (часови)"].cell(row=wb["По намена (часови)"].max_row, column=1).font.bold)
        self.assertFalse(wb["Сите излези"].cell(row=wb["Сите излези"].max_row, column=1).font.bold)
        self.assertTrue(AuditEntry.objects.filter(action=AuditEntry.Action.EXPORT, changes__izvestaj="casovi_vozila").exists())

    def test_clock_change_nights(self):
        spring = self.trip(at(2026, 3, 29, 1), at(2026, 3, 29, 4))
        autumn = self.trip(at(2026, 10, 25, 1), at(2026, 10, 25, 4))
        self.assertEqual((spring.traenje, autumn.traenje), (timedelta(hours=2), timedelta(hours=4)))

    def test_filters(self):
        self.trip(at(2026, 3, 3, 8), at(2026, 3, 3, 9))
        self.trip(at(2026, 3, 4, 8), at(2026, 3, 4, 10), self.skala, namena="vezba")
        rep = izvestaj.report(at(2026, 3, 1).date(), at(2026, 3, 31).date(), vozilo=self.skala)
        self.assertEqual([r.vozilo.ime for r in rep["rows"]], ["Автоскала"])
        rep = izvestaj.report(at(2026, 3, 1).date(), at(2026, 3, 31).date(), namena="vezba")
        self.assertEqual(casmin(rep["total"].vreme), "2:00")

    def test_demo_is_made_once(self):
        Vozilo.objects.all().delete()
        fire(vozila="Стара 3та")
        create_demo_vehicles()
        create_demo_vehicles()
        self.assertEqual((Vozilo.objects.count(), Izlez.objects.count()), (3, 7))
