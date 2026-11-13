# -*- coding: utf-8 -*-
# P-2 (fires in open spaces) - back-end tables. exec()'d from build_p1.py before db.Close(): uses db, prop, set_lookup, rel.

LOOKUPS2 = {
    "lkp_P2_Otkril": ("П-2 3.1 Пожарот го открил", [(1, "Шумочувар"), (2, "Набљудувач"), (3, "Авионабљудувач"), (4, "Други")]),
    "lkp_P2_Blizina": ("П-2 3.2 Настанат во близина на", [
        (1, "Автопат"), (2, "Патека"), (3, "Приватно боравиште"), (4, "Излетнички места"),
        (5, "Други места во шума"), (6, "На или во близина на земјоделски површини"), (7, "Друго")]),
    "lkp_P2_Prirodno": ("П-2 4.1 Природно", [(1, "Гром"), (2, "Самозапалување"), (3, "Друго")]),
    "lkp_P2_Nebreznost": ("П-2 4.2 Небрежност", [
        (1, "Палење на земјоделски земјишта (стрништа)"), (2, "Палење на пасишта"), (3, "Шумски работници"),
        (4, "Логорски оган"), (5, "Отпушок"), (6, "Депонии"), (7, "Други небрежности")]),
    "lkp_P2_DrugiPricini": ("П-2 4.3 Други причини", [(1, "Локомотиви"), (2, "Далноводи"), (3, "Мотори и машини"), (4, "Друго")]),
    "lkp_P2_Povtoruvanje": ("П-2 4.4 Повторување", [(1, "Еднаш"), (2, "Двапати"), (3, "Повеќепати")]),
    "lkp_P2_Pricinitel": ("П-2 4.7 Причинител", [(1, "Познат"), (2, "Непознат")]),
    "lkp_P2_Den": ("П-2 4.8 Денот кога е настанат", [(1, "Празник"), (2, "Викенд"), (3, "Работен ден")]),
    "lkp_P2_Vegetacija": ("П-2 5.3 Класи на вегетациски горлив материјал", [(1, "Треви"), (2, "Грмушки"), (3, "Шуми"), (4, "Сечишта")]),
    "lkp_P2_Opasnost": ("П-2 5.5 Степен на опасност", [(1, "Мала"), (2, "Средна"), (3, "Голема"), (4, "Многу голема"), (5, "Екстремна")]),
    "lkp_P2_TipPozar": ("П-2 6. Тип на пожар", [(1, "Подземен"), (2, "Приземен"), (3, "Висок"), (4, "Комбиниран")]),
    "lkp_P2_Gasnaci": ("П-2 7.1 Гасначи", [
        (1, "Шумарски инженери и техничари"), (2, "Шумски работници (посади и бригади)"), (3, "Професионални пожарникари"),
        (4, "Пожарникари од ДПД"), (5, "Граѓани"), (6, "Припадници на ДСЗ"), (7, "Полициски сили"), (8, "Припадници на АРМ")]),
    "lkp_P2_Vozilo": ("П-2 7.2 Сувоземни возила и воздухоплови", [
        (1, "Специјални"), (2, "Џипови"), (3, "Други"), (4, "Трактори"), (5, "Камиони"), (6, "Авиони"), (7, "Хеликоптери")]),
    "lkp_P2_Direktna": ("П-2 8.1 Директна тактика", [
        (1, "Опколување"), (2, "Фронтална"), (3, "Позадинска"), (4, "Една од претходните со користење на природни препреки")]),
    "lkp_P2_Indirektna": ("П-2 8.2 Индиректна тактика", [(1, "Контрапожар"), (2, "Палење на предпожари"), (3, "Изолација на пожариштето")]),
    "lkp_P2_Retardanti": ("П-2 8.3 Ретарданти", [(1, "Амонични"), (2, "Пенливи"), (3, "Вискозни")]),
    "lkp_P2_KategorijaSteta": ("П-2 9.3 Директна материјална штета", [(1, "Шуми"), (2, "Земјоделски површини"), (3, "Депонии"), (4, "Други")]),
    "lkp_P2_Kultura": ("П-2 10.1 Структура на опожарената површина", [
        (1, "Житарици (1-11)"), (2, "Индустриски култури (13-28)"), (3, "Градинарски култури (30-44)"),
        (4, "Фуражни култури (46-55)"), (5, "Лозја"), (6, "Овоштарници"), (7, "Пасишта"), (8, "Стрништа")]),
    "lkp_P2_OddelKolona": ("П-2 10.2.3 Колона (оддел)", [(1, "Колона 1"), (2, "Колона 2"), (3, "Колона 3"), (4, "Колона 4")]),
    "lkp_P2_Merka": ("П-2 10.2.4 Мерка", [(1, "Површина (ha)"), (2, "Дрвна маса (m³)")]),
    "lkp_P2_Starost": ("П-2 10.2.4 Старост", [(1, "до 30 г."), (2, "31 - 60 г."), (3, "над 60 г."), (4, "Деградирани")]),
}

