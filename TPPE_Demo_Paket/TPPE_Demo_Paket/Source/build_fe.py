# -*- coding: utf-8 -*-
# Front end: linked tables + queries + UI metadata (sys_*). Executed from build_p1.py (shares its namespace).

fe = eng.CreateDatabase(FE, dbLangGeneral, 128)

be = eng.OpenDatabase(OUT)
tables = [t.Name for t in be.TableDefs if not t.Name.startswith("MSys")]
be.Close()
for tn in tables:
    td = fe.CreateTableDef(tn)
    td.Connect = ";DATABASE=" + OUT
    td.SourceTableName = tn
    fe.TableDefs.Append(td)

# ---------------------------------------------------------------- queries (Cyrillic column names for users)
Q = {
"qry_PregledPozari": """
SELECT p.PozarID AS [ИД], p.Godina AS [Година], p.RedenBroj AS [Реден број], p.PozarNastanal AS [Настанал],
 p.UlicaBroj AS [Улица и број], o.Naziv AS [Општина], g.Naziv AS [Градежен објект], s.Naziv AS [Сообраќајно средство],
 pr.Naziv AS [Предизвикан], c.Naziv AS [Причина], k.Naziv AS [Класа], p.MaterijalnaSteta_den AS [Штета (ден)],
 p.OpozarenaPovrsina_m2 AS [Површина (m²)],
 IIf(p.PoginatiPozarnikari Is Null,0,p.PoginatiPozarnikari)+IIf(p.PoginatiOstanati Is Null,0,p.PoginatiOstanati) AS [Погинати],
 IIf(p.PovredeniPozarnikari Is Null,0,p.PovredeniPozarnikari)+IIf(p.PovredeniOstanati Is Null,0,p.PovredeniOstanati) AS [Повредени],
 DateDiff("n",p.PrijavaPrimena,p.DojdenoNaMesto) AS [Одзив (мин)],
 DateDiff("n",p.PrijavaPrimena,p.IntervencijaZavrsena) AS [Траење интервенција (мин)]
FROM ((((((tbl_Pozar AS p LEFT JOIN lkp_Opstina AS o ON p.OpstinaSifra=o.Sifra)
 LEFT JOIN lkp_GradezenObjekt AS g ON p.GradezenObjektSifra=g.Sifra)
 LEFT JOIN lkp_SoobrakjajnoSredstvo AS s ON p.SoobrakjajnoSredstvoSifra=s.Sifra)
 LEFT JOIN lkp_Predizvikan AS pr ON p.PredizvikanSifra=pr.Sifra)
 LEFT JOIN lkp_Pricina AS c ON p.PricinaSifra=c.Sifra)
 LEFT JOIN lkp_KlasaPozar AS k ON p.KlasaSifra=k.Sifra)
ORDER BY p.PozarNastanal DESC;""",
"qry_Stat_PoGodinaMesec": """
SELECT Year(PozarNastanal) AS [Година], Month(PozarNastanal) AS [Месец], Count(*) AS [Број пожари],
 Sum(MaterijalnaSteta_den) AS [Вкупна штета (ден)], Sum(OpozarenaPovrsina_m2) AS [Вкупна површина (m²)],
 Sum(IIf(PoginatiPozarnikari Is Null,0,PoginatiPozarnikari)+IIf(PoginatiOstanati Is Null,0,PoginatiOstanati)) AS [Погинати],
 Sum(IIf(PovredeniPozarnikari Is Null,0,PovredeniPozarnikari)+IIf(PovredeniOstanati Is Null,0,PovredeniOstanati)) AS [Повредени]
FROM tbl_Pozar WHERE PozarNastanal Is Not Null
GROUP BY Year(PozarNastanal), Month(PozarNastanal)
ORDER BY Year(PozarNastanal) DESC, Month(PozarNastanal) DESC;""",
"qry_Stat_PoOpstina": """
SELECT o.Naziv AS [Општина], Count(p.PozarID) AS [Број пожари], Sum(p.MaterijalnaSteta_den) AS [Вкупна штета (ден)],
 Round(Avg(DateDiff("n",p.PrijavaPrimena,p.DojdenoNaMesto)),1) AS [Просечен одзив (мин)]
FROM tbl_Pozar AS p LEFT JOIN lkp_Opstina AS o ON p.OpstinaSifra=o.Sifra
GROUP BY o.Naziv ORDER BY Count(p.PozarID) DESC;""",
"qry_Stat_PoPricina": """
SELECT c.Sifra AS [Шифра], c.Naziv AS [Причина], Count(p.PozarID) AS [Број пожари], Sum(p.MaterijalnaSteta_den) AS [Вкупна штета (ден)]
FROM lkp_Pricina AS c LEFT JOIN tbl_Pozar AS p ON c.Sifra=p.PricinaSifra
GROUP BY c.Sifra, c.Naziv ORDER BY c.Sifra;""",
"qry_Stat_PoObjekt": """
SELECT g.Sifra AS [Шифра], g.Naziv AS [Градежен објект], Count(p.PozarID) AS [Број пожари], Sum(p.MaterijalnaSteta_den) AS [Вкупна штета (ден)]
FROM lkp_GradezenObjekt AS g LEFT JOIN tbl_Pozar AS p ON g.Sifra=p.GradezenObjektSifra
GROUP BY g.Sifra, g.Naziv ORDER BY g.Sifra;""",
"qry_Stat_Teskotii": """
SELECT t.Sifra AS [Шифра], t.Naziv AS [Тешкотија], Count(pt.PozarID) AS [Број случаи]
FROM lkp_Teskotija AS t LEFT JOIN tbl_PozarTeskotija AS pt ON t.Sifra=pt.TeskotijaSifra
GROUP BY t.Sifra, t.Naziv ORDER BY t.Sifra;""",
"qry_Stat_Ucesnici": """
SELECT u.Naziv AS [Учесници], Sum(pu.BrojPPVozila) AS [ПП возила], Sum(pu.BrojUcesnici) AS [Број учесници],
 Sum(pu.BrojRabotniCasovi) AS [Работни часови]
FROM lkp_TipUcesnik AS u LEFT JOIN tbl_PozarUcesnik AS pu ON u.Sifra=pu.TipUcesnikSifra
GROUP BY u.Sifra, u.Naziv ORDER BY u.Sifra;""",
"qry_Stat_PotrosenoSredstva": """
SELECT Year(PozarNastanal) AS [Година], Sum(Voda_l) AS [Вода (л)], Sum(Penilo_l) AS [Пенило (л)],
 Sum(Prasok_kg) AS [Прашак (кгр)], Sum(CO2_kg) AS [CO2 (кгр)], Sum(MlazoviVoda) AS [Млазови вода], Sum(MlazoviPena) AS [Млазови пена]
FROM tbl_Pozar WHERE PozarNastanal Is Not Null GROUP BY Year(PozarNastanal) ORDER BY Year(PozarNastanal) DESC;""",
"qry_ListoviBezDokument": """
SELECT p.PozarID AS [ИД], p.Godina AS [Година], p.RedenBroj AS [Реден број], p.PozarNastanal AS [Настанал], p.UlicaBroj AS [Улица и број]
FROM tbl_Pozar AS p WHERE NOT EXISTS (SELECT 1 FROM tbl_Dokument d WHERE d.PozarID=p.PozarID)
ORDER BY p.Godina DESC, p.RedenBroj;""",
}
for qn, sql in Q.items():
    fe.CreateQueryDef(qn, sql.strip())

