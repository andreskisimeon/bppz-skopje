-- ----------------------------------------------------------
-- MDB Tools - A library for reading MS Access database files
-- Copyright (C) 2000-2011 Brian Bruns and others.
-- Files in libmdb are licensed under LGPL and the utilities under
-- the GPL, see COPYING.LIB and COPYING files respectively.
-- Check out http://mdbtools.sourceforge.net
-- ----------------------------------------------------------

SET client_encoding = 'UTF-8';

CREATE TABLE IF NOT EXISTS "lkp_opstina"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_opstina" IS 'Шифрарник: Општина';

-- CREATE INDEXES ...
ALTER TABLE "lkp_opstina" ADD CONSTRAINT "lkp_opstina_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_sopstvenost"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_sopstvenost" IS 'Шифрарник: 3. Сопственост';

-- CREATE INDEXES ...
ALTER TABLE "lkp_sopstvenost" ADD CONSTRAINT "lkp_sopstvenost_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_osiguranost"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_osiguranost" IS 'Шифрарник: 3. Осигуреност';

-- CREATE INDEXES ...
ALTER TABLE "lkp_osiguranost" ADD CONSTRAINT "lkp_osiguranost_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_gradezenobjekt"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_gradezenobjekt" IS 'Шифрарник: 4.Iа Градежни објекти';

-- CREATE INDEXES ...
ALTER TABLE "lkp_gradezenobjekt" ADD CONSTRAINT "lkp_gradezenobjekt_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_polozbaprostorii"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_polozbaprostorii" IS 'Шифрарник: 4.Iб Положба на просториите';

-- CREATE INDEXES ...
ALTER TABLE "lkp_polozbaprostorii" ADD CONSTRAINT "lkp_polozbaprostorii_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_stepenostetuvanje"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_stepenostetuvanje" IS 'Шифрарник: 4.Iв Степен на оштетување';

-- CREATE INDEXES ...
ALTER TABLE "lkp_stepenostetuvanje" ADD CONSTRAINT "lkp_stepenostetuvanje_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_soobrakjajnosredstvo"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_soobrakjajnosredstvo" IS 'Шифрарник: 4.II Сообраќајно средство';

-- CREATE INDEXES ...
ALTER TABLE "lkp_soobrakjajnosredstvo" ADD CONSTRAINT "lkp_soobrakjajnosredstvo_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_ostanato"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_ostanato" IS 'Шифрарник: 4.III Останато';

-- CREATE INDEXES ...
ALTER TABLE "lkp_ostanato" ADD CONSTRAINT "lkp_ostanato_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_predizvikan"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_predizvikan" IS 'Шифрарник: 5. Пожарот е предизвикан';

-- CREATE INDEXES ...
ALTER TABLE "lkp_predizvikan" ADD CONSTRAINT "lkp_predizvikan_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_pricina"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_pricina" IS 'Шифрарник: 6. Причина за пожарот';

-- CREATE INDEXES ...
ALTER TABLE "lkp_pricina" ADD CONSTRAINT "lkp_pricina_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_dane"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_dane" IS 'Шифрарник: Да / Не';

-- CREATE INDEXES ...
ALTER TABLE "lkp_dane" ADD CONSTRAINT "lkp_dane_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_otkrien"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_otkrien" IS 'Шифрарник: 8. Пожарот е откриен';

-- CREATE INDEXES ...
ALTER TABLE "lkp_otkrien" ADD CONSTRAINT "lkp_otkrien_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_izvestena"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_izvestena" IS 'Шифрарник: 9. ТПП е известена';

-- CREATE INDEXES ...
ALTER TABLE "lkp_izvestena" ADD CONSTRAINT "lkp_izvestena_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_klasapozar"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_klasapozar" IS 'Шифрарник: 10. Класа на пожар';

-- CREATE INDEXES ...
ALTER TABLE "lkp_klasapozar" ADD CONSTRAINT "lkp_klasapozar_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_taktickizafat"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_taktickizafat" IS 'Шифрарник: 10.I Тактички зафати';

-- CREATE INDEXES ...
ALTER TABLE "lkp_taktickizafat" ADD CONSTRAINT "lkp_taktickizafat_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_nivogasnenje"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_nivogasnenje" IS 'Шифрарник: 10.II Ниво на гаснење';

-- CREATE INDEXES ...
ALTER TABLE "lkp_nivogasnenje" ADD CONSTRAINT "lkp_nivogasnenje_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_brojstrani"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_brojstrani" IS 'Шифрарник: 10.IV Од колку страни е гаснет';

-- CREATE INDEXES ...
ALTER TABLE "lkp_brojstrani" ADD CONSTRAINT "lkp_brojstrani_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_teskotija"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_teskotija" IS 'Шифрарник: 10.VII Тешкотии при интервенцијата';

-- CREATE INDEXES ...
ALTER TABLE "lkp_teskotija" ADD CONSTRAINT "lkp_teskotija_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_tipucesnik"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_tipucesnik" IS 'Шифрарник: 11. Учесници';