for tname, (desc, rows) in LOOKUPS2.items():
    td = db.CreateTableDef(tname)
    td.Fields.Append(td.CreateField("Sifra", dbInteger))
    f = td.CreateField("Naziv", dbText, 120); f.Required = True; td.Fields.Append(f)
    ix = td.CreateIndex("PrimaryKey"); ix.Primary = True; ix.Unique = True
    ix.Fields.Append(ix.CreateField("Sifra")); td.Indexes.Append(ix)
    db.TableDefs.Append(td)
    td = db.TableDefs(tname)
    prop(td, "Description", dbText, "Шифрарник: " + desc)
    prop(td.Fields("Sifra"), "Caption", dbText, "Шифра")
    prop(td.Fields("Naziv"), "Caption", dbText, "Назив")
    rs = db.OpenRecordset(tname)
    for code, name in rows:
        rs.AddNew(); rs.Fields("Sifra").Value = code; rs.Fields("Naziv").Value = name; rs.Update()
    rs.Close()

NN = {"vr": ">=0 Or Is Null"}
MAIN2 = [
    ("P2ID", dbLong, 0, "ИД", None, {"auto": True}),
    ("RedenBroj", dbText, 20, "Реден број на листот", None, {"required": True}),
    ("Godina", dbInteger, 0, "Година (на листот)", None, {"required": True,
        "vr": ">=1990 And <=2100", "vt": "Годината мора да е помеѓу 1990 и 2100."}),
    # 1
    ("OpstinaSifra", dbInteger, 0, "1.1 Општина", "lkp_Opstina", {}),
    ("NaselenoMestoSifra", dbLong, 0, "1.2 Најблиско населено место (шифра)", None, NN),
    ("NaselenoMestoIme", dbText, 120, "1.2 Најблиско населено место (име)", None, {}),
    ("PobliskaLokacija", dbText, 255, "1.3 Поблиска локација", None, {}),
    ("GrankaDejnostSifra", dbText, 10, "1.4 Гранка на дејност (шифра)", None, {}),
    ("TopoSekcija", dbText, 10, "1.5 Топографска карта 1:25000 - секција", None, {}),
    ("TopoKvadrant", dbText, 10, "1.5 Топографска карта - квадрант", None, {}),
    ("Korisnik", dbText, 255, "1.6 Корисник", None, {}),
    ("Sopstvenik", dbText, 255, "1.7 Сопственик", None, {}),
    # 2
    ("VremeNastanuvanje", dbDate, 0, "2.1 Време на настанување", None, {"fmt": DT_FMT}),
    ("VremeOtkrivanje", dbDate, 0, "2.2 Откривање", None, {"fmt": DT_FMT}),
    ("VremePrijavuvanje", dbDate, 0, "2.3 Време на пријавување", None, {"fmt": DT_FMT}),
    ("VremePristignuvanje", dbDate, 0, "2.4 Време на пристигнување", None, {"fmt": DT_FMT}),
    ("VremeLokaliziranje", dbDate, 0, "2.5 Време на локализирање", None, {"fmt": DT_FMT}),
    ("VremeLikvidiranje", dbDate, 0, "2.6 Време на ликвидирање", None, {"fmt": DT_FMT}),
    # 3
    ("OtkrilSifra", dbInteger, 0, "3.1 Пожарот го открил", "lkp_P2_Otkril", {}),
    ("BlizinaSifra", dbInteger, 0, "3.2 Настанат во близина на", "lkp_P2_Blizina", {}),
    # 4
    ("PrirodnoSifra", dbInteger, 0, "4.1 Природно", "lkp_P2_Prirodno", {}),
    ("NebreznostSifra", dbInteger, 0, "4.2 Небрежност", "lkp_P2_Nebreznost", {}),
    ("DrugiPriciniSifra", dbInteger, 0, "4.3 Други причини", "lkp_P2_DrugiPricini", {}),
    ("PovtoruvanjeSifra", dbInteger, 0, "4.4 Се повторувал (колку пати)", "lkp_P2_Povtoruvanje", {}),
    ("NameraSifra", dbInteger, 0, "4.5 Намера", "lkp_DaNe", {}),
    ("NeutvrdenoSifra", dbInteger, 0, "4.6 Неутврдено", "lkp_DaNe", {}),
    ("PricinitelSifra", dbInteger, 0, "4.7 Причинител", "lkp_P2_Pricinitel", {}),
    ("PricinitelIme", dbText, 255, "4.7 Причинител - име", None, {}),
    ("DenSifra", dbInteger, 0, "4.8 Денот кога е настанат", "lkp_P2_Den", {}),
    # 5
    ("MeteoStanica", dbText, 120, "5.1 Метеоролошка станица", None, {}),
    ("MeteoStanicaSifra", dbLong, 0, "5.1 Метеоролошка станица (шифра)", None, NN),
    ("MeteoCas", dbInteger, 0, "5.1 Час на мерење", None, {"vr": "Between 0 And 24 Or Is Null", "vt": "Часот мора да е 0 - 24."}),
    ("DenoviOdVrnezi", dbInteger, 0, "5.1 Бр. на денови од последните врнежи", None, NN),
    ("MaxTemperatura", dbDouble, 0, "5.1 Максимална температура (°C)", None, {}),
    ("RelativnaVlaznost", dbDouble, 0, "5.1 Релативна влажност (%)", None, {"vr": "Between 0 And 100 Or Is Null", "vt": "Процентот мора да е 0 - 100."}),
    ("VeterBrzina", dbDouble, 0, "5.1 Ветер - брзина (km/h)", None, NN),
    ("VeterPravec", dbInteger, 0, "5.1 Ветер - правец", None, NN),
    ("Ekspozicija", dbInteger, 0, "5.2 Експозиција (шифра)", None, NN),
    ("Naklon", dbInteger, 0, "5.2 Наклон на теренот (шифра)", None, NN),
    ("NadmorskaOd", dbInteger, 0, "5.2 Надморска височина од (m)", None, NN),
    ("NadmorskaDo", dbInteger, 0, "5.2 Надморска височина до (m)", None, NN),
    ("VegetacijaSifra", dbInteger, 0, "5.3 Вегетациски горлив материјал", "lkp_P2_Vegetacija", {}),
    ("VerojatnostZapaluvanje", dbDouble, 0, "5.4 Веројатност на запалување (%)", None, {"vr": "Between 0 And 100 Or Is Null", "vt": "Процентот мора да е 0 - 100."}),
    ("OpasnostSifra", dbInteger, 0, "5.5 Степен на опасност", "lkp_P2_Opasnost", {}),
    # 6
    ("TipPozarSifra", dbInteger, 0, "6. Тип на пожар", "lkp_P2_TipPozar", {}),
    # 8
    ("DirektnaSifra", dbInteger, 0, "8.1 Директна тактика", "lkp_P2_Direktna", {}),
    ("IndirektnaSifra", dbInteger, 0, "8.2 Индиректна тактика", "lkp_P2_Indirektna", {}),
    ("RetardantiSifra", dbInteger, 0, "8.3 Ретарданти", "lkp_P2_Retardanti", {}),
    # 9
    ("Poginati", dbInteger, 0, "9.1 Жртви - погинати", None, {**NN, "def": "0"}),
    ("Povredeni", dbInteger, 0, "9.1 Жртви - повредени", None, {**NN, "def": "0"}),
    ("VozilaUnisteni", dbInteger, 0, "9.2 Возила - уништени", None, {**NN, "def": "0"}),
    ("VozilaOsteteni", dbInteger, 0, "9.2 Возила - оштетени", None, {**NN, "def": "0"}),
    # 10
    ("PasistaSifra", dbInteger, 0, "10.1 Пасишта - шифра", None, NN),
    ("NamenaSumaSifra", dbInteger, 0, "10.2.1 Намена на шумата (1-10)", None, {"vr": "Between 1 And 10 Or Is Null", "vt": "Намената мора да е 1 - 10."}),
    ("Fitocenoza", dbText, 20, "10.2.2 Шумсковегетациски тип (фитоценоза)", None, {}),
    ("SumskostopanskaEdinica", dbText, 60, "10.2.3 Шумскостопанска единица", None, {}),
    ("VidSumaSifra", dbInteger, 0, "10.2.4 Вид на шумата (1-5)", None, {"vr": "Between 1 And 5 Or Is Null", "vt": "Видот мора да е 1 - 5."}),
    # footer
    ("DatumNaListot", dbDate, 0, "Дата (на листот)", None, {"fmt": "dd.mm.yyyy"}),
    ("KomandirNaCeta", dbText, 120, "Командир на чета", None, {}),
    ("Komandant", dbText, 120, "Командант", None, {}),
    ("Napomena", dbMemo, 0, "Забелешка", None, {}),
    ("VnesenOd", dbText, 80, "Внесено од", None, {}),
    ("VnesenoNa", dbDate, 0, "Внесено на", None, {"fmt": DT_FMT, "def": "Now()"}),
]