# ---------------------------------------------------------------- P-2 queries
STETA_SUB = ("(SELECT s.P2ID, Sum(IIf(s.Drzavni_ha Is Null,0,s.Drzavni_ha)+IIf(s.Privatni_ha Is Null,0,s.Privatni_ha)"
             "+IIf(s.Drugi_ha Is Null,0,s.Drugi_ha)) AS Ha, Sum(IIf(s.Zaguba_000den Is Null,0,s.Zaguba_000den)) AS Zaguba "
             "FROM tbl_Pozar2Steta AS s GROUP BY s.P2ID)")
Q2 = {
"qry_P2_Pregled": f"""
SELECT p.P2ID AS [ИД], p.Godina AS [Година], p.RedenBroj AS [Реден број], p.VremeNastanuvanje AS [Настанал],
 o.Naziv AS [Општина], p.NaselenoMestoIme AS [Населено место], p.PobliskaLokacija AS [Локација],
 t.Naziv AS [Тип на пожар], op.Naziv AS [Степен на опасност],
 st.Ha AS [Опожарено (ha)], st.Zaguba AS [Загуби (x1000 ден)],
 p.Poginati AS [Погинати], p.Povredeni AS [Повредени],
 DateDiff("n",p.VremePrijavuvanje,p.VremePristignuvanje) AS [Одзив (мин)],
 Round(DateDiff("n",p.VremeNastanuvanje,p.VremeLikvidiranje)/60,1) AS [Траење (часови)]
FROM (((tbl_Pozar2 AS p LEFT JOIN lkp_Opstina AS o ON p.OpstinaSifra=o.Sifra)
 LEFT JOIN lkp_P2_TipPozar AS t ON p.TipPozarSifra=t.Sifra)
 LEFT JOIN lkp_P2_Opasnost AS op ON p.OpasnostSifra=op.Sifra)
 LEFT JOIN {STETA_SUB} AS st ON p.P2ID=st.P2ID
ORDER BY p.Godina DESC, Val(p.RedenBroj) DESC;""",
"qry_P2_ListoviBezDokument": """
SELECT p.P2ID AS [ИД], p.Godina AS [Година], p.RedenBroj AS [Реден број], p.VremeNastanuvanje AS [Настанал],
 p.PobliskaLokacija AS [Локација]
FROM tbl_Pozar2 AS p WHERE NOT EXISTS (SELECT 1 FROM tbl_Dokument d WHERE d.P2ID=p.P2ID)
ORDER BY p.Godina DESC, p.RedenBroj;""",
"qry_P2_Stat_PoGodinaMesec": f"""
SELECT Year(p.VremeNastanuvanje) AS [Година], Month(p.VremeNastanuvanje) AS [Месец], Count(*) AS [Број пожари],
 Sum(st.Ha) AS [Опожарено (ha)], Sum(st.Zaguba) AS [Загуби (x1000 ден)],
 Sum(p.Poginati) AS [Погинати], Sum(p.Povredeni) AS [Повредени]
FROM tbl_Pozar2 AS p LEFT JOIN {STETA_SUB} AS st ON p.P2ID=st.P2ID
WHERE p.VremeNastanuvanje Is Not Null
GROUP BY Year(p.VremeNastanuvanje), Month(p.VremeNastanuvanje)
ORDER BY Year(p.VremeNastanuvanje) DESC, Month(p.VremeNastanuvanje) DESC;""",
"qry_P2_Stat_PoOpstina": f"""
SELECT o.Naziv AS [Општина], Count(p.P2ID) AS [Број пожари], Sum(st.Ha) AS [Опожарено (ha)],
 Sum(st.Zaguba) AS [Загуби (x1000 ден)], Round(Avg(DateDiff("n",p.VremePrijavuvanje,p.VremePristignuvanje)),1) AS [Просечен одзив (мин)]
FROM (tbl_Pozar2 AS p LEFT JOIN lkp_Opstina AS o ON p.OpstinaSifra=o.Sifra) LEFT JOIN {STETA_SUB} AS st ON p.P2ID=st.P2ID
GROUP BY o.Naziv ORDER BY Count(p.P2ID) DESC;""",
"qry_P2_Stat_Pricini": """
SELECT '4.1 Природно' AS [Група], l.Sifra AS [Шифра], l.Naziv AS [Причина], Count(p.P2ID) AS [Број пожари]
FROM lkp_P2_Prirodno AS l LEFT JOIN tbl_Pozar2 AS p ON l.Sifra=p.PrirodnoSifra GROUP BY l.Sifra, l.Naziv
UNION ALL
SELECT '4.2 Небрежност', l.Sifra, l.Naziv, Count(p.P2ID)
FROM lkp_P2_Nebreznost AS l LEFT JOIN tbl_Pozar2 AS p ON l.Sifra=p.NebreznostSifra GROUP BY l.Sifra, l.Naziv
UNION ALL
SELECT '4.3 Други причини', l.Sifra, l.Naziv, Count(p.P2ID)
FROM lkp_P2_DrugiPricini AS l LEFT JOIN tbl_Pozar2 AS p ON l.Sifra=p.DrugiPriciniSifra GROUP BY l.Sifra, l.Naziv
UNION ALL
SELECT '4.5 Намера', 1, 'Да', Count(p.P2ID) FROM tbl_Pozar2 AS p WHERE p.NameraSifra=1
UNION ALL
SELECT '4.6 Неутврдено', 1, 'Да', Count(p.P2ID) FROM tbl_Pozar2 AS p WHERE p.NeutvrdenoSifra=1
ORDER BY 1, 2;""",
"qry_P2_Stat_PoTip": f"""
SELECT t.Sifra AS [Шифра], t.Naziv AS [Тип на пожар], Count(p.P2ID) AS [Број пожари], Sum(st.Ha) AS [Опожарено (ha)],
 Sum(st.Zaguba) AS [Загуби (x1000 ден)]
FROM (lkp_P2_TipPozar AS t LEFT JOIN tbl_Pozar2 AS p ON t.Sifra=p.TipPozarSifra) LEFT JOIN {STETA_SUB} AS st ON p.P2ID=st.P2ID
GROUP BY t.Sifra, t.Naziv ORDER BY t.Sifra;""",
"qry_P2_Stat_Steta": """
SELECT p.Godina AS [Година], l.Naziv AS [Категорија], Sum(s.Drzavni_ha) AS [Државни (ha)], Sum(s.Privatni_ha) AS [Приватни (ha)],
 Sum(s.Drugi_ha) AS [Други (ha)], Sum(s.Zaguba_000den) AS [Загуби (x1000 ден)]
FROM (tbl_Pozar2Steta AS s INNER JOIN tbl_Pozar2 AS p ON s.P2ID=p.P2ID) INNER JOIN lkp_P2_KategorijaSteta AS l ON s.KategorijaSifra=l.Sifra
GROUP BY p.Godina, l.Sifra, l.Naziv ORDER BY p.Godina DESC, l.Sifra;""",
"qry_P2_Stat_Zemjodelski": """
SELECT p.Godina AS [Година], l.Naziv AS [Култура], Sum(z.Drz_Pov) AS [Државни пов], Sum(z.Drz_Kol) AS [Државни кол],
 Sum(z.Priv_Pov) AS [Приватни пов], Sum(z.Priv_Kol) AS [Приватни кол], Sum(z.Drug_Pov) AS [Други пов], Sum(z.Drug_Kol) AS [Други кол]
FROM (tbl_Pozar2Zemjodelski AS z INNER JOIN tbl_Pozar2 AS p ON z.P2ID=p.P2ID) INNER JOIN lkp_P2_Kultura AS l ON z.KulturaSifra=l.Sifra
GROUP BY p.Godina, l.Sifra, l.Naziv ORDER BY p.Godina DESC, l.Sifra;""",
"qry_P2_Stat_Sumi": """
SELECT p.Godina AS [Година], m.Naziv AS [Мерка], a.Naziv AS [Старост],
 Sum(s.G1_Drz) AS [1 држ], Sum(s.G1_Priv) AS [1 прив], Sum(s.G2_Drz) AS [2 држ], Sum(s.G2_Priv) AS [2 прив],
 Sum(s.G3_Drz) AS [3 држ], Sum(s.G3_Priv) AS [3 прив]
FROM ((tbl_Pozar2Suma AS s INNER JOIN tbl_Pozar2 AS p ON s.P2ID=p.P2ID) INNER JOIN lkp_P2_Merka AS m ON s.MerkaSifra=m.Sifra)
 INNER JOIN lkp_P2_Starost AS a ON s.StarostSifra=a.Sifra
GROUP BY p.Godina, m.Sifra, m.Naziv, a.Sifra, a.Naziv ORDER BY p.Godina DESC, m.Sifra, a.Sifra;""",
"qry_P2_Stat_Angazman": """
SELECT '7.1 Гасначи' AS [Дел], l.Sifra AS [Шифра], l.Naziv AS [Назив], Sum(g.BrojLugje) AS [Број], 0 AS [Исфрлувања]
FROM lkp_P2_Gasnaci AS l LEFT JOIN tbl_Pozar2Gasnaci AS g ON l.Sifra=g.GrupaSifra GROUP BY l.Sifra, l.Naziv
UNION ALL
SELECT '7.2 Возила', l.Sifra, l.Naziv, Sum(v.Broj), Sum(v.BrojIsfrluvanja)
FROM lkp_P2_Vozilo AS l LEFT JOIN tbl_Pozar2Vozila AS v ON l.Sifra=v.VoziloSifra GROUP BY l.Sifra, l.Naziv
ORDER BY 1, 2;""",
}
for qn, sql in Q2.items():
    fe.CreateQueryDef(qn, sql.strip())

