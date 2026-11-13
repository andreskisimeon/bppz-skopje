# -*- coding: utf-8 -*-
"""Build TPPE Skopje - Statisticki list za pozar P-1 as an Access (.accdb) database via DAO 16."""
import os, sys
import win32com.client as w

OUT = sys.argv[1]          # data file (back end)
FE = sys.argv[2]           # front end
for _p in (OUT, FE):
    if os.path.exists(_p):
        os.remove(_p)

# DAO constants
dbBoolean, dbByte, dbInteger, dbLong, dbCurrency, dbSingle, dbDouble, dbDate = 1, 2, 3, 4, 5, 6, 7, 8
dbText, dbMemo, dbAttachment = 10, 12, 101
dbAutoIncrField = 16
dbRelationDeleteCascade = 4096
dbLangGeneral = ";LANGID=0x0409;CP=1252;COUNTRY=0"

eng = w.Dispatch("DAO.DBEngine.120")
db = eng.CreateDatabase(OUT, dbLangGeneral, 128)  # 128 = dbVersion120 (accdb)


def prop(obj, name, typ, val):
    try:
        obj.Properties(name).Value = val
    except Exception:
        obj.Properties.Append(obj.CreateProperty(name, typ, val))


# ---------------------------------------------------------------- lookups
LOOKUPS = {
    "lkp_Opstina": ("Општина", [
        (1, "Аеродром"), (2, "Бутел"), (3, "Гази Баба"), (4, "Ѓорче Петров"), (5, "Карпош"),
        (6, "Кисела Вода"), (7, "Сарај"), (8, "Центар"), (9, "Чаир"), (10, "Шуто Оризари"),
        (11, "Арачиново"), (12, "Зелениково"), (13, "Илинден"), (14, "Петровец"),
        (15, "Сопиште"), (16, "Студеничани"), (17, "Чучер-Сандево"), (99, "Друга општина")]),
    "lkp_Sopstvenost": ("3. Сопственост", [
        (1, "Приватна"), (2, "Државна"), (3, "Странска"), (4, "Мешовита"), (5, "Останато")]),
    "lkp_Osiguranost": ("3. Осигуреност", [(1, "Осигуран"), (2, "Неосигуран")]),
    "lkp_GradezenObjekt": ("4.Iа Градежни објекти", [
        (1, "Станбена зграда"), (2, "Работна зграда"), (3, "Станбено-работна зграда"),
        (4, "Станбено-земјоделска зграда"), (5, "Управна зграда"), (6, "Земјоделска зграда"),
        (7, "Барака"), (8, "Шупа"), (9, "Термоелектрана"), (10, "Хидроелектрана"),
        (11, "Паркиралиште - гаража"), (12, "Детски дом"), (13, "Старечки дом"), (14, "Училиште"),
        (15, "Хотел - мотел - камп"), (16, "Силос"), (17, "Кино - театар"), (18, "Музеј"),
        (19, "Магацин за готова стока"), (20, "Магацин за запаливи течности"),
        (21, "Магацин за експлозивен материјал"), (22, "Останати магацини"),
        (23, "Стовариште затворено"), (24, "Стовариште отворено"), (25, "Трговски дуќан"),
        (26, "Занаетчиски дуќан"), (27, "Верски објект"), (28, "Угостителски објект"),
        (29, "Стоковна куќа"), (30, "Аеродромски објект"), (31, "Градилиште"),
        (32, "Електрична централа"), (33, "Трансформаторска станица"), (34, "Разводни постројки"),
        (35, "Плинара"), (36, "Рафинерија"), (37, "Производен погон"), (38, "Помошен погон"),
        (39, "Останати градежни објекти")]),
    "lkp_PolozbaProstorii": ("4.Iб Положба на просториите", [
        (1, "Подрум"), (2, "Приземје"), (3, "Меѓукат"), (4, "Кат"), (5, "Кров")]),
    "lkp_StepenOstetuvanje": ("4.Iв Степен на оштетување", [(1, "Потполно"), (2, "Делумно")]),
    "lkp_SoobrakjajnoSredstvo": ("4.II Сообраќајно средство", [
        (1, "Електрична локомотива"), (2, "Дизел локомотива"), (3, "Теретен вагон"),
        (4, "Патнички вагон"), (5, "Трамвај"), (6, "Патничко друмско возило"), (7, "Автобус"),
        (8, "Камион"), (9, "Комби"), (10, "Останати друмски возила"),
        (11, "Возило за воздушен сообраќај"), (12, "Возило за воден сообраќај")]),
    "lkp_Ostanato": ("4.III Останато", [
        (1, "Сено (тони)"), (2, "Слама (тони)"), (3, "Жито (тони)"), (4, "Дрва (m³)"),
        (5, "Сточна храна (тони)"), (6, "Друго")]),
    "lkp_Predizvikan": ("5. Пожарот е предизвикан", [
        (1, "Намерно"), (2, "Невнимание"), (3, "Детска игра"), (4, "Природни појави"),
        (5, "Од животни"), (6, "Неутврдено")]),
    "lkp_Pricina": ("6. Причина за пожарот", [
        (1, "Конструктивни недостатоци"), (2, "Градежен недостаток"), (3, "Оштетувања - кварови"),
        (4, "Ложишта - огништа"), (5, "Искри од локомотиви"), (6, "Отворен пламен"),
        (7, "Догорче од цигара"), (8, "Заварување"), (9, "Електр. апарати и уреди"),
        (10, "Електрични проводници"), (11, "Статички електрицитет"),
        (12, "Проводници загреани со оптоварување"), (13, "Триење"), (14, "Брусење"),
        (15, "Судар"), (16, "Самозапалување"), (17, "Егзотермна реакција"),
        (18, "Останати причини"), (19, "Неутврдено")]),
    "lkp_DaNe": ("Да / Не", [(1, "Да"), (2, "Не")]),
    "lkp_Otkrien": ("8. Пожарот е откриен", [
        (1, "Автоматски"), (2, "Од сопственик"), (3, "Од вработен"), (4, "Од граѓани")]),
    "lkp_Izvestena": ("9. ТПП е известена", [
        (1, "Автоматски"), (2, "Телефонски"), (3, "Радио врска"), (4, "Преку курир"),
        (5, "На друг начин"), (6, "Не е известена")]),
    "lkp_KlasaPozar": ("10. Класа на пожар", [(1, "A"), (2, "Б"), (3, "Ц"), (4, "Д"), (5, "Е")]),
    "lkp_TaktickiZafat": ("10.I Тактички зафати", [
        (1, "Внатрешен напад"), (2, "Надворешен напад"), (3, "Комбиниран напад")]),
    "lkp_NivoGasnenje": ("10.II Ниво на гаснење", [
        (1, "Подрум"), (2, "Подрум и приземје"), (3, "Приземје"), (4, "Приземје и кат"),
        (5, "Кат"), (6, "Меѓукат"), (7, "Катови"), (8, "Кров"), (9, "Кров и кат")]),
    "lkp_BrojStrani": ("10.IV Од колку страни е гаснет", [
        (1, "Една"), (2, "Две"), (3, "Три"), (4, "Четири")]),
    "lkp_Teskotija": ("10.VII Тешкотии при интервенцијата", [
        (1, "Непристапност до објектот"), (2, "Тешко прооден пат"), (3, "Застој во сообраќајот"),
        (4, "Дефект на ПП возило"), (5, "Недоволно вода"), (6, "Недоволно пена"),
        (7, "Несоодветна опрема"), (8, "Недоволно опрема"), (9, "Средства за врски"),
        (10, "Оштетување на опрема"), (11, "Лоши временски услови"),
        (12, "Недоволен број пожарникари")]),
    "lkp_TipUcesnik": ("11. Учесници", [
        (1, "Професионална ТППЕ"), (2, "Професионална ППЕ"), (3, "Доброволна ППЕ"),
        (4, "Работници од претпријатија"), (5, "Граѓани"), (6, "Припадници на ДСЗ"),
        (7, "Припадници на АРМ")]),
    "lkp_NeUcestvuvala": ("14. ТППЕ не учествувала", [
        (1, "Пожарот не е пријавен"), (2, "Пожарот е изгаснат од други"),
        (3, "Непроодни патишта"), (4, "Останати причини")]),
    "lkp_PodneseniPrijavi": ("15. Поднесени пријави", [
        (1, "Кривични"), (2, "Прекршочни"), (3, "Не")]),
    "lkp_TipDokument": ("Тип на документ", [
        (1, "Скениран лист П-1"), (2, "Фотографија од местото"), (3, "Записник"),
        (4, "Извештај / вештачење"), (5, "Друго"), (6, "Скениран лист П-2")]),
}

