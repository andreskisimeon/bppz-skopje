# -*- coding: utf-8 -*-
# P-2 end-to-end test on copies of BE/FE: insert sheet, pre-create grid rows (same SQL as VBA P2KreirajRedovi),
# fill values, run every P-2 query + the report SQL, check validation rules and cascade delete.
import sys, datetime as dt, os, shutil, re
sys.stdout.reconfigure(encoding="utf-8")
import win32com.client as w
BE, FE, BAS = sys.argv[1], sys.argv[2], sys.argv[3]
work = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vtest2"); shutil.rmtree(work, ignore_errors=True); os.makedirs(work)
be2, fe2 = os.path.join(work, "be.accdb"), os.path.join(work, "fe.accdb")
shutil.copy(BE, be2); shutil.copy(FE, fe2)
eng = w.Dispatch("DAO.DBEngine.120")
db = eng.OpenDatabase(fe2)
for i in range(db.TableDefs.Count):
    td = db.TableDefs(i)
    if td.Connect.startswith(";DATABASE="):
        td.Connect = ";DATABASE=" + be2; td.RefreshLink()
fails = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: fails.append(msg)
def scalar(sql):
    r = db.OpenRecordset(sql); v = r.Fields(0).Value; r.Close(); return v
def rejected(sql, msg):
    try:
        db.Execute(sql, 128); ok(False, "rejected: " + msg)
    except Exception:
        ok(True, "rejected: " + msg)

rs = db.OpenRecordset("tbl_Pozar2", 2); rs.AddNew()
for k, v in dict(RedenBroj="1", Godina=2026, OpstinaSifra=8, NaselenoMestoIme="Тест село", PobliskaLokacija="Водно, над Средно Водно",
                 OtkrilSifra=2, BlizinaSifra=2, NebreznostSifra=5, PricinitelSifra=2, DenSifra=2, MaxTemperatura=37.5,
                 RelativnaVlaznost=18, VeterBrzina=25, NadmorskaOd=600, NadmorskaDo=850, VegetacijaSifra=2,
                 OpasnostSifra=4, TipPozarSifra=2, DirektnaSifra=2, Povredeni=1, NamenaSumaSifra=3, VidSumaSifra=2).items():
    rs.Fields(k).Value = v
rs.Update(); rs.Bookmark = rs.LastModified; pid = rs.Fields("P2ID").Value; rs.Close()
print("P2ID", pid)
# times as Jet literals (pywin32 shifts naive datetimes by the UTC offset)
db.Execute(f"UPDATE tbl_Pozar2 SET VremeNastanuvanje=#2026-08-14 13:10#, VremeOtkrivanje=#2026-08-14 13:20#, "
           f"VremePrijavuvanje=#2026-08-14 13:25#, VremePristignuvanje=#2026-08-14 13:47#, "
           f"VremeLokaliziranje=#2026-08-14 16:00#, VremeLikvidiranje=#2026-08-14 19:10# WHERE P2ID={pid}", 128)
ok(scalar(f"SELECT Format(VremeLikvidiranje,'hh:nn') FROM tbl_Pozar2 WHERE P2ID={pid}") == "19:10", "times stored as typed")

# --- exact SQL of VBA P2KreirajRedovi
for t, k, l in [("tbl_Pozar2Gasnaci", "GrupaSifra", "lkp_P2_Gasnaci"), ("tbl_Pozar2Vozila", "VoziloSifra", "lkp_P2_Vozilo"),
                ("tbl_Pozar2Steta", "KategorijaSifra", "lkp_P2_KategorijaSteta"), ("tbl_Pozar2Zemjodelski", "KulturaSifra", "lkp_P2_Kultura"),
                ("tbl_Pozar2Oddel", "KolonaSifra", "lkp_P2_OddelKolona")]:
    db.Execute(f"INSERT INTO {t} (P2ID, {k}) SELECT {pid}, Sifra FROM {l} WHERE Sifra NOT IN (SELECT {k} FROM {t} WHERE P2ID={pid})", 128)
sql_suma = (f"INSERT INTO tbl_Pozar2Suma (P2ID, MerkaSifra, StarostSifra) SELECT {pid}, m.Sifra, s.Sifra "
            f"FROM lkp_P2_Merka AS m, lkp_P2_Starost AS s WHERE NOT EXISTS (SELECT 1 FROM tbl_Pozar2Suma AS x "
            f"WHERE x.P2ID={pid} AND x.MerkaSifra=m.Sifra AND x.StarostSifra=s.Sifra)")