# ---------------------------------------------------------------- sys_Tekst (all UI text; VBA stays ASCII)
TEKST = {
    "app_title": "ТППЕ Скопје – Пожари П-1",
    "hdr1": "ГРАД СКОПЈЕ",
    "hdr2": "ТЕРИТОРИЈАЛНА ПРОТИВ ПОЖАРНА ЕДИНИЦА НА ГРАД СКОПЈЕ",
    "hdr3": "БРИГАДА ЗА ПРОТИВ ПОЖАРНА ЗАШТИТА НА ГРАД СКОПЈЕ",
    "naslov": "СТАТИСТИЧКИ ЛИСТ ЗА ПОЖАР П-1 (за објекти)",
    "frmPozar": "Лист П-1",
    "tab1": "1–3 Место / оштетен", "tab2": "4–6 Објект / причина", "tab3": "7–9 Време",
    "tab4": "10 Тактички настап", "tab5": "11 Учесници", "tab6": "12–15 Последици", "tab7": "Потпис и документи",
    "btnNov": "Нов лист", "btnBaraj": "Најди лист", "btnPecati": "Печати", "btnZatvori": "Затвори",
    "btnDodadiDok": "Додади датотека(и)...", "btnOtvoriDok": "Отвори избран документ",
    "lblTeskotii": "VII. Тешкотии при интервенцијата (може повеќе):",
    "lblUcesnici": "11. Учесници во интервенцијата:",
    "lblDokumenti": "Документи (двоен клик на името ја отвора датотеката):",
    "pr_godina": "Година на листот:", "pr_broj": "Реден број на листот:",
    "msg_nemalist": "Листот не е пронајден.",
    "msg_zacuvaj": "Прво зачувајте го листот (реден број и година).",
    "msg_nemaroot": "Не е поставена папка за документи (Почетна > Папка за документи).",
    "msg_rootnedostapen": "Папката за документи не е достапна: ",
    "msg_nemadat": "Датотеката не постои или не е достапна: ",
    "msg_dodadeni": "Додадени датотеки: ",
    "msg_povrzano": "Базата е поврзана: ",
    "msg_papka": "Папка за документи: ",
    "dlg_izberi": "Изберете датотеки за прикачување", "dlg_baza": "Изберете ја базата со податоци (TPPE_Pozari_Data.accdb)",
    "dlg_papka": "Изберете папка за документи",
    "pocetna": "ТППЕ Скопје – Пожари П-1",
    "p_nov": "Нов лист П-1", "p_listovi": "Отвори / пребарај листови", "p_pregled": "Преглед на сите пожари",
    "p_stat": "Статистика:", "p_bezdok": "Листови без документ", "p_baza": "Поврзи база со податоци...",
    "p_papka": "Папка за документи...", "p_izlez": "Излез", "p_postavki": "Поставки:",
    "qry_Stat_PoGodinaMesec": "По година и месец", "qry_Stat_PoOpstina": "По општина",
    "qry_Stat_PoPricina": "По причина", "qry_Stat_PoObjekt": "По објект", "qry_Stat_Teskotii": "Тешкотии",
    "qry_Stat_Ucesnici": "Учесници", "qry_Stat_PotrosenoSredstva": "Потрошени средства",
    "r_vozila": "возила", "r_ucesnici": "учесници", "r_casovi": "часови",
    "r_ucesnici_hdr": "11. Учесници во интервенцијата:", "r_teskotii_hdr": "10.VII Тешкотии при интервенцијата:",
    "r_datum": "Дата:", "r_komandir": "Командир на чета:", "r_komandant": "Командант:", "r_mp": "М.П.",
    "r_reden": "Реден број на листот:",
}