for tname, (desc, rows) in LOOKUPS.items():
    td = db.CreateTableDef(tname)
    f = td.CreateField("Sifra", dbInteger); td.Fields.Append(f)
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

# ---------------------------------------------------------------- main table
DT_FMT = "dd.mm.yyyy hh:nn"
# (name, type, size, caption, lookup_table or None, extra dict)
MAIN = [
    ("PozarID", dbLong, 0, "ИД", None, {"auto": True}),
    ("RedenBroj", dbText, 20, "Реден број на листот", None, {"required": True}),
    ("Godina", dbInteger, 0, "Година (на листот)", None, {"required": True,
        "vr": ">=1990 And <=2100", "vt": "Годината мора да е помеѓу 1990 и 2100."}),
    # 1
    ("UlicaBroj", dbText, 255, "1. Место на пожарот - улица и број", None, {}),
    ("OpstinaSifra", dbInteger, 0, "1. Општина", "lkp_Opstina", {}),
    ("OddalecenostKm", dbDouble, 0, "1. Оддалеченост од ТППЕ (км)", None, {"vr": ">=0 Or Is Null"}),
    # 2
    ("OstetenIme", dbText, 255, "2. Оштетен - име", None, {}),
    ("GrankaDejnostSifra", dbText, 10, "2. Гранка на дејност - шифра", None, {}),
    ("GrankaDejnostOpis", dbText, 255, "2. Гранка на дејност - опис", None, {}),
    # 3
    ("SopstvenostSifra", dbInteger, 0, "3. Сопственост", "lkp_Sopstvenost", {}),
    ("OsiguranostSifra", dbInteger, 0, "3. Осигуреност", "lkp_Osiguranost", {}),
    # 4
    ("GradezenObjektSifra", dbInteger, 0, "4.Iа Градежен објект", "lkp_GradezenObjekt", {}),
    ("PolozbaSifra", dbInteger, 0, "4.Iб Положба на просториите", "lkp_PolozbaProstorii", {}),
    ("StepenOstetuvanjeSifra", dbInteger, 0, "4.Iв Степен на оштетување", "lkp_StepenOstetuvanje", {}),
    ("SoobrakjajnoSredstvoSifra", dbInteger, 0, "4.II Сообраќајно средство", "lkp_SoobrakjajnoSredstvo", {}),
    ("OstanatoSifra", dbInteger, 0, "4.III Останато", "lkp_Ostanato", {}),
    ("OstanatoKolicina", dbDouble, 0, "4.III Количина (тони / m³)", None, {"vr": ">=0 Or Is Null"}),
    ("OstanatoOpis", dbText, 255, "4.III Друго - опис", None, {}),
    # 5, 6
    ("PredizvikanSifra", dbInteger, 0, "5. Пожарот е предизвикан", "lkp_Predizvikan", {}),
    ("PricinaSifra", dbInteger, 0, "6. Причина за пожарот", "lkp_Pricina", {}),
    # 7
    ("PozarNastanal", dbDate, 0, "7. Пожарот настанал (датум и час)", None, {"fmt": DT_FMT}),
    ("VoRabotnoVremeSifra", dbInteger, 0, "7. Во работно време", "lkp_DaNe", {}),
    ("PrijavaPrimena", dbDate, 0, "7. Пријавата е примена", None, {"fmt": DT_FMT}),
    ("DojdenoNaMesto", dbDate, 0, "7. Дојдено на местото", None, {"fmt": DT_FMT}),
    ("PozarLokaliziran", dbDate, 0, "7. Пожарот е локализиран", None, {"fmt": DT_FMT}),
    ("PozarLikvidiran", dbDate, 0, "7. Пожарот е ликвидиран", None, {"fmt": DT_FMT}),
    ("IntervencijaZavrsena", dbDate, 0, "7. Интервенцијата е завршена", None, {"fmt": DT_FMT}),
    # 8, 9
    ("OtkrienSifra", dbInteger, 0, "8. Пожарот е откриен", "lkp_Otkrien", {}),
    ("IzvestenaSifra", dbInteger, 0, "9. ТПП е известена", "lkp_Izvestena", {}),
    # 10
    ("PovrsinaPredDoagjanje_m2", dbDouble, 0, "10. Опожарена површина до доаѓањето (m²)", None, {"vr": ">=0 Or Is Null"}),
    ("KlasaSifra", dbInteger, 0, "10. Класа на пожарот", "lkp_KlasaPozar", {}),
    ("TaktickiZafatSifra", dbInteger, 0, "10.I Тактички зафати", "lkp_TaktickiZafat", {}),
    ("NivoGasnenjeSifra", dbInteger, 0, "10.II Ниво на гаснење", "lkp_NivoGasnenje", {}),
    ("MlazoviVoda", dbInteger, 0, "10.III Млазови вода (број)", None, {"vr": ">=0 Or Is Null"}),
    ("MlazoviPena", dbInteger, 0, "10.III Млазови пена (број)", None, {"vr": ">=0 Or Is Null"}),
    ("BrojStraniSifra", dbInteger, 0, "10.IV Од колку страни е гаснет", "lkp_BrojStrani", {}),
    ("SirenjeVoSektorSifra", dbInteger, 0, "10.V Се ширел во затекнатиот сектор", "lkp_DaNe", {}),
    ("SirenjeVoSektor_m2", dbDouble, 0, "10.V Зафатил (m²)", None, {"vr": ">=0 Or Is Null"}),
    ("ProsirenNovSektorSifra", dbInteger, 0, "10.VI Се проширил на неопожарен сектор", "lkp_DaNe", {}),
    ("ProsirenNovSektor_m2", dbDouble, 0, "10.VI Зафатил (m²)", None, {"vr": ">=0 Or Is Null"}),
    # 12
    ("MaterijalnaSteta_den", dbCurrency, 0, "12. Проценета материјална штета (денари)", None, {"vr": ">=0 Or Is Null", "fmt": "#,##0.00 \"ден\""}),
    ("PoginatiPozarnikari", dbInteger, 0, "12. Погинати - пожарникари", None, {"vr": ">=0 Or Is Null", "def": "0"}),
    ("PoginatiOstanati", dbInteger, 0, "12. Погинати - останати", None, {"vr": ">=0 Or Is Null", "def": "0"}),
    ("PovredeniPozarnikari", dbInteger, 0, "12. Повредени - пожарникари", None, {"vr": ">=0 Or Is Null", "def": "0"}),
    ("PovredeniOstanati", dbInteger, 0, "12. Повредени - останати", None, {"vr": ">=0 Or Is Null", "def": "0"}),
    ("OpozarenaPovrsina_m2", dbDouble, 0, "12. Опожарена површина (m²)", None, {"vr": ">=0 Or Is Null"}),
    # 13
    ("Voda_l", dbDouble, 0, "13. Вода (литри)", None, {"vr": ">=0 Or Is Null"}),
    ("Penilo_l", dbDouble, 0, "13. Пенило (литри)", None, {"vr": ">=0 Or Is Null"}),
    ("Prasok_kg", dbDouble, 0, "13. Прашак (кгр)", None, {"vr": ">=0 Or Is Null"}),
    ("CO2_kg", dbDouble, 0, "13. CO₂ (кгр)", None, {"vr": ">=0 Or Is Null"}),
    ("OstetenaOprema", dbMemo, 0, "13. Оштетена опрема", None, {}),
    # 14, 15
    ("TPPENeUcestvuvalaSifra", dbInteger, 0, "14. ТППЕ не учествувала", "lkp_NeUcestvuvala", {}),
    ("PodneseniPrijaviSifra", dbInteger, 0, "15. Поднесени пријави", "lkp_PodneseniPrijavi", {}),
    # footer
    ("DatumNaListot", dbDate, 0, "Дата (на листот)", None, {"fmt": "dd.mm.yyyy"}),
    ("KomandirNaCeta", dbText, 120, "Командир на чета", None, {}),
    ("Komandant", dbText, 120, "Командант", None, {}),
    # admin
    ("Napomena", dbMemo, 0, "Забелешка", None, {}),
    ("VnesenOd", dbText, 80, "Внесено од", None, {}),
    ("VnesenoNa", dbDate, 0, "Внесено на", None, {"fmt": DT_FMT, "def": "Now()"}),
]