td = db.CreateTableDef("tbl_Pozar2")
for name, typ, size, cap, lkp, ex in MAIN2:
    f = td.CreateField(name, typ, size) if size else td.CreateField(name, typ)
    if ex.get("auto"):
        f.Attributes = f.Attributes | dbAutoIncrField
    if ex.get("required"):
        f.Required = True
    if typ == dbText:
        f.AllowZeroLength = False
    if "vr" in ex:
        f.ValidationRule = ex["vr"]
        f.ValidationText = ex.get("vt", "Вредноста не може да биде негативна.")
    if "def" in ex:
        f.DefaultValue = ex["def"]
    td.Fields.Append(f)
ix = td.CreateIndex("PrimaryKey"); ix.Primary = True; ix.Unique = True
ix.Fields.Append(ix.CreateField("P2ID")); td.Indexes.Append(ix)
ix = td.CreateIndex("ux_GodinaRedenBroj"); ix.Unique = True
ix.Fields.Append(ix.CreateField("Godina")); ix.Fields.Append(ix.CreateField("RedenBroj")); td.Indexes.Append(ix)
for nm in ("VremeNastanuvanje", "OpstinaSifra"):
    ix = td.CreateIndex("ix_" + nm); ix.Fields.Append(ix.CreateField(nm)); td.Indexes.Append(ix)