TEKST.update({
    "app_title": "ТППЕ Скопје – Пожари П-1 / П-2",
    "pocetna": "ТППЕ Скопје – Пожари П-1 / П-2",
    "p_grupa1": "П-1 Пожари во објекти:", "p_grupa2": "П-2 Пожари на отворени простори:",
    "p2_nov": "Нов лист П-2", "p2_stat": "Статистика П-2:", "p_stat": "Статистика П-1:",
    "naslov2": "СТАТИСТИЧКИ ЛИСТ ЗА ПОЖАР П-2 (за отворени простори)",
    "frmPozar2": "Лист П-2",
    "p2tab1": "1 Локација", "p2tab2": "2–3 Време / откривање", "p2tab3": "4 Причини", "p2tab4": "5–6 Услови / тип",
    "p2tab5": "7 Ангажирање", "p2tab6": "8–9 Тактика / загуби", "p2tab7": "10.1 Земјоделски", "p2tab8": "10.2 Шуми",
    "p2tab9": "Потпис и документи",
    "lbl2Gasnaci": "7.1 Гасначи (број на луѓе):", "lbl2Vozila": "7.2 Сувоземни возила и воздухоплови:",
    "lbl2Steta": "9.3 Директна материјална штета – површина (ha) и загуби (x 1.000 ден):",
    "lbl2Zemjodelski": "10.1 Структура на опожарената површина (пов. / кол.):",
    "lbl2Oddel": "10.2.3 Оддел / пододдел / загрозеност:",
    "lbl2Suma": "10.2.4 Структура на опожарена површина – по површина (ha) и по дрвна маса (m³); групи 1 / 2 / 3, држ. / прив.:",
    "qry_P2_Stat_PoGodinaMesec": "По година и месец", "qry_P2_Stat_PoOpstina": "По општина",
    "qry_P2_Stat_Pricini": "По причина", "qry_P2_Stat_PoTip": "По тип на пожар", "qry_P2_Stat_Steta": "Материјална штета",
    "qry_P2_Stat_Zemjodelski": "Земјоделски површини", "qry_P2_Stat_Sumi": "Шуми", "qry_P2_Stat_Angazman": "Луѓе и возила",
    "r2_hdr_gasnaci": "7.1 Гасначи (број на луѓе):", "r2_hdr_vozila": "7.2 Сувоземни возила и воздухоплови:",
    "r2_hdr_steta": "9.3 Директна материјална штета:", "r2_hdr_zemj": "10.1 Земјоделски земјишта (пов. / кол.):",
    "r2_hdr_oddel": "10.2.3 Оддел / пододдел / загрозеност:", "r2_hdr_suma": "10.2.4 Структура на опожарена шумска површина (држ. / прив.):",
    "r2_isfr": "исфрлувања", "r2_drz": "државни", "r2_priv": "приватни", "r2_drugi": "други", "r2_zaguba": "загуби x1.000 ден",
    "r2_vkupno": "Вкупно", "r2_oddel": "оддел", "r2_pododdel": "пододдел", "r2_zagr": "загрозеност",
})
td = fe.CreateTableDef("sys_Tekst")
td.Fields.Append(td.CreateField("Kluc", dbText, 50))
f = td.CreateField("Tekst", dbText, 255); f.AllowZeroLength = True; td.Fields.Append(f)
ix = td.CreateIndex("PrimaryKey"); ix.Primary = True; ix.Unique = True
ix.Fields.Append(ix.CreateField("Kluc")); td.Indexes.Append(ix)
fe.TableDefs.Append(td)
rs = fe.OpenRecordset("sys_Tekst")
for kk, vv in TEKST.items():
    rs.AddNew(); rs.Fields("Kluc").Value = kk; rs.Fields("Tekst").Value = vv; rs.Update()