td = db.CreateTableDef("tbl_Pozar")
for name, typ, size, cap, lkp, ex in MAIN:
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
ix.Fields.Append(ix.CreateField("PozarID")); td.Indexes.Append(ix)
ix = td.CreateIndex("ux_GodinaRedenBroj"); ix.Unique = True
ix.Fields.Append(ix.CreateField("Godina")); ix.Fields.Append(ix.CreateField("RedenBroj")); td.Indexes.Append(ix)
for nm in ("PozarNastanal", "OpstinaSifra", "PricinaSifra"):
    ix = td.CreateIndex("ix_" + nm); ix.Fields.Append(ix.CreateField(nm)); td.Indexes.Append(ix)
# record-level time-order rule
td.ValidationRule = ("([DojdenoNaMesto] Is Null Or [PrijavaPrimena] Is Null Or [DojdenoNaMesto]>=[PrijavaPrimena]) And "
                     "([PozarLokaliziran] Is Null Or [DojdenoNaMesto] Is Null Or [PozarLokaliziran]>=[DojdenoNaMesto]) And "
                     "([PozarLikvidiran] Is Null Or [PozarLokaliziran] Is Null Or [PozarLikvidiran]>=[PozarLokaliziran]) And "
                     "([IntervencijaZavrsena] Is Null Or [PozarLikvidiran] Is Null Or [IntervencijaZavrsena]>=[PozarLikvidiran])")
