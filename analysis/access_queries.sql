-- qry_PregledPozari
SELECT p.PozarID,p.Godina,p.RedenBroj,p.PozarNastanal,p.UlicaBroj,o.Naziv,g.Naziv,s.Naziv,pr.Naziv,c.Naziv,k.Naziv,p.MaterijalnaSteta_den,p.OpozarenaPovrsina_m2,IIf(p.PoginatiPozarnikari Is Null,0,p.PoginatiPozarnikari)+IIf(p.PoginatiOstanati Is Null,0,p.PoginatiOstanati),IIf(p.PovredeniPozarnikari Is Null,0,p.PovredeniPozarnikari)+IIf(p.PovredeniOstanati Is Null,0,p.PovredeniOstanati),DateDiff("n",p.PrijavaPrimena,p.DojdenoNaMesto),DateDiff("n",p.PrijavaPrimena,p.IntervencijaZavrsena) FROM [tbl_Pozar],[lkp_Opstina],[lkp_GradezenObjekt],[lkp_SoobrakjajnoSredstvo],[lkp_Predizvikan],[lkp_Pricina],[lkp_KlasaPozar] ORDER BY p.PozarNastanal

-- qry_Stat_PoGodinaMesec
SELECT Year(PozarNastanal),Month(PozarNastanal),Count(*),Sum(MaterijalnaSteta_den),Sum(OpozarenaPovrsina_m2),Sum(IIf(PoginatiPozarnikari Is Null,0,PoginatiPozarnikari)+IIf(PoginatiOstanati Is Null,0,PoginatiOstanati)),Sum(IIf(PovredeniPozarnikari Is Null,0,PovredeniPozarnikari)+IIf(PovredeniOstanati Is Null,0,PovredeniOstanati)) FROM [tbl_Pozar] WHERE PozarNastanal Is Not Null ORDER BY Year(PozarNastanal)

-- qry_Stat_PoOpstina
SELECT o.Naziv,Count(p.PozarID),Sum(p.MaterijalnaSteta_den),Round(Avg(DateDiff("n",p.PrijavaPrimena,p.DojdenoNaMesto)),1) FROM [tbl_Pozar],[lkp_Opstina] ORDER BY Count(p.PozarID)

-- qry_Stat_PoPricina
SELECT c.Sifra,c.Naziv,Count(p.PozarID),Sum(p.MaterijalnaSteta_den) FROM [lkp_Pricina],[tbl_Pozar] ORDER BY c.Sifra

-- qry_Stat_PoObjekt
SELECT g.Sifra,g.Naziv,Count(p.PozarID),Sum(p.MaterijalnaSteta_den) FROM [lkp_GradezenObjekt],[tbl_Pozar] ORDER BY g.Sifra

-- qry_Stat_Teskotii
SELECT t.Sifra,t.Naziv,Count(pt.PozarID) FROM [lkp_Teskotija],[tbl_PozarTeskotija] ORDER BY t.Sifra

-- qry_Stat_Ucesnici
SELECT u.Naziv,Sum(pu.BrojPPVozila),Sum(pu.BrojUcesnici),Sum(pu.BrojRabotniCasovi) FROM [lkp_TipUcesnik],[tbl_PozarUcesnik] ORDER BY u.Sifra

-- qry_Stat_PotrosenoSredstva
SELECT Year(PozarNastanal),Sum(Voda_l),Sum(Penilo_l),Sum(Prasok_kg),Sum(CO2_kg),Sum(MlazoviVoda),Sum(MlazoviPena) FROM [tbl_Pozar] WHERE PozarNastanal Is Not Null ORDER BY Year(PozarNastanal)

-- qry_ListoviBezDokument
SELECT p.PozarID,p.Godina,p.RedenBroj,p.PozarNastanal,p.UlicaBroj FROM [tbl_Pozar] WHERE NOT EXISTS (SELECT 1 FROM tbl_Dokument d WHERE d.PozarID=p.PozarID) ORDER BY p.Godina

-- qry_P2_Pregled
SELECT p.P2ID,p.Godina,p.RedenBroj,p.VremeNastanuvanje,o.Naziv,p.NaselenoMestoIme,p.PobliskaLokacija,t.Naziv,op.Naziv,st.Ha,st.Zaguba,p.Poginati,p.Povredeni,DateDiff("n",p.VremePrijavuvanje,p.VremePristignuvanje),Round(DateDiff("n",p.VremeNastanuvanje,p.VremeLikvidiranje)/60,1) FROM [tbl_Pozar2],[lkp_Opstina],[lkp_P2_TipPozar],[lkp_P2_Opasnost],[] ORDER BY p.Godina

-- qry_P2_ListoviBezDokument
SELECT p.P2ID,p.Godina,p.RedenBroj,p.VremeNastanuvanje,p.PobliskaLokacija FROM [tbl_Pozar2] WHERE NOT EXISTS (SELECT 1 FROM tbl_Dokument d WHERE d.P2ID=p.P2ID) ORDER BY p.Godina

-- qry_P2_Stat_PoGodinaMesec
SELECT Year(p.VremeNastanuvanje),Month(p.VremeNastanuvanje),Count(*),Sum(st.Ha),Sum(st.Zaguba),Sum(p.Poginati),Sum(p.Povredeni) FROM [tbl_Pozar2],[] WHERE p.VremeNastanuvanje Is Not Null ORDER BY Year(p.VremeNastanuvanje)

-- qry_P2_Stat_PoOpstina
SELECT o.Naziv,Count(p.P2ID),Sum(st.Ha),Sum(st.Zaguba),Round(Avg(DateDiff("n",p.VremePrijavuvanje,p.VremePristignuvanje)),1) FROM [tbl_Pozar2],[lkp_Opstina],[] ORDER BY Count(p.P2ID)

-- qry_P2_Stat_Pricini
SELECT  FROM [],[] ORDER BY 1

-- qry_P2_Stat_PoTip
SELECT t.Sifra,t.Naziv,Count(p.P2ID),Sum(st.Ha),Sum(st.Zaguba) FROM [lkp_P2_TipPozar],[tbl_Pozar2],[] ORDER BY t.Sifra

-- qry_P2_Stat_Steta
SELECT p.Godina,l.Naziv,Sum(s.Drzavni_ha),Sum(s.Privatni_ha),Sum(s.Drugi_ha),Sum(s.Zaguba_000den) FROM [tbl_Pozar2Steta],[tbl_Pozar2],[lkp_P2_KategorijaSteta] ORDER BY p.Godina

-- qry_P2_Stat_Zemjodelski
SELECT p.Godina,l.Naziv,Sum(z.Drz_Pov),Sum(z.Drz_Kol),Sum(z.Priv_Pov),Sum(z.Priv_Kol),Sum(z.Drug_Pov),Sum(z.Drug_Kol) FROM [tbl_Pozar2Zemjodelski],[tbl_Pozar2],[lkp_P2_Kultura] ORDER BY p.Godina

-- qry_P2_Stat_Sumi
SELECT p.Godina,m.Naziv,a.Naziv,Sum(s.G1_Drz),Sum(s.G1_Priv),Sum(s.G2_Drz),Sum(s.G2_Priv),Sum(s.G3_Drz),Sum(s.G3_Priv) FROM [tbl_Pozar2Suma],[tbl_Pozar2],[lkp_P2_Merka],[lkp_P2_Starost] ORDER BY p.Godina

-- qry_P2_Stat_Angazman
SELECT  FROM [],[] ORDER BY 1