rs.Close()

# ---------------------------------------------------------------- sys_Polinja (form/report layout metadata)
PAGE = {}
groups = [
    (1, ["RedenBroj", "Godina", "UlicaBroj", "OpstinaSifra", "OddalecenostKm", "OstetenIme", "GrankaDejnostSifra",
         "GrankaDejnostOpis", "SopstvenostSifra", "OsiguranostSifra"]),
    (2, ["GradezenObjektSifra", "PolozbaSifra", "StepenOstetuvanjeSifra", "SoobrakjajnoSredstvoSifra", "OstanatoSifra",
         "OstanatoKolicina", "OstanatoOpis", "PredizvikanSifra", "PricinaSifra"]),
    (3, ["PozarNastanal", "VoRabotnoVremeSifra", "PrijavaPrimena", "DojdenoNaMesto", "PozarLokaliziran",
         "PozarLikvidiran", "IntervencijaZavrsena", "OtkrienSifra", "IzvestenaSifra"]),
    (4, ["PovrsinaPredDoagjanje_m2", "KlasaSifra", "TaktickiZafatSifra", "NivoGasnenjeSifra", "MlazoviVoda",
         "MlazoviPena", "BrojStraniSifra", "SirenjeVoSektorSifra", "SirenjeVoSektor_m2", "ProsirenNovSektorSifra",
         "ProsirenNovSektor_m2"]),
    (6, ["MaterijalnaSteta_den", "PoginatiPozarnikari", "PoginatiOstanati", "PovredeniPozarnikari", "PovredeniOstanati",
         "OpozarenaPovrsina_m2", "Voda_l", "Penilo_l", "Prasok_kg", "CO2_kg", "OstetenaOprema",
         "TPPENeUcestvuvalaSifra", "PodneseniPrijaviSifra"]),
    (7, ["DatumNaListot", "KomandirNaCeta", "Komandant", "Napomena", "VnesenOd", "VnesenoNa"]),
]
for pg, flds in groups:
    for n, fld in enumerate(flds, 1):
        PAGE[fld] = (pg, n)