td.ValidationText = ("Времињата во дел 7 мора да одат по ред: пријава <= доаѓање <= локализиран <= ликвидиран <= завршена интервенција.")
db.TableDefs.Append(td)
td = db.TableDefs("tbl_Pozar")
prop(td, "Description", dbText, "Статистички лист за пожар П-1 (за објекти) - еден запис = еден лист")


def set_lookup(fld, lkp):
    prop(fld, "DisplayControl", dbInteger, 111)  # combo box
    prop(fld, "RowSourceType", dbText, "Table/Query")
    prop(fld, "RowSource", dbText, f"SELECT Sifra, Naziv FROM {lkp} ORDER BY Sifra;")
    prop(fld, "BoundColumn", dbInteger, 1)
    prop(fld, "ColumnCount", dbInteger, 2)
    prop(fld, "ColumnHeads", dbBoolean, False)
    prop(fld, "ColumnWidths", dbText, "567;4536")
    prop(fld, "ListWidth", dbText, "5103")
    prop(fld, "ListRows", dbInteger, 20)
    prop(fld, "LimitToList", dbBoolean, True)


for name, typ, size, cap, lkp, ex in MAIN:
    fld = td.Fields(name)
    prop(fld, "Caption", dbText, cap)
    if "fmt" in ex:
        prop(fld, "Format", dbText, ex["fmt"])
    if lkp:
        set_lookup(fld, lkp)

