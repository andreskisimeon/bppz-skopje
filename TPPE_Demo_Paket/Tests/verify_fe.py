# -*- coding: utf-8 -*-
import sys, datetime as dt, os, shutil
sys.stdout.reconfigure(encoding="utf-8")
import win32com.client as w
BE, FE = sys.argv[1], sys.argv[2]
work = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vtest"); shutil.rmtree(work, ignore_errors=True); os.makedirs(work)
be2, fe2 = os.path.join(work, "be.accdb"), os.path.join(work, "fe.accdb")
shutil.copy(BE, be2); shutil.copy(FE, fe2)
eng = w.Dispatch("DAO.DBEngine.120")
db = eng.OpenDatabase(fe2)
# relink to the copy (same as RelinkTo in VBA)
n = 0
for i in range(db.TableDefs.Count):
    td = db.TableDefs(i)
    if td.Connect.startswith(";DATABASE="):
        td.Connect = ";DATABASE=" + be2; td.RefreshLink(); n += 1
print("relinked", n, "tables; local:", [db.TableDefs(i).Name for i in range(db.TableDefs.Count) if db.TableDefs(i).Name.startswith("sys_")])
rs = db.OpenRecordset("tbl_Pozar", 2)
rs.AddNew()
for k, v in dict(RedenBroj="1", Godina=2026, UlicaBroj="ул. Тест 1", OpstinaSifra=8, PricinaSifra=10, GradezenObjektSifra=1,
                 PozarNastanal=dt.datetime(2026, 11, 10, 9, 40), PrijavaPrimena=dt.datetime(2026, 11, 10, 9, 45),
                 DojdenoNaMesto=dt.datetime(2026, 11, 10, 9, 53), IntervencijaZavrsena=dt.datetime(2026, 11, 10, 11, 0),
                 MaterijalnaSteta_den=150000).items():
    rs.Fields(k).Value = v
rs.Update(); rs.Bookmark = rs.LastModified; pid = rs.Fields("PozarID").Value; rs.Close()
db.Execute(f"INSERT INTO tbl_PozarUcesnik (PozarID, TipUcesnikSifra) SELECT {pid}, Sifra FROM lkp_TipUcesnik", 128)
db.Execute(f"UPDATE tbl_PozarUcesnik SET BrojPPVozila=2, BrojUcesnici=8, BrojRabotniCasovi=10 WHERE PozarID={pid} AND TipUcesnikSifra=1", 128)
db.Execute(f"INSERT INTO tbl_PozarTeskotija (PozarID,TeskotijaSifra) VALUES ({pid},3)", 128)
db.Execute(f"INSERT INTO tbl_Dokument (PozarID, ImeDatoteka, PatekaDatoteka, VnesenOd) VALUES ({pid}, 'scan.jpg', '\\\\SERVER\\TPPE\\Dokumenti\\2026\\1\\scan.jpg', 'test')", 128)
r = db.OpenRecordset("SELECT TipDokumentSifra, VnesenoNa FROM tbl_Dokument"); print("doc defaults:", r.Fields(0).Value, r.Fields(1).Value); r.Close()
r = db.OpenRecordset("SELECT Vrednost FROM tbl_Postavki WHERE Kluc='DokumentiRoot'"); print("setting row present:", not r.EOF); r.Close()
for i in range(db.QueryDefs.Count):
    q = db.QueryDefs(i)
    if q.Name.startswith("~"): continue
    r = q.OpenRecordset(); cnt = 0; first = None
    while not r.EOF:
        if first is None: first = [r.Fields(j).Value for j in range(min(6, r.Fields.Count))]
        cnt += 1; r.MoveNext()
    cols = [r.Fields(j).Name for j in range(min(4, r.Fields.Count))]
    print(f"{q.Name}: rows={cnt} cols={cols} first={first}"); r.Close()
r = db.OpenRecordset("SELECT Forma, Count(*) AS n FROM sys_Polinja GROUP BY Forma"); 
while not r.EOF: print("sys_Polinja", r.Fields(0).Value, r.Fields(1).Value); r.MoveNext()
r.Close()
r = db.OpenRecordset("SELECT Count(*) FROM sys_Tekst"); print("sys_Tekst rows", r.Fields(0).Value); r.Close()
try:
    db.Execute(f"DELETE FROM lkp_Pricina WHERE Sifra=10", 128); print("FAIL: lookup in use deleted")
except Exception: print("rejected OK: delete lookup in use")
db.Execute(f"DELETE FROM tbl_Pozar WHERE PozarID={pid}", 128)
for t in ("tbl_PozarUcesnik", "tbl_PozarTeskotija", "tbl_Dokument"):
    r = db.OpenRecordset(f"SELECT Count(*) FROM {t}"); print(t, "after cascade:", r.Fields(0).Value); r.Close()
db.Close()
shutil.rmtree(work, ignore_errors=True)