-- CREATE INDEXES ...
ALTER TABLE "lkp_tipucesnik" ADD CONSTRAINT "lkp_tipucesnik_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_neucestvuvala"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_neucestvuvala" IS 'Шифрарник: 14. ТППЕ не учествувала';

-- CREATE INDEXES ...
ALTER TABLE "lkp_neucestvuvala" ADD CONSTRAINT "lkp_neucestvuvala_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_podneseniprijavi"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_podneseniprijavi" IS 'Шифрарник: 15. Поднесени пријави';

-- CREATE INDEXES ...
ALTER TABLE "lkp_podneseniprijavi" ADD CONSTRAINT "lkp_podneseniprijavi_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_tipdokument"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_tipdokument" IS 'Шифрарник: Тип на документ';

-- CREATE INDEXES ...
ALTER TABLE "lkp_tipdokument" ADD CONSTRAINT "lkp_tipdokument_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "tbl_pozar"
 (
	"pozarid"			SERIAL, 
	"redenbroj"			VARCHAR (20) NOT NULL, 
	"godina"			INTEGER NOT NULL, 
	"ulicabroj"			VARCHAR (255), 
	"opstinasifra"			INTEGER, 
	"oddalecenostkm"			DOUBLE PRECISION, 
	"ostetenime"			VARCHAR (255), 
	"grankadejnostsifra"			VARCHAR (10), 
	"grankadejnostopis"			VARCHAR (255), 
	"sopstvenostsifra"			INTEGER, 
	"osiguranostsifra"			INTEGER, 
	"gradezenobjektsifra"			INTEGER, 
	"polozbasifra"			INTEGER, 
	"stepenostetuvanjesifra"			INTEGER, 
	"soobrakjajnosredstvosifra"			INTEGER, 
	"ostanatosifra"			INTEGER, 
	"ostanatokolicina"			DOUBLE PRECISION, 
	"ostanatoopis"			VARCHAR (255), 
	"predizvikansifra"			INTEGER, 
	"pricinasifra"			INTEGER, 
	"pozarnastanal"			TIMESTAMP WITHOUT TIME ZONE, 
	"vorabotnovremesifra"			INTEGER, 
	"prijavaprimena"			TIMESTAMP WITHOUT TIME ZONE, 
	"dojdenonamesto"			TIMESTAMP WITHOUT TIME ZONE, 
	"pozarlokaliziran"			TIMESTAMP WITHOUT TIME ZONE, 
	"pozarlikvidiran"			TIMESTAMP WITHOUT TIME ZONE, 
	"intervencijazavrsena"			TIMESTAMP WITHOUT TIME ZONE, 
	"otkriensifra"			INTEGER, 
	"izvestenasifra"			INTEGER, 
	"povrsinapreddoagjanje_m2"			DOUBLE PRECISION, 
	"klasasifra"			INTEGER, 
	"taktickizafatsifra"			INTEGER, 
	"nivogasnenjesifra"			INTEGER, 
	"mlazovivoda"			INTEGER, 
	"mlazovipena"			INTEGER, 
	"brojstranisifra"			INTEGER, 
	"sirenjevosektorsifra"			INTEGER, 
	"sirenjevosektor_m2"			DOUBLE PRECISION, 
	"prosirennovsektorsifra"			INTEGER, 
	"prosirennovsektor_m2"			DOUBLE PRECISION, 
	"materijalnasteta_den"			NUMERIC(15,2), 
	"poginatipozarnikari"			INTEGER, 
	"poginatiostanati"			INTEGER, 
	"povredenipozarnikari"			INTEGER, 
	"povredeniostanati"			INTEGER, 
	"opozarenapovrsina_m2"			DOUBLE PRECISION, 
	"voda_l"			DOUBLE PRECISION, 
	"penilo_l"			DOUBLE PRECISION, 
	"prasok_kg"			DOUBLE PRECISION, 
	"co2_kg"			DOUBLE PRECISION, 
	"ostetenaoprema"			TEXT, 
	"tppeneucestvuvalasifra"			INTEGER, 
	"podneseniprijavisifra"			INTEGER, 
	"datumnalistot"			TIMESTAMP WITHOUT TIME ZONE, 
	"komandirnaceta"			VARCHAR (120), 
	"komandant"			VARCHAR (120), 
	"napomena"			TEXT, 
	"vnesenod"			VARCHAR (80), 
	"vnesenona"			TIMESTAMP WITHOUT TIME ZONE
);
COMMENT ON TABLE "tbl_pozar" IS 'Статистички лист за пожар П-1 (за објекти) - еден запис = еден лист';