# ---------------------------------------------------------------- child tables
def child_table(name, desc, fields, pk, lookups):
    t = db.CreateTableDef(name)
    for fname, ftyp, fsize, auto in fields:
        f = t.CreateField(fname, ftyp, fsize) if fsize else t.CreateField(fname, ftyp)
        if auto:
            f.Attributes = f.Attributes | dbAutoIncrField
        t.Fields.Append(f)
    ix = t.CreateIndex("PrimaryKey"); ix.Primary = True; ix.Unique = True
    for k in pk:
        ix.Fields.Append(ix.CreateField(k))
    t.Indexes.Append(ix)
    db.TableDefs.Append(t)
    t = db.TableDefs(name)
    prop(t, "Description", dbText, desc)
    for fname, l in lookups.items():
        set_lookup(t.Fields(fname), l)
    return t

t = child_table("tbl_PozarTeskotija", "10.VII Тешкотии при интервенцијата (повеќе по лист)",
                [("PozarID", dbLong, 0, False), ("TeskotijaSifra", dbInteger, 0, False)],
                ["PozarID", "TeskotijaSifra"], {"TeskotijaSifra": "lkp_Teskotija"})
prop(t.Fields("PozarID"), "Caption", dbText, "Лист (ИД)")
prop(t.Fields("TeskotijaSifra"), "Caption", dbText, "Тешкотија")