meta = {m[0]: m for m in MAIN}
missing = [m[0] for m in MAIN if m[0] not in PAGE and m[0] != "PozarID"]
assert not missing, missing

td = fe.CreateTableDef("sys_Polinja")
for fn_, ft_, fs_ in [("Forma", dbText, 50), ("Pole", dbText, 64), ("Natpis", dbText, 255), ("Lookup", dbText, 64),
                      ("Memo", dbBoolean, 0), ("Strana", dbInteger, 0), ("Redosled", dbInteger, 0), ("Format", dbText, 50),
                      ("Sirina", dbInteger, 0), ("Zakl", dbBoolean, 0)]:
    f = td.CreateField(fn_, ft_, fs_) if fs_ else td.CreateField(fn_, ft_)
    if ft_ == dbText:
        f.AllowZeroLength = True
    td.Fields.Append(f)
fe.TableDefs.Append(td)
rs = fe.OpenRecordset("sys_Polinja")

def addmeta(forma, pole, natpis, lookup, memo, strana, red, fmt="", sirina=0, zakl=False):
    rs.AddNew()
    for kk, vv in (("Forma", forma), ("Pole", pole), ("Natpis", natpis), ("Lookup", lookup or ""), ("Memo", memo),
                   ("Strana", strana), ("Redosled", red), ("Format", fmt), ("Sirina", sirina), ("Zakl", zakl)):
        rs.Fields(kk).Value = vv
    rs.Update()