-- CREATE INDEXES ...
CREATE INDEX "tbl_pozar_ix_opstinasifra_idx" ON "tbl_pozar" ("opstinasifra");
CREATE INDEX "tbl_pozar_ix_pozarnastanal_idx" ON "tbl_pozar" ("pozarnastanal");
CREATE INDEX "tbl_pozar_ix_pricinasifra_idx" ON "tbl_pozar" ("pricinasifra");
ALTER TABLE "tbl_pozar" ADD CONSTRAINT "tbl_pozar_pkey" PRIMARY KEY ("pozarid");
CREATE UNIQUE INDEX "tbl_pozar_ux_godinaredenbroj_idx" ON "tbl_pozar" ("godina", "redenbroj");

CREATE TABLE IF NOT EXISTS "tbl_pozarteskotija"
 (
	"pozarid"			INTEGER, 
	"teskotijasifra"			INTEGER
);
COMMENT ON TABLE "tbl_pozarteskotija" IS '10.VII Тешкотии при интервенцијата (повеќе по лист)';

-- CREATE INDEXES ...
ALTER TABLE "tbl_pozarteskotija" ADD CONSTRAINT "tbl_pozarteskotija_pkey" PRIMARY KEY ("pozarid", "teskotijasifra");

CREATE TABLE IF NOT EXISTS "tbl_pozarucesnik"
 (
	"pozarid"			INTEGER, 
	"tipucesniksifra"			INTEGER, 
	"brojppvozila"			INTEGER, 
	"brojucesnici"			INTEGER, 
	"brojrabotnicasovi"			DOUBLE PRECISION
);
COMMENT ON TABLE "tbl_pozarucesnik" IS '11. Учесници во интервенцијата';

-- CREATE INDEXES ...
ALTER TABLE "tbl_pozarucesnik" ADD CONSTRAINT "tbl_pozarucesnik_pkey" PRIMARY KEY ("pozarid", "tipucesniksifra");

CREATE TABLE IF NOT EXISTS "tbl_dokument"
 (
	"dokumentid"			SERIAL, 
	"pozarid"			INTEGER, 
	"p2id"			INTEGER, 
	"tipdokumentsifra"			INTEGER, 
	"opis"			VARCHAR (255), 
	"imedatoteka"			VARCHAR (255), 
	"patekadatoteka"			TEXT NOT NULL, 
	"vnesenod"			VARCHAR (80), 
	"vnesenona"			TIMESTAMP WITHOUT TIME ZONE
);
COMMENT ON TABLE "tbl_dokument" IS 'Датотеки поврзани со лист П-1 или П-2 (скенови, фотографии, записници). Датотеката е во мрежна папка, тука е патеката.';

-- CREATE INDEXES ...
CREATE INDEX "tbl_dokument_ix_p2id_idx" ON "tbl_dokument" ("p2id");
CREATE INDEX "tbl_dokument_ix_pozarid_idx" ON "tbl_dokument" ("pozarid");
ALTER TABLE "tbl_dokument" ADD CONSTRAINT "tbl_dokument_pkey" PRIMARY KEY ("dokumentid");

CREATE TABLE IF NOT EXISTS "tbl_postavki"
 (
	"kluc"			VARCHAR (50), 
	"vrednost"			VARCHAR (255), 
	"opis"			VARCHAR (255)
);
COMMENT ON TABLE "tbl_postavki" IS 'Поставки на системот';

-- CREATE INDEXES ...
ALTER TABLE "tbl_postavki" ADD CONSTRAINT "tbl_postavki_pkey" PRIMARY KEY ("kluc");

CREATE TABLE IF NOT EXISTS "lkp_p2_otkril"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_p2_otkril" IS 'Шифрарник: П-2 3.1 Пожарот го открил';

-- CREATE INDEXES ...
ALTER TABLE "lkp_p2_otkril" ADD CONSTRAINT "lkp_p2_otkril_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_p2_blizina"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_p2_blizina" IS 'Шифрарник: П-2 3.2 Настанат во близина на';

-- CREATE INDEXES ...
ALTER TABLE "lkp_p2_blizina" ADD CONSTRAINT "lkp_p2_blizina_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_p2_prirodno"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_p2_prirodno" IS 'Шифрарник: П-2 4.1 Природно';

-- CREATE INDEXES ...
ALTER TABLE "lkp_p2_prirodno" ADD CONSTRAINT "lkp_p2_prirodno_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_p2_nebreznost"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_p2_nebreznost" IS 'Шифрарник: П-2 4.2 Небрежност';

-- CREATE INDEXES ...
ALTER TABLE "lkp_p2_nebreznost" ADD CONSTRAINT "lkp_p2_nebreznost_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_p2_drugipricini"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_p2_drugipricini" IS 'Шифрарник: П-2 4.3 Други причини';

-- CREATE INDEXES ...
ALTER TABLE "lkp_p2_drugipricini" ADD CONSTRAINT "lkp_p2_drugipricini_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_p2_povtoruvanje"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_p2_povtoruvanje" IS 'Шифрарник: П-2 4.4 Повторување';