t = child_table("tbl_PozarUcesnik", "11. Учесници во интервенцијата",
                [("PozarID", dbLong, 0, False), ("TipUcesnikSifra", dbInteger, 0, False),
                 ("BrojPPVozila", dbInteger, 0, False), ("BrojUcesnici", dbInteger, 0, False),
                 ("BrojRabotniCasovi", dbDouble, 0, False)],
                ["PozarID", "TipUcesnikSifra"], {"TipUcesnikSifra": "lkp_TipUcesnik"})
for fn, c in [("PozarID", "Лист (ИД)"), ("TipUcesnikSifra", "Учесници"), ("BrojPPVozila", "Број на ПП возила"),
              ("BrojUcesnici", "Број на учесници"), ("BrojRabotniCasovi", "Број на работни часови")]:
    prop(t.Fields(fn), "Caption", dbText, c)
for fn in ("BrojPPVozila", "BrojUcesnici", "BrojRabotniCasovi"):
    t.Fields(fn).ValidationRule = ">=0 Or Is Null"
    t.Fields(fn).ValidationText = "Вредноста не може да биде негативна."

# documents / files: stored in a shared network folder, the DB keeps the path
t = db.CreateTableDef("tbl_Dokument")
for fname, ftyp, fsize, auto in [("DokumentID", dbLong, 0, True), ("PozarID", dbLong, 0, False),
                                 ("P2ID", dbLong, 0, False),
                                 ("TipDokumentSifra", dbInteger, 0, False), ("Opis", dbText, 255, False),
                                 ("ImeDatoteka", dbText, 255, False), ("PatekaDatoteka", dbMemo, 0, False),
                                 ("VnesenOd", dbText, 80, False), ("VnesenoNa", dbDate, 0, False)]:
    f = t.CreateField(fname, ftyp, fsize) if fsize else t.CreateField(fname, ftyp)
    if auto:
        f.Attributes = f.Attributes | dbAutoIncrField
    if ftyp == dbText:
        f.AllowZeroLength = True
    t.Fields.Append(f)