db.Execute(sql_suma, 128); db.Execute(sql_suma, 128)   # 2nd run must add nothing
cnt = {t: scalar(f"SELECT Count(*) FROM {t} WHERE P2ID={pid}") for t in
       ("tbl_Pozar2Gasnaci", "tbl_Pozar2Vozila", "tbl_Pozar2Steta", "tbl_Pozar2Zemjodelski", "tbl_Pozar2Oddel", "tbl_Pozar2Suma")}
ok(cnt == {"tbl_Pozar2Gasnaci": 8, "tbl_Pozar2Vozila": 7, "tbl_Pozar2Steta": 4, "tbl_Pozar2Zemjodelski": 8,
           "tbl_Pozar2Oddel": 4, "tbl_Pozar2Suma": 8}, f"grid rows pre-created, idempotent {cnt}")

for sql in [f"UPDATE tbl_Pozar2Gasnaci SET BrojLugje=14 WHERE P2ID={pid} AND GrupaSifra=3",
            f"UPDATE tbl_Pozar2Gasnaci SET BrojLugje=6 WHERE P2ID={pid} AND GrupaSifra=4",
            f"UPDATE tbl_Pozar2Vozila SET Broj=3 WHERE P2ID={pid} AND VoziloSifra=1",
            f"UPDATE tbl_Pozar2Vozila SET Broj=1, BrojIsfrluvanja=12 WHERE P2ID={pid} AND VoziloSifra=7",
            f"UPDATE tbl_Pozar2Steta SET Drzavni_ha=12.5, Privatni_ha=3, Zaguba_000den=850 WHERE P2ID={pid} AND KategorijaSifra=1",
            f"UPDATE tbl_Pozar2Steta SET Privatni_ha=2, Zaguba_000den=120 WHERE P2ID={pid} AND KategorijaSifra=2",
            f"UPDATE tbl_Pozar2Zemjodelski SET Priv_Pov=2, Priv_Kol=5 WHERE P2ID={pid} AND KulturaSifra=1",
            f"UPDATE tbl_Pozar2Oddel SET Oddel='45', Pododdel='a', Zagrozenost=2 WHERE P2ID={pid} AND KolonaSifra=1",
            f"UPDATE tbl_Pozar2Suma SET RedSifra=1, G1_Drz=8, G2_Drz=4.5 WHERE P2ID={pid} AND MerkaSifra=1 AND StarostSifra=2",
            f"UPDATE tbl_Pozar2Suma SET G1_Drz=320 WHERE P2ID={pid} AND MerkaSifra=2 AND StarostSifra=2"]:
    db.Execute(sql, 128)
ok(True, "grid values written")

# --- validation rules
rejected(f"UPDATE tbl_Pozar2Vozila SET BrojIsfrluvanja=2 WHERE P2ID={pid} AND VoziloSifra=4", "sorties on a tractor")
rejected(f"UPDATE tbl_Pozar2Gasnaci SET BrojLugje=-1 WHERE P2ID={pid} AND GrupaSifra=1", "negative people")
rejected(f"UPDATE tbl_Pozar2 SET NadmorskaDo=500 WHERE P2ID={pid}", "altitude to < from")
rejected(f"UPDATE tbl_Pozar2 SET VremeLikvidiranje=#2026-08-14 15:00# WHERE P2ID={pid}", "extinguished before localised")
rejected(f"UPDATE tbl_Pozar2 SET RelativnaVlaznost=120 WHERE P2ID={pid}", "humidity 120%")
rejected(f"UPDATE tbl_Pozar2 SET NamenaSumaSifra=11 WHERE P2ID={pid}", "forest purpose 11 (1-10)")
rejected(f"UPDATE tbl_Pozar2 SET TipPozarSifra=9 WHERE P2ID={pid}", "fire type not in code list")
rejected("INSERT INTO tbl_Pozar2 (RedenBroj, Godina) VALUES ('1', 2026)", "duplicate sheet no. 1/2026")
rejected(f"INSERT INTO tbl_Pozar2Gasnaci (P2ID, GrupaSifra) VALUES ({pid}, 3)", "duplicate grid row")
rejected("INSERT INTO tbl_Dokument (ImeDatoteka, PatekaDatoteka) VALUES ('x.jpg','x')", "document without a sheet")
p1 = scalar("SELECT Max(PozarID) FROM tbl_Pozar")
if p1 is None:
    db.Execute("INSERT INTO tbl_Pozar (RedenBroj, Godina) VALUES ('1', 2026)", 128); p1 = scalar("SELECT Max(PozarID) FROM tbl_Pozar")