td.ValidationRule = (
    "([VremePristignuvanje] Is Null Or [VremePrijavuvanje] Is Null Or [VremePristignuvanje]>=[VremePrijavuvanje]) And "
    "([VremeLokaliziranje] Is Null Or [VremePristignuvanje] Is Null Or [VremeLokaliziranje]>=[VremePristignuvanje]) And "
    "([VremeLikvidiranje] Is Null Or [VremeLokaliziranje] Is Null Or [VremeLikvidiranje]>=[VremeLokaliziranje]) And "
    "([NadmorskaDo] Is Null Or [NadmorskaOd] Is Null Or [NadmorskaDo]>=[NadmorskaOd])")
td.ValidationText = ("Дел 2: времињата мора да одат по ред (пријавување <= пристигнување <= локализирање <= ликвидирање); "
                     "дел 5.2: надморска височина 'до' не може да е помала од 'од'.")
db.TableDefs.Append(td)
td = db.TableDefs("tbl_Pozar2")
prop(td, "Description", dbText, "Статистички лист за пожар П-2 (за отворени простори) - еден запис = еден лист")
for name, typ, size, cap, lkp, ex in MAIN2:
    fld = td.Fields(name)
    prop(fld, "Caption", dbText, cap)
    if "fmt" in ex:
        prop(fld, "Format", dbText, ex["fmt"])
    if lkp:
        set_lookup(fld, lkp)


def grid_table(name, desc, rowkeys, vals, rule=None, rule_text=None):
    """rowkeys: [(field, lookup, caption)], vals: [(field, type, size, caption)]; PK = P2ID + rowkeys."""
    t = db.CreateTableDef(name)
    t.Fields.Append(t.CreateField("P2ID", dbLong))
    for fn_, lkp_, cap_ in rowkeys:
        t.Fields.Append(t.CreateField(fn_, dbInteger))
    for fn_, ft_, fs_, cap_ in vals:
        f = t.CreateField(fn_, ft_, fs_) if fs_ else t.CreateField(fn_, ft_)
        if ft_ == dbText:
            f.AllowZeroLength = True
        elif ft_ in (dbInteger, dbLong, dbDouble, dbCurrency):
            f.ValidationRule = ">=0 Or Is Null"
            f.ValidationText = "Вредноста не може да биде негативна."
        t.Fields.Append(f)
    ix = t.CreateIndex("PrimaryKey"); ix.Primary = True; ix.Unique = True
    ix.Fields.Append(ix.CreateField("P2ID"))
    for fn_, lkp_, cap_ in rowkeys:
        ix.Fields.Append(ix.CreateField(fn_))
    t.Indexes.Append(ix)
    if rule:
        t.ValidationRule = rule; t.ValidationText = rule_text
    db.TableDefs.Append(t)
    t = db.TableDefs(name)
    prop(t, "Description", dbText, desc)
    prop(t.Fields("P2ID"), "Caption", dbText, "Лист П-2 (ИД)")
    for fn_, lkp_, cap_ in rowkeys:
        prop(t.Fields(fn_), "Caption", dbText, cap_)
        if lkp_:
            set_lookup(t.Fields(fn_), lkp_)
    for fn_, ft_, fs_, cap_ in vals:
        prop(t.Fields(fn_), "Caption", dbText, cap_)
    rel("tbl_Pozar2", "P2ID", name, "P2ID", True)
    for fn_, lkp_, cap_ in rowkeys:
        if lkp_:
            rel(lkp_, "Sifra", name, fn_)