for fld, (pg, n) in PAGE.items():
    name, typ, size, cap, lkp, ex = meta[fld]
    addmeta("frm_Pozar", fld, cap, lkp, typ == dbMemo, pg, n, ex.get("fmt", ""))
addmeta("frm_sub_Ucesnici", "TipUcesnikSifra", "Учесници", "lkp_TipUcesnik", False, 0, 1, "", 3600)
addmeta("frm_sub_Ucesnici", "BrojPPVozila", "Број на ПП возила", "", False, 0, 2, "", 1800)
addmeta("frm_sub_Ucesnici", "BrojUcesnici", "Број на учесници", "", False, 0, 3, "", 1800)
addmeta("frm_sub_Ucesnici", "BrojRabotniCasovi", "Број на работни часови", "", False, 0, 4, "", 2200)
addmeta("frm_sub_Teskotii", "TeskotijaSifra", "Тешкотија", "lkp_Teskotija", False, 0, 1, "", 5000)
addmeta("frm_sub_Dokumenti", "TipDokumentSifra", "Тип", "lkp_TipDokument", False, 0, 1, "", 2400)
addmeta("frm_sub_Dokumenti", "ImeDatoteka", "Датотека", "", False, 0, 2, "", 3200, True)
addmeta("frm_sub_Dokumenti", "Opis", "Опис", "", False, 0, 3, "", 2800)
addmeta("frm_sub_Dokumenti", "VnesenOd", "Внесено од", "", False, 0, 4, "", 1300, True)
addmeta("frm_sub_Dokumenti", "VnesenoNa", "Внесено на", "", False, 0, 5, DT_FMT, 1700, True)