-- CREATE INDEXES ...
ALTER TABLE "lkp_p2_povtoruvanje" ADD CONSTRAINT "lkp_p2_povtoruvanje_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_p2_pricinitel"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_p2_pricinitel" IS 'Шифрарник: П-2 4.7 Причинител';

-- CREATE INDEXES ...
ALTER TABLE "lkp_p2_pricinitel" ADD CONSTRAINT "lkp_p2_pricinitel_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_p2_den"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_p2_den" IS 'Шифрарник: П-2 4.8 Денот кога е настанат';

-- CREATE INDEXES ...
ALTER TABLE "lkp_p2_den" ADD CONSTRAINT "lkp_p2_den_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_p2_vegetacija"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_p2_vegetacija" IS 'Шифрарник: П-2 5.3 Класи на вегетациски горлив материјал';

-- CREATE INDEXES ...
ALTER TABLE "lkp_p2_vegetacija" ADD CONSTRAINT "lkp_p2_vegetacija_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_p2_opasnost"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_p2_opasnost" IS 'Шифрарник: П-2 5.5 Степен на опасност';

-- CREATE INDEXES ...
ALTER TABLE "lkp_p2_opasnost" ADD CONSTRAINT "lkp_p2_opasnost_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_p2_tippozar"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_p2_tippozar" IS 'Шифрарник: П-2 6. Тип на пожар';

-- CREATE INDEXES ...
ALTER TABLE "lkp_p2_tippozar" ADD CONSTRAINT "lkp_p2_tippozar_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_p2_gasnaci"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_p2_gasnaci" IS 'Шифрарник: П-2 7.1 Гасначи';

-- CREATE INDEXES ...
ALTER TABLE "lkp_p2_gasnaci" ADD CONSTRAINT "lkp_p2_gasnaci_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_p2_vozilo"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_p2_vozilo" IS 'Шифрарник: П-2 7.2 Сувоземни возила и воздухоплови';

-- CREATE INDEXES ...
ALTER TABLE "lkp_p2_vozilo" ADD CONSTRAINT "lkp_p2_vozilo_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_p2_direktna"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_p2_direktna" IS 'Шифрарник: П-2 8.1 Директна тактика';

-- CREATE INDEXES ...
ALTER TABLE "lkp_p2_direktna" ADD CONSTRAINT "lkp_p2_direktna_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_p2_indirektna"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_p2_indirektna" IS 'Шифрарник: П-2 8.2 Индиректна тактика';

-- CREATE INDEXES ...
ALTER TABLE "lkp_p2_indirektna" ADD CONSTRAINT "lkp_p2_indirektna_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_p2_retardanti"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_p2_retardanti" IS 'Шифрарник: П-2 8.3 Ретарданти';

-- CREATE INDEXES ...
ALTER TABLE "lkp_p2_retardanti" ADD CONSTRAINT "lkp_p2_retardanti_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_p2_kategorijasteta"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_p2_kategorijasteta" IS 'Шифрарник: П-2 9.3 Директна материјална штета';

-- CREATE INDEXES ...
ALTER TABLE "lkp_p2_kategorijasteta" ADD CONSTRAINT "lkp_p2_kategorijasteta_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_p2_kultura"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_p2_kultura" IS 'Шифрарник: П-2 10.1 Структура на опожарената површина';

-- CREATE INDEXES ...
ALTER TABLE "lkp_p2_kultura" ADD CONSTRAINT "lkp_p2_kultura_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_p2_oddelkolona"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_p2_oddelkolona" IS 'Шифрарник: П-2 10.2.3 Колона (оддел)';

-- CREATE INDEXES ...
ALTER TABLE "lkp_p2_oddelkolona" ADD CONSTRAINT "lkp_p2_oddelkolona_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_p2_merka"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_p2_merka" IS 'Шифрарник: П-2 10.2.4 Мерка';

-- CREATE INDEXES ...
ALTER TABLE "lkp_p2_merka" ADD CONSTRAINT "lkp_p2_merka_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "lkp_p2_starost"
 (
	"sifra"			INTEGER, 
	"naziv"			VARCHAR (120) NOT NULL
);
COMMENT ON TABLE "lkp_p2_starost" IS 'Шифрарник: П-2 10.2.4 Старост';

-- CREATE INDEXES ...
ALTER TABLE "lkp_p2_starost" ADD CONSTRAINT "lkp_p2_starost_pkey" PRIMARY KEY ("sifra");