GRIDS = [
    ("tbl_Pozar2Gasnaci", "П-2 7.1 Гасначи (број на луѓе)", [("GrupaSifra", "lkp_P2_Gasnaci", "Гасначи")],
     [("BrojLugje", dbInteger, 0, "Број на луѓе")], None, None),
    ("tbl_Pozar2Vozila", "П-2 7.2 Сувоземни возила и воздухоплови", [("VoziloSifra", "lkp_P2_Vozilo", "Возило")],
     [("Broj", dbInteger, 0, "Број"), ("BrojIsfrluvanja", dbInteger, 0, "Бр. на исфрлувања")],
     "[BrojIsfrluvanja] Is Null Or [VoziloSifra] In (6,7)", "Бројот на исфрлувања се внесува само за авиони и хеликоптери."),
    ("tbl_Pozar2Steta", "П-2 9.3 Директна материјална штета", [("KategorijaSifra", "lkp_P2_KategorijaSteta", "Категорија")],
     [("Drzavni_ha", dbDouble, 0, "Државни (ha)"), ("Privatni_ha", dbDouble, 0, "Приватни (ha)"),
      ("Drugi_ha", dbDouble, 0, "Други (ha)"), ("Zaguba_000den", dbDouble, 0, "Загуби (x 1.000 ден)")], None, None),
    ("tbl_Pozar2Zemjodelski", "П-2 10.1 Земјоделски земјишта - структура на опожарената површина",
     [("KulturaSifra", "lkp_P2_Kultura", "Култура")],
     [("Drz_Pov", dbDouble, 0, "Државни - пов."), ("Drz_Kol", dbDouble, 0, "Државни - кол."),
      ("Priv_Pov", dbDouble, 0, "Приватни - пов."), ("Priv_Kol", dbDouble, 0, "Приватни - кол."),
      ("Drug_Pov", dbDouble, 0, "Други - пов."), ("Drug_Kol", dbDouble, 0, "Други - кол.")], None, None),
    ("tbl_Pozar2Oddel", "П-2 10.2.3 Оддел / пододдел / загрозеност (до 4)", [("KolonaSifra", "lkp_P2_OddelKolona", "Колона")],
     [("Oddel", dbText, 10, "Оддел"), ("Pododdel", dbText, 5, "Пододдел"), ("Zagrozenost", dbInteger, 0, "Загрозеност")], None, None),
    ("tbl_Pozar2Suma", "П-2 10.2.4 Структура на опожарената шумска површина (ha) и дрвна маса (m³)",
     [("MerkaSifra", "lkp_P2_Merka", "Мерка"), ("StarostSifra", "lkp_P2_Starost", "Старост")],
     [("RedSifra", dbInteger, 0, "Шифра (кутија)"),
      ("G1_Drz", dbDouble, 0, "1 - држ."), ("G1_Priv", dbDouble, 0, "1 - прив."),
      ("G2_Drz", dbDouble, 0, "2 - држ."), ("G2_Priv", dbDouble, 0, "2 - прив."),
      ("G3_Drz", dbDouble, 0, "3 - држ."), ("G3_Priv", dbDouble, 0, "3 - прив.")], None, None),
]
for g in GRIDS:
    grid_table(*g)

for name, typ, size, cap, lkp, ex in MAIN2:
    if lkp:
        rel(lkp, "Sifra", "tbl_Pozar2", name)
rel("tbl_Pozar2", "P2ID", "tbl_Dokument", "P2ID", True)