# ---------------------------------------------------------------- P-2 layout
groups2 = [
    (1, ["RedenBroj", "Godina", "OpstinaSifra", "NaselenoMestoSifra", "NaselenoMestoIme", "PobliskaLokacija",
         "GrankaDejnostSifra", "TopoSekcija", "TopoKvadrant", "Korisnik", "Sopstvenik"]),
    (2, ["VremeNastanuvanje", "VremeOtkrivanje", "VremePrijavuvanje", "VremePristignuvanje", "VremeLokaliziranje",
         "VremeLikvidiranje", "OtkrilSifra", "BlizinaSifra"]),
    (3, ["PrirodnoSifra", "NebreznostSifra", "DrugiPriciniSifra", "PovtoruvanjeSifra", "NameraSifra", "NeutvrdenoSifra",
         "PricinitelSifra", "PricinitelIme", "DenSifra"]),
    (4, ["MeteoStanica", "MeteoStanicaSifra", "MeteoCas", "DenoviOdVrnezi", "MaxTemperatura", "RelativnaVlaznost",
         "VeterBrzina", "VeterPravec", "Ekspozicija", "Naklon", "NadmorskaOd", "NadmorskaDo", "VegetacijaSifra",
         "VerojatnostZapaluvanje", "OpasnostSifra", "TipPozarSifra"]),
    (6, ["DirektnaSifra", "IndirektnaSifra", "RetardantiSifra", "Poginati", "Povredeni", "VozilaUnisteni", "VozilaOsteteni"]),
    (7, ["PasistaSifra"]),
    (8, ["NamenaSumaSifra", "Fitocenoza", "SumskostopanskaEdinica", "VidSumaSifra"]),
    (9, ["DatumNaListot", "KomandirNaCeta", "Komandant", "Napomena", "VnesenOd", "VnesenoNa"]),
]
meta2 = {m[0]: m for m in MAIN2}
placed2 = [f_ for _, fl in groups2 for f_ in fl]
assert sorted(placed2) == sorted(m[0] for m in MAIN2 if m[0] != "P2ID"), set(meta2) ^ set(placed2)
for pg, flds in groups2:
    for n, fld in enumerate(flds, 1):
        name, typ, size, cap, lkp, ex = meta2[fld]
        addmeta("frm_Pozar2", fld, cap, lkp, typ == dbMemo, pg, n, ex.get("fmt", ""))
SUB2 = {
    "frm_sub_P2Gasnaci": [("GrupaSifra", "Гасначи", "lkp_P2_Gasnaci", 4200, True), ("BrojLugje", "Број на луѓе", "", 1600, False)],
    "frm_sub_P2Vozila": [("VoziloSifra", "Возило", "lkp_P2_Vozilo", 2600, True), ("Broj", "Број", "", 1200, False),
                          ("BrojIsfrluvanja", "Бр. на исфрлувања", "", 2000, False)],
    "frm_sub_P2Steta": [("KategorijaSifra", "Категорија", "lkp_P2_KategorijaSteta", 2800, True),
                         ("Drzavni_ha", "Државни (ha)", "", 1400, False), ("Privatni_ha", "Приватни (ha)", "", 1400, False),
                         ("Drugi_ha", "Други (ha)", "", 1300, False), ("Zaguba_000den", "Загуби (x1.000 ден)", "", 1900, False)],
    "frm_sub_P2Zemjodelski": [("KulturaSifra", "Култура", "lkp_P2_Kultura", 3100, True),
                               ("Drz_Pov", "Држ. пов.", "", 1200, False), ("Drz_Kol", "Држ. кол.", "", 1200, False),
                               ("Priv_Pov", "Прив. пов.", "", 1200, False), ("Priv_Kol", "Прив. кол.", "", 1200, False),
                               ("Drug_Pov", "Други пов.", "", 1200, False), ("Drug_Kol", "Други кол.", "", 1200, False)],
    "frm_sub_P2Oddel": [("KolonaSifra", "Колона", "lkp_P2_OddelKolona", 1500, True), ("Oddel", "Оддел", "", 1500, False),
                         ("Pododdel", "Пододдел", "", 1500, False), ("Zagrozenost", "Загрозеност", "", 1600, False)],
    "frm_sub_P2Suma": [("MerkaSifra", "Мерка", "lkp_P2_Merka", 1800, True), ("StarostSifra", "Старост", "lkp_P2_Starost", 1500, True),
                        ("RedSifra", "Шифра", "", 800, False),
                        ("G1_Drz", "1 држ.", "", 1050, False), ("G1_Priv", "1 прив.", "", 1050, False),
                        ("G2_Drz", "2 држ.", "", 1050, False), ("G2_Priv", "2 прив.", "", 1050, False),
                        ("G3_Drz", "3 држ.", "", 1050, False), ("G3_Priv", "3 прив.", "", 1050, False)],
}
for frm_, cols in SUB2.items():
    for n, (fld, cap, lkp, w_, zk) in enumerate(cols, 1):
        addmeta(frm_, fld, cap, lkp, False, 0, n, "", w_, zk)
rs.Close()
fe.Close()
print("OK FE", FE)