CREATE TABLE IF NOT EXISTS "tbl_pozar2"
 (
	"p2id"			SERIAL, 
	"redenbroj"			VARCHAR (20) NOT NULL, 
	"godina"			INTEGER NOT NULL, 
	"opstinasifra"			INTEGER, 
	"naselenomestosifra"			INTEGER, 
	"naselenomestoime"			VARCHAR (120), 
	"pobliskalokacija"			VARCHAR (255), 
	"grankadejnostsifra"			VARCHAR (10), 
	"toposekcija"			VARCHAR (10), 
	"topokvadrant"			VARCHAR (10), 
	"korisnik"			VARCHAR (255), 
	"sopstvenik"			VARCHAR (255), 
	"vremenastanuvanje"			TIMESTAMP WITHOUT TIME ZONE, 
	"vremeotkrivanje"			TIMESTAMP WITHOUT TIME ZONE, 
	"vremeprijavuvanje"			TIMESTAMP WITHOUT TIME ZONE, 
	"vremepristignuvanje"			TIMESTAMP WITHOUT TIME ZONE, 
	"vremelokaliziranje"			TIMESTAMP WITHOUT TIME ZONE, 
	"vremelikvidiranje"			TIMESTAMP WITHOUT TIME ZONE, 
	"otkrilsifra"			INTEGER, 
	"blizinasifra"			INTEGER, 
	"prirodnosifra"			INTEGER, 
	"nebreznostsifra"			INTEGER, 
	"drugipricinisifra"			INTEGER, 
	"povtoruvanjesifra"			INTEGER, 
	"namerasifra"			INTEGER, 
	"neutvrdenosifra"			INTEGER, 
	"pricinitelsifra"			INTEGER, 
	"pricinitelime"			VARCHAR (255), 
	"densifra"			INTEGER, 
	"meteostanica"			VARCHAR (120), 
	"meteostanicasifra"			INTEGER, 
	"meteocas"			INTEGER, 
	"denoviodvrnezi"			INTEGER, 
	"maxtemperatura"			DOUBLE PRECISION, 
	"relativnavlaznost"			DOUBLE PRECISION, 
	"veterbrzina"			DOUBLE PRECISION, 
	"veterpravec"			INTEGER, 
	"ekspozicija"			INTEGER, 
	"naklon"			INTEGER, 
	"nadmorskaod"			INTEGER, 
	"nadmorskado"			INTEGER, 
	"vegetacijasifra"			INTEGER, 
	"verojatnostzapaluvanje"			DOUBLE PRECISION, 
	"opasnostsifra"			INTEGER, 
	"tippozarsifra"			INTEGER, 
	"direktnasifra"			INTEGER, 
	"indirektnasifra"			INTEGER, 
	"retardantisifra"			INTEGER, 
	"poginati"			INTEGER, 
	"povredeni"			INTEGER, 
	"vozilaunisteni"			INTEGER, 
	"vozilaosteteni"			INTEGER, 
	"pasistasifra"			INTEGER, 
	"namenasumasifra"			INTEGER, 
	"fitocenoza"			VARCHAR (20), 
	"sumskostopanskaedinica"			VARCHAR (60), 
	"vidsumasifra"			INTEGER, 
	"datumnalistot"			TIMESTAMP WITHOUT TIME ZONE, 
	"komandirnaceta"			VARCHAR (120), 
	"komandant"			VARCHAR (120), 
	"napomena"			TEXT, 
	"vnesenod"			VARCHAR (80), 
	"vnesenona"			TIMESTAMP WITHOUT TIME ZONE
);
COMMENT ON TABLE "tbl_pozar2" IS 'Статистички лист за пожар П-2 (за отворени простори) - еден запис = еден лист';

-- CREATE INDEXES ...
CREATE INDEX "tbl_pozar2_ix_opstinasifra_idx" ON "tbl_pozar2" ("opstinasifra");
CREATE INDEX "tbl_pozar2_ix_vremenastanuvanje_idx" ON "tbl_pozar2" ("vremenastanuvanje");
ALTER TABLE "tbl_pozar2" ADD CONSTRAINT "tbl_pozar2_pkey" PRIMARY KEY ("p2id");
CREATE UNIQUE INDEX "tbl_pozar2_ux_godinaredenbroj_idx" ON "tbl_pozar2" ("godina", "redenbroj");

CREATE TABLE IF NOT EXISTS "tbl_pozar2gasnaci"
 (
	"p2id"			INTEGER, 
	"grupasifra"			INTEGER, 
	"brojlugje"			INTEGER
);
COMMENT ON TABLE "tbl_pozar2gasnaci" IS 'П-2 7.1 Гасначи (број на луѓе)';

-- CREATE INDEXES ...
ALTER TABLE "tbl_pozar2gasnaci" ADD CONSTRAINT "tbl_pozar2gasnaci_pkey" PRIMARY KEY ("p2id", "grupasifra");

CREATE TABLE IF NOT EXISTS "tbl_pozar2vozila"
 (
	"p2id"			INTEGER, 
	"vozilosifra"			INTEGER, 
	"broj"			INTEGER, 
	"brojisfrluvanja"			INTEGER
);
COMMENT ON TABLE "tbl_pozar2vozila" IS 'П-2 7.2 Сувоземни возила и воздухоплови';

-- CREATE INDEXES ...
ALTER TABLE "tbl_pozar2vozila" ADD CONSTRAINT "tbl_pozar2vozila_pkey" PRIMARY KEY ("p2id", "vozilosifra");

