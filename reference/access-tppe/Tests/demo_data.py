# -*- coding: utf-8 -*-
# Fills a COPY of TPPE_Pozari_Data.accdb with demo sheets (3x P-1, 3x P-2) marked "DEMO" in Napomena.
# usage: python -I demo_data.py <data.accdb>
# Times are written as Jet #literals# (pywin32 shifts naive datetimes by the UTC offset).
import sys
sys.stdout.reconfigure(encoding="utf-8")
import win32com.client as w
db = w.Dispatch("DAO.DBEngine.120").OpenDatabase(sys.argv[1])
X = lambda sql: db.Execute(sql, 128)
def one(sql):
    r = db.OpenRecordset(sql); v = r.Fields(0).Value; r.Close(); return v
def codes(t):
    r = db.OpenRecordset(f"SELECT Sifra FROM {t} ORDER BY Sifra"); out = []
    while not r.EOF: out.append(r.Fields(0).Value); r.MoveNext()
    r.Close(); return out
assert one("SELECT Count(*) FROM tbl_Pozar") == 0 and one("SELECT Count(*) FROM tbl_Pozar2") == 0, "data file is not empty"
pr, go, tu = codes("lkp_Pricina"), codes("lkp_GradezenObjekt"), codes("lkp_TipUcesnik")

P1 = [  # no, municipality, address, cause idx, start, call, arrive, localised, extinguished, finished, damage, area
    ("1", 8,  "ул. Партизанска 12", 0, "2026-01-14 21:05", "2026-01-14 21:12", "2026-01-14 21:20", "2026-01-14 21:40", "2026-01-14 22:10", "2026-01-14 22:45", 85000, 30),
    ("2", 1,  "бул. Илинден 40",    1, "2026-03-02 08:30", "2026-03-02 08:34", "2026-03-02 08:41", "2026-03-02 09:05", "2026-03-02 09:30", "2026-03-02 10:00", 420000, 120),
    ("3", 15, "ул. Скупи бб",       2, "2026-07-19 14:50", "2026-07-19 14:55", "2026-07-19 15:09", "2026-07-19 15:30", "2026-07-19 16:20", "2026-07-19 17:00", 1250000, 540),
]
for no, op, adr, pi, t0, t1, t2, t3, t4, t5, dmg, m2 in P1:
    X(f"INSERT INTO tbl_Pozar (RedenBroj, Godina, UlicaBroj, OpstinaSifra, PricinaSifra, GradezenObjektSifra, MaterijalnaSteta_den, "
      f"OpozarenaPovrsina_m2, Voda_l, KomandirNaCeta, Komandant, VnesenOd, Napomena) VALUES ('{no}', 2026, '{adr}', {op}, {pr[pi % len(pr)]}, "
      f"{go[0]}, {dmg}, {m2}, {m2 * 40}, 'Петар Петровски', 'Марко Марковски', 'demo', 'DEMO запис')")
    pid = one("SELECT Max(PozarID) FROM tbl_Pozar")
    X(f"UPDATE tbl_Pozar SET PozarNastanal=#{t0}#, PrijavaPrimena=#{t1}#, DojdenoNaMesto=#{t2}#, PozarLokaliziran=#{t3}#, "
      f"PozarLikvidiran=#{t4}#, IntervencijaZavrsena=#{t5}#, DatumNaListot=#{t0[:10]}# WHERE PozarID={pid}")
    X(f"INSERT INTO tbl_PozarUcesnik (PozarID, TipUcesnikSifra) SELECT {pid}, Sifra FROM lkp_TipUcesnik")
    X(f"UPDATE tbl_PozarUcesnik SET BrojPPVozila={1 + int(no)}, BrojUcesnici={4 * int(no) + 2}, BrojRabotniCasovi={6 * int(no)} "
      f"WHERE PozarID={pid} AND TipUcesnikSifra={tu[0]}")