rejected(f"INSERT INTO tbl_Dokument (PozarID, P2ID, ImeDatoteka, PatekaDatoteka) VALUES ({p1}, {pid}, 'x.jpg','x')", "document on P-1 AND P-2")
db.Execute(f"INSERT INTO tbl_Dokument (P2ID, TipDokumentSifra, ImeDatoteka, PatekaDatoteka, VnesenOd) VALUES "
           f"({pid}, 6, 'p2.jpg', '\\\\PC-NAME\\TPPE\\Dokumenti\\P2\\2026\\1\\p2.jpg', 'test')", 128)
ok(True, "P-2 document accepted")
ok(scalar("SELECT Count(*) FROM tbl_Pozar2 WHERE RedenBroj='1' AND Godina=2026") == 1, "next no. logic: Max(Val(RedenBroj))+1 = "
   + str(int(scalar("SELECT Max(Val(RedenBroj)) FROM tbl_Pozar2 WHERE Godina=2026")) + 1))

# --- every P-2 query
for i in range(db.QueryDefs.Count):
    q = db.QueryDefs(i)
    if not q.Name.startswith("qry_P2"): continue
    r = q.OpenRecordset(); rows = []
    while not r.EOF:
        rows.append([r.Fields(j).Value for j in range(r.Fields.Count)]); r.MoveNext()
    cols = [r.Fields(j).Name for j in range(r.Fields.Count)]; r.Close()
    nz = [x for x in rows if any(v not in (None, 0) for v in x[2:])]
    print(f"  {q.Name}: rows={len(rows)} cols={cols}")
    for x in nz[:3]: print("     ", x)
pr = db.OpenRecordset("SELECT * FROM qry_P2_Pregled"); vals = {pr.Fields(j).Name: pr.Fields(j).Value for j in range(pr.Fields.Count)}; pr.Close()
ok(vals["Опожарено (ha)"] == 17.5 and vals["Загуби (x1000 ден)"] == 970, f"overview totals ha=17.5 loss=970 -> {vals['Опожарено (ha)']}, {vals['Загуби (x1000 ден)']}")
ok(vals["Одзив (мин)"] == 22, f"response 13:25->13:47 = 22 min -> {vals['Одзив (мин)']}")
ok(vals["Траење (часови)"] == 6.0, f"duration 13:10->19:10 = 6.0 h -> {vals['Траење (часови)']}")
ok(scalar("SELECT [Број] FROM qry_P2_Stat_Angazman WHERE [Дел]='7.2 Возила' AND [Шифра]=7") == 1 and
   scalar("SELECT [Исфрлувања] FROM qry_P2_Stat_Angazman WHERE [Дел]='7.2 Возила' AND [Шифра]=7") == 12, "helicopter 1 / 12 sorties")
ok(scalar("SELECT [Број пожари] FROM qry_P2_Stat_Pricini WHERE [Група]='4.2 Небрежност' AND [Шифра]=5") == 1, "cause 4.2-5 Отпушок counted")

# --- report SQL from modTPPE.bas (P2Sql), evaluated exactly as VBA builds it
bas = open(BAS, encoding="ascii").read()
body = bas[bas.index("Private Function P2Sql"):bas.index("End Function", bas.index("Private Function P2Sql"))]
for kind, chunk in re.findall(r'Case "(\w+)"\s*\n(.*?)(?=\n\s*Case "|\n\s*End Select)', body, re.S):
    expr = chunk.split("=", 1)[1].replace(" _\n", " ").replace("\r", "")
    parts = re.findall(r'"((?:[^"]|"")*)"|(\bid\b)', expr)
    sql = "".join(str(pid) if v else s.replace('""', '"') for s, v in parts)
    r = db.OpenRecordset(sql); n = 0
    while not r.EOF: n += 1; r.MoveNext()
    r.Close()
    ok(n > 0, f"report block '{kind}' SQL runs, rows={n}")

db.Execute(f"DELETE FROM tbl_Pozar2 WHERE P2ID={pid}", 128)
left = {t: scalar(f"SELECT Count(*) FROM {t} WHERE P2ID={pid}") for t in
        ("tbl_Pozar2Gasnaci", "tbl_Pozar2Vozila", "tbl_Pozar2Steta", "tbl_Pozar2Zemjodelski", "tbl_Pozar2Oddel", "tbl_Pozar2Suma", "tbl_Dokument")}
ok(sum(left.values()) == 0, f"cascade delete {left}")
r = db.OpenRecordset("SELECT Forma, Count(*) FROM sys_Polinja WHERE Forma LIKE '*2*' GROUP BY Forma")
while not r.EOF: print("  sys_Polinja", r.Fields(0).Value, r.Fields(1).Value); r.MoveNext()
r.Close()
db.Close()
shutil.rmtree(work, ignore_errors=True)
print("RESULT:", "ALL PASS" if not fails else f"{len(fails)} FAIL")
sys.exit(1 if fails else 0)