CREATE TABLE IF NOT EXISTS "tbl_pozar2steta"
 (
	"p2id"			INTEGER, 
	"kategorijasifra"			INTEGER, 
	"drzavni_ha"			DOUBLE PRECISION, 
	"privatni_ha"			DOUBLE PRECISION, 
	"drugi_ha"			DOUBLE PRECISION, 
	"zaguba_000den"			DOUBLE PRECISION
);
COMMENT ON TABLE "tbl_pozar2steta" IS 'П-2 9.3 Директна материјална штета';

-- CREATE INDEXES ...
ALTER TABLE "tbl_pozar2steta" ADD CONSTRAINT "tbl_pozar2steta_pkey" PRIMARY KEY ("p2id", "kategorijasifra");

CREATE TABLE IF NOT EXISTS "tbl_pozar2zemjodelski"
 (
	"p2id"			INTEGER, 
	"kulturasifra"			INTEGER, 
	"drz_pov"			DOUBLE PRECISION, 
	"drz_kol"			DOUBLE PRECISION, 
	"priv_pov"			DOUBLE PRECISION, 
	"priv_kol"			DOUBLE PRECISION, 
	"drug_pov"			DOUBLE PRECISION, 
	"drug_kol"			DOUBLE PRECISION
);
COMMENT ON TABLE "tbl_pozar2zemjodelski" IS 'П-2 10.1 Земјоделски земјишта - структура на опожарената површина';

-- CREATE INDEXES ...
ALTER TABLE "tbl_pozar2zemjodelski" ADD CONSTRAINT "tbl_pozar2zemjodelski_pkey" PRIMARY KEY ("p2id", "kulturasifra");

CREATE TABLE IF NOT EXISTS "tbl_pozar2oddel"
 (
	"p2id"			INTEGER, 
	"kolonasifra"			INTEGER, 
	"oddel"			VARCHAR (10), 
	"pododdel"			VARCHAR (5), 
	"zagrozenost"			INTEGER
);
COMMENT ON TABLE "tbl_pozar2oddel" IS 'П-2 10.2.3 Оддел / пододдел / загрозеност (до 4)';

-- CREATE INDEXES ...
ALTER TABLE "tbl_pozar2oddel" ADD CONSTRAINT "tbl_pozar2oddel_pkey" PRIMARY KEY ("p2id", "kolonasifra");

CREATE TABLE IF NOT EXISTS "tbl_pozar2suma"
 (
	"p2id"			INTEGER, 
	"merkasifra"			INTEGER, 
	"starostsifra"			INTEGER, 
	"redsifra"			INTEGER, 
	"g1_drz"			DOUBLE PRECISION, 
	"g1_priv"			DOUBLE PRECISION, 
	"g2_drz"			DOUBLE PRECISION, 
	"g2_priv"			DOUBLE PRECISION, 
	"g3_drz"			DOUBLE PRECISION, 
	"g3_priv"			DOUBLE PRECISION
);
COMMENT ON TABLE "tbl_pozar2suma" IS 'П-2 10.2.4 Структура на опожарената шумска површина (ha) и дрвна маса (m³)';

-- CREATE INDEXES ...
ALTER TABLE "tbl_pozar2suma" ADD CONSTRAINT "tbl_pozar2suma_pkey" PRIMARY KEY ("p2id", "merkasifra", "starostsifra");