P2 = [  # no, municipality, place, location, type, cause field, cause code, danger, times(6), ha state, ha private, loss, heli sorties
    ("1", 8,  "Водно",     "над Средно Водно",       2, "NebreznostSifra", 5, 4, ("2026-08-14 13:10", "2026-08-14 13:20", "2026-08-14 13:25", "2026-08-14 13:47", "2026-08-14 16:00", "2026-08-14 19:10"), 12.5, 3, 850, 12),
    ("2", 13, "Сопиште",   "Јасен, пристапен пат",   3, "PrirodnoSifra",   1, 5, ("2026-08-02 11:00", "2026-08-02 11:40", "2026-08-02 11:45", "2026-08-02 12:30", "2026-08-03 09:00", "2026-08-04 18:00"), 140, 22, 9600, 30),
    ("3", 17, "Батинци",   "ниви покрај Маркова Река", 2, "NebreznostSifra", 2, 3, ("2026-07-05 16:20", "2026-07-05 16:25", "2026-07-05 16:28", "2026-07-05 16:45", "2026-07-05 17:30", "2026-07-05 18:15"), 0, 6, 310, 0),
]
for no, op, mesto, lok, tip, cf, cc, opas, tt, hd, hp, loss, sort in P2:
    X(f"INSERT INTO tbl_Pozar2 (RedenBroj, Godina, OpstinaSifra, NaselenoMestoIme, PobliskaLokacija, TipPozarSifra, {cf}, OpasnostSifra, "
      f"OtkrilSifra, BlizinaSifra, MaxTemperatura, RelativnaVlaznost, VeterBrzina, KomandirNaCeta, Komandant, VnesenOd, Napomena) VALUES "
      f"('{no}', 2026, {op}, '{mesto}', '{lok}', {tip}, {cc}, {opas}, 2, 2, 36, 20, 25, 'Петар Петровски', 'Марко Марковски', 'demo', 'DEMO запис')")
    pid = one("SELECT Max(P2ID) FROM tbl_Pozar2")
    X(f"UPDATE tbl_Pozar2 SET VremeNastanuvanje=#{tt[0]}#, VremeOtkrivanje=#{tt[1]}#, VremePrijavuvanje=#{tt[2]}#, VremePristignuvanje=#{tt[3]}#, "
      f"VremeLokaliziranje=#{tt[4]}#, VremeLikvidiranje=#{tt[5]}#, DatumNaListot=#{tt[0][:10]}# WHERE P2ID={pid}")
    # same pre-fill as VBA P2KreirajRedovi
    for t, k, l in [("tbl_Pozar2Gasnaci", "GrupaSifra", "lkp_P2_Gasnaci"), ("tbl_Pozar2Vozila", "VoziloSifra", "lkp_P2_Vozilo"),
                    ("tbl_Pozar2Steta", "KategorijaSifra", "lkp_P2_KategorijaSteta"), ("tbl_Pozar2Zemjodelski", "KulturaSifra", "lkp_P2_Kultura"),
                    ("tbl_Pozar2Oddel", "KolonaSifra", "lkp_P2_OddelKolona")]:
        X(f"INSERT INTO {t} (P2ID, {k}) SELECT {pid}, Sifra FROM {l}")
    X(f"INSERT INTO tbl_Pozar2Suma (P2ID, MerkaSifra, StarostSifra) SELECT {pid}, m.Sifra, s.Sifra FROM lkp_P2_Merka AS m, lkp_P2_Starost AS s")
    X(f"UPDATE tbl_Pozar2Gasnaci SET BrojLugje={8 * int(no) + 6} WHERE P2ID={pid} AND GrupaSifra=3")
    X(f"UPDATE tbl_Pozar2Vozila SET Broj={2 + int(no)} WHERE P2ID={pid} AND VoziloSifra=1")
    if sort:
        X(f"UPDATE tbl_Pozar2Vozila SET Broj=1, BrojIsfrluvanja={sort} WHERE P2ID={pid} AND VoziloSifra=7")
    if hd or hp:
        cat = 1 if hd else 2
        X(f"UPDATE tbl_Pozar2Steta SET Drzavni_ha={hd}, Privatni_ha={hp}, Zaguba_000den={loss} WHERE P2ID={pid} AND KategorijaSifra={cat}")
    if not hd:
        X(f"UPDATE tbl_Pozar2Zemjodelski SET Priv_Pov={hp}, Priv_Kol={hp * 3} WHERE P2ID={pid} AND KulturaSifra=1")
    else:
        X(f"UPDATE tbl_Pozar2Suma SET G1_Drz={hd * 0.6}, G2_Drz={hd * 0.4} WHERE P2ID={pid} AND MerkaSifra=1 AND StarostSifra=2")
        X(f"UPDATE tbl_Pozar2Suma SET G1_Drz={hd * 25} WHERE P2ID={pid} AND MerkaSifra=2 AND StarostSifra=2")
        X(f"UPDATE tbl_Pozar2Oddel SET Oddel='{40 + int(no)}', Pododdel='a', Zagrozenost=2 WHERE P2ID={pid} AND KolonaSifra=1")
print("demo sheets: P-1", one("SELECT Count(*) FROM tbl_Pozar"), "| P-2", one("SELECT Count(*) FROM tbl_Pozar2"),
      "| P-2 grid rows", one("SELECT Count(*) FROM tbl_Pozar2Suma") + one("SELECT Count(*) FROM tbl_Pozar2Steta"))
db.Close()