t.Fields("VnesenoNa").DefaultValue = "Now()"
t.Fields("TipDokumentSifra").DefaultValue = "1"
t.Fields("PatekaDatoteka").Required = True
ix = t.CreateIndex("PrimaryKey"); ix.Primary = True; ix.Unique = True
ix.Fields.Append(ix.CreateField("DokumentID")); t.Indexes.Append(ix)
ix = t.CreateIndex("ix_PozarID"); ix.Fields.Append(ix.CreateField("PozarID")); t.Indexes.Append(ix)
ix = t.CreateIndex("ix_P2ID"); ix.Fields.Append(ix.CreateField("P2ID")); t.Indexes.Append(ix)
t.ValidationRule = "([PozarID] Is Null) <> ([P2ID] Is Null)"
t.ValidationText = "Документот мора да припаѓа на точно еден лист (П-1 или П-2)."
db.TableDefs.Append(t)
t = db.TableDefs("tbl_Dokument")
prop(t, "Description", dbText, "Датотеки поврзани со лист П-1 или П-2 (скенови, фотографии, записници). Датотеката е во мрежна папка, тука е патеката.")
for fn, c in [("DokumentID", "ИД"), ("PozarID", "Лист П-1 (ИД)"), ("P2ID", "Лист П-2 (ИД)"), ("TipDokumentSifra", "Тип на документ"),
              ("Opis", "Опис"), ("ImeDatoteka", "Име на датотека"), ("PatekaDatoteka", "Патека до датотеката"),
              ("VnesenOd", "Внесено од"), ("VnesenoNa", "Внесено на")]:
    prop(t.Fields(fn), "Caption", dbText, c)
prop(t.Fields("VnesenoNa"), "Format", dbText, DT_FMT)
set_lookup(t.Fields("TipDokumentSifra"), "lkp_TipDokument")

# settings (shared, in the data file)
t = db.CreateTableDef("tbl_Postavki")
f = t.CreateField("Kluc", dbText, 50); t.Fields.Append(f)
f = t.CreateField("Vrednost", dbText, 255); f.AllowZeroLength = True; t.Fields.Append(f)
f = t.CreateField("Opis", dbText, 255); f.AllowZeroLength = True; t.Fields.Append(f)
ix = t.CreateIndex("PrimaryKey"); ix.Primary = True; ix.Unique = True
ix.Fields.Append(ix.CreateField("Kluc")); t.Indexes.Append(ix)
db.TableDefs.Append(t)
prop(db.TableDefs("tbl_Postavki"), "Description", dbText, "Поставки на системот")
rs = db.OpenRecordset("tbl_Postavki")
rs.AddNew(); rs.Fields("Kluc").Value = "DokumentiRoot"; rs.Fields("Vrednost").Value = ""
rs.Fields("Opis").Value = "Мрежна папка каде се чуваат скеновите и фотографиите (на пр. \\\\SERVER\\TPPE\\Dokumenti)"; rs.Update(); rs.Close()

# ---------------------------------------------------------------- relationships
def rel(primary, pk, foreign, fk, cascade=False):
    r = db.CreateRelation(f"rel_{foreign}_{fk}_{primary}"[:64], primary, foreign,
                          dbRelationDeleteCascade if cascade else 0)
    f = r.CreateField(pk); f.ForeignName = fk; r.Fields.Append(f)
    db.Relations.Append(r)

for name, typ, size, cap, lkp, ex in MAIN:
    if lkp:
        rel(lkp, "Sifra", "tbl_Pozar", name)
rel("tbl_Pozar", "PozarID", "tbl_PozarTeskotija", "PozarID", True)
rel("lkp_Teskotija", "Sifra", "tbl_PozarTeskotija", "TeskotijaSifra")
rel("tbl_Pozar", "PozarID", "tbl_PozarUcesnik", "PozarID", True)
rel("lkp_TipUcesnik", "Sifra", "tbl_PozarUcesnik", "TipUcesnikSifra")
rel("tbl_Pozar", "PozarID", "tbl_Dokument", "PozarID", True)
rel("lkp_TipDokument", "Sifra", "tbl_Dokument", "TipDokumentSifra")
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'build_p2.py'), encoding='utf-8').read())

db.Close()

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'build_fe.py'), encoding='utf-8').read())