-- CREATE Relationships ...
ALTER TABLE "tbl_Pozar" ADD CONSTRAINT "tbl_pozar_opstinasifra_fk" FOREIGN KEY ("opstinasifra") REFERENCES "lkp_Opstina"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar" ADD CONSTRAINT "tbl_pozar_sopstvenostsifra_fk" FOREIGN KEY ("sopstvenostsifra") REFERENCES "lkp_Sopstvenost"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar" ADD CONSTRAINT "tbl_pozar_osiguranostsifra_fk" FOREIGN KEY ("osiguranostsifra") REFERENCES "lkp_Osiguranost"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar" ADD CONSTRAINT "tbl_pozar_gradezenobjektsifra_fk" FOREIGN KEY ("gradezenobjektsifra") REFERENCES "lkp_GradezenObjekt"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar" ADD CONSTRAINT "tbl_pozar_polozbasifra_fk" FOREIGN KEY ("polozbasifra") REFERENCES "lkp_PolozbaProstorii"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar" ADD CONSTRAINT "tbl_pozar_stepenostetuvanjesifra_fk" FOREIGN KEY ("stepenostetuvanjesifra") REFERENCES "lkp_StepenOstetuvanje"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar" ADD CONSTRAINT "tbl_pozar_soobrakjajnosredstvosifra_fk" FOREIGN KEY ("soobrakjajnosredstvosifra") REFERENCES "lkp_SoobrakjajnoSredstvo"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar" ADD CONSTRAINT "tbl_pozar_ostanatosifra_fk" FOREIGN KEY ("ostanatosifra") REFERENCES "lkp_Ostanato"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar" ADD CONSTRAINT "tbl_pozar_predizvikansifra_fk" FOREIGN KEY ("predizvikansifra") REFERENCES "lkp_Predizvikan"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar" ADD CONSTRAINT "tbl_pozar_pricinasifra_fk" FOREIGN KEY ("pricinasifra") REFERENCES "lkp_Pricina"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar" ADD CONSTRAINT "tbl_pozar_vorabotnovremesifra_fk" FOREIGN KEY ("vorabotnovremesifra") REFERENCES "lkp_DaNe"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar" ADD CONSTRAINT "tbl_pozar_otkriensifra_fk" FOREIGN KEY ("otkriensifra") REFERENCES "lkp_Otkrien"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar" ADD CONSTRAINT "tbl_pozar_izvestenasifra_fk" FOREIGN KEY ("izvestenasifra") REFERENCES "lkp_Izvestena"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar" ADD CONSTRAINT "tbl_pozar_klasasifra_fk" FOREIGN KEY ("klasasifra") REFERENCES "lkp_KlasaPozar"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar" ADD CONSTRAINT "tbl_pozar_taktickizafatsifra_fk" FOREIGN KEY ("taktickizafatsifra") REFERENCES "lkp_TaktickiZafat"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar" ADD CONSTRAINT "tbl_pozar_nivogasnenjesifra_fk" FOREIGN KEY ("nivogasnenjesifra") REFERENCES "lkp_NivoGasnenje"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar" ADD CONSTRAINT "tbl_pozar_brojstranisifra_fk" FOREIGN KEY ("brojstranisifra") REFERENCES "lkp_BrojStrani"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar" ADD CONSTRAINT "tbl_pozar_sirenjevosektorsifra_fk" FOREIGN KEY ("sirenjevosektorsifra") REFERENCES "lkp_DaNe"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar" ADD CONSTRAINT "tbl_pozar_prosirennovsektorsifra_fk" FOREIGN KEY ("prosirennovsektorsifra") REFERENCES "lkp_DaNe"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar" ADD CONSTRAINT "tbl_pozar_tppeneucestvuvalasifra_fk" FOREIGN KEY ("tppeneucestvuvalasifra") REFERENCES "lkp_NeUcestvuvala"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar" ADD CONSTRAINT "tbl_pozar_podneseniprijavisifra_fk" FOREIGN KEY ("podneseniprijavisifra") REFERENCES "lkp_PodneseniPrijavi"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_PozarTeskotija" ADD CONSTRAINT "tbl_pozarteskotija_pozarid_fk" FOREIGN KEY ("pozarid") REFERENCES "tbl_Pozar"("pozarid") ON DELETE CASCADE DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_PozarTeskotija" ADD CONSTRAINT "tbl_pozarteskotija_teskotijasifra_fk" FOREIGN KEY ("teskotijasifra") REFERENCES "lkp_Teskotija"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_PozarUcesnik" ADD CONSTRAINT "tbl_pozarucesnik_pozarid_fk" FOREIGN KEY ("pozarid") REFERENCES "tbl_Pozar"("pozarid") ON DELETE CASCADE DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_PozarUcesnik" ADD CONSTRAINT "tbl_pozarucesnik_tipucesniksifra_fk" FOREIGN KEY ("tipucesniksifra") REFERENCES "lkp_TipUcesnik"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Dokument" ADD CONSTRAINT "tbl_dokument_pozarid_fk" FOREIGN KEY ("pozarid") REFERENCES "tbl_Pozar"("pozarid") ON DELETE CASCADE DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Dokument" ADD CONSTRAINT "tbl_dokument_tipdokumentsifra_fk" FOREIGN KEY ("tipdokumentsifra") REFERENCES "lkp_TipDokument"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2Gasnaci" ADD CONSTRAINT "tbl_pozar2gasnaci_p2id_fk" FOREIGN KEY ("p2id") REFERENCES "tbl_Pozar2"("p2id") ON DELETE CASCADE DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2Gasnaci" ADD CONSTRAINT "tbl_pozar2gasnaci_grupasifra_fk" FOREIGN KEY ("grupasifra") REFERENCES "lkp_P2_Gasnaci"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2Vozila" ADD CONSTRAINT "tbl_pozar2vozila_p2id_fk" FOREIGN KEY ("p2id") REFERENCES "tbl_Pozar2"("p2id") ON DELETE CASCADE DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2Vozila" ADD CONSTRAINT "tbl_pozar2vozila_vozilosifra_fk" FOREIGN KEY ("vozilosifra") REFERENCES "lkp_P2_Vozilo"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2Steta" ADD CONSTRAINT "tbl_pozar2steta_p2id_fk" FOREIGN KEY ("p2id") REFERENCES "tbl_Pozar2"("p2id") ON DELETE CASCADE DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2Steta" ADD CONSTRAINT "tbl_pozar2steta_kategorijasifra_fk" FOREIGN KEY ("kategorijasifra") REFERENCES "lkp_P2_KategorijaSteta"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2Zemjodelski" ADD CONSTRAINT "tbl_pozar2zemjodelski_p2id_fk" FOREIGN KEY ("p2id") REFERENCES "tbl_Pozar2"("p2id") ON DELETE CASCADE DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2Zemjodelski" ADD CONSTRAINT "tbl_pozar2zemjodelski_kulturasifra_fk" FOREIGN KEY ("kulturasifra") REFERENCES "lkp_P2_Kultura"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2Oddel" ADD CONSTRAINT "tbl_pozar2oddel_p2id_fk" FOREIGN KEY ("p2id") REFERENCES "tbl_Pozar2"("p2id") ON DELETE CASCADE DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2Oddel" ADD CONSTRAINT "tbl_pozar2oddel_kolonasifra_fk" FOREIGN KEY ("kolonasifra") REFERENCES "lkp_P2_OddelKolona"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2Suma" ADD CONSTRAINT "tbl_pozar2suma_p2id_fk" FOREIGN KEY ("p2id") REFERENCES "tbl_Pozar2"("p2id") ON DELETE CASCADE DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2Suma" ADD CONSTRAINT "tbl_pozar2suma_merkasifra_fk" FOREIGN KEY ("merkasifra") REFERENCES "lkp_P2_Merka"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2Suma" ADD CONSTRAINT "tbl_pozar2suma_starostsifra_fk" FOREIGN KEY ("starostsifra") REFERENCES "lkp_P2_Starost"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2" ADD CONSTRAINT "tbl_pozar2_opstinasifra_fk" FOREIGN KEY ("opstinasifra") REFERENCES "lkp_Opstina"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2" ADD CONSTRAINT "tbl_pozar2_otkrilsifra_fk" FOREIGN KEY ("otkrilsifra") REFERENCES "lkp_P2_Otkril"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2" ADD CONSTRAINT "tbl_pozar2_blizinasifra_fk" FOREIGN KEY ("blizinasifra") REFERENCES "lkp_P2_Blizina"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2" ADD CONSTRAINT "tbl_pozar2_prirodnosifra_fk" FOREIGN KEY ("prirodnosifra") REFERENCES "lkp_P2_Prirodno"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2" ADD CONSTRAINT "tbl_pozar2_nebreznostsifra_fk" FOREIGN KEY ("nebreznostsifra") REFERENCES "lkp_P2_Nebreznost"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2" ADD CONSTRAINT "tbl_pozar2_drugipricinisifra_fk" FOREIGN KEY ("drugipricinisifra") REFERENCES "lkp_P2_DrugiPricini"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2" ADD CONSTRAINT "tbl_pozar2_povtoruvanjesifra_fk" FOREIGN KEY ("povtoruvanjesifra") REFERENCES "lkp_P2_Povtoruvanje"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2" ADD CONSTRAINT "tbl_pozar2_namerasifra_fk" FOREIGN KEY ("namerasifra") REFERENCES "lkp_DaNe"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2" ADD CONSTRAINT "tbl_pozar2_neutvrdenosifra_fk" FOREIGN KEY ("neutvrdenosifra") REFERENCES "lkp_DaNe"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2" ADD CONSTRAINT "tbl_pozar2_pricinitelsifra_fk" FOREIGN KEY ("pricinitelsifra") REFERENCES "lkp_P2_Pricinitel"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2" ADD CONSTRAINT "tbl_pozar2_densifra_fk" FOREIGN KEY ("densifra") REFERENCES "lkp_P2_Den"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2" ADD CONSTRAINT "tbl_pozar2_vegetacijasifra_fk" FOREIGN KEY ("vegetacijasifra") REFERENCES "lkp_P2_Vegetacija"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2" ADD CONSTRAINT "tbl_pozar2_opasnostsifra_fk" FOREIGN KEY ("opasnostsifra") REFERENCES "lkp_P2_Opasnost"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2" ADD CONSTRAINT "tbl_pozar2_tippozarsifra_fk" FOREIGN KEY ("tippozarsifra") REFERENCES "lkp_P2_TipPozar"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2" ADD CONSTRAINT "tbl_pozar2_direktnasifra_fk" FOREIGN KEY ("direktnasifra") REFERENCES "lkp_P2_Direktna"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2" ADD CONSTRAINT "tbl_pozar2_indirektnasifra_fk" FOREIGN KEY ("indirektnasifra") REFERENCES "lkp_P2_Indirektna"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Pozar2" ADD CONSTRAINT "tbl_pozar2_retardantisifra_fk" FOREIGN KEY ("retardantisifra") REFERENCES "lkp_P2_Retardanti"("sifra") DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE "tbl_Dokument" ADD CONSTRAINT "tbl_dokument_p2id_fk" FOREIGN KEY ("p2id") REFERENCES "tbl_Pozar2"("p2id") ON DELETE CASCADE DEFERRABLE INITIALLY IMMEDIATE;
