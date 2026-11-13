Option Compare Database
Option Explicit

' ===========================================================================
' TPPE Skopje - Statisticki listovi P-1 (objekti) i P-2 (otvoreni prostori) : front-end module
' Setup (builds forms + report) and runtime helpers.
' ASCII only on purpose: every Macedonian text lives in table sys_Tekst,
' form/report layout lives in table sys_Polinja.
' Run once:  TPPE_Setup "<path to TPPE_Pozari_Data.accdb>", "<documents folder>"
' ===========================================================================

Private gStep As String

' ---------------------------------------------------------------- text / settings
Public Function T(ByVal k As String) As String
    T = Nz(DLookup("Tekst", "sys_Tekst", "Kluc='" & Replace(k, "'", "''") & "'"), k)
End Function

Public Function Postavka(ByVal k As String) As String
    Postavka = Nz(DLookup("Vrednost", "tbl_Postavki", "Kluc='" & Replace(k, "'", "''") & "'"), "")
End Function

Public Sub SetPostavka(ByVal k As String, ByVal v As String)
    Dim rs As DAO.Recordset
    Set rs = CurrentDb.OpenRecordset("SELECT * FROM tbl_Postavki WHERE Kluc='" & Replace(k, "'", "''") & "'", dbOpenDynaset)
    If rs.EOF Then
        rs.AddNew
        rs!Kluc = k
    Else
        rs.Edit
    End If
    rs!Vrednost = v
    rs.Update
    rs.Close
End Sub

Public Function KorisnikIme() As String
    KorisnikIme = Environ("USERNAME")
End Function

Public Function SledenBroj(Optional ByVal tbl As String = "tbl_Pozar") As String
    SledenBroj = CStr(Nz(DMax("Val(RedenBroj)", tbl, "Godina=" & Year(Date)), 0) + 1)
End Function

Private Sub LogLine(ByVal s As String)
    Dim fnum As Integer
    On Error Resume Next
    fnum = FreeFile
    Open CurrentProject.Path & "\setup_log.txt" For Append As #fnum
    Print #fnum, Format(Now, "yyyy-mm-dd hh:nn:ss") & "  " & s
    Close #fnum
End Sub

' ---------------------------------------------------------------- linking
Public Sub RelinkTo(ByVal bePath As String)
    Dim db As DAO.Database, td As DAO.TableDef
    Set db = CurrentDb
    For Each td In db.TableDefs
        If Left$(td.Connect, 10) = ";DATABASE=" Then
            td.Connect = ";DATABASE=" & bePath
            td.RefreshLink
        End If
    Next
End Sub

Public Function IzberiBaza()
    Dim p As String
    With Application.FileDialog(3)
        .AllowMultiSelect = False
        .Title = T("dlg_baza")
        .Filters.Clear
        .Filters.Add "Access", "*.accdb"
        If .Show <> -1 Then Exit Function
        p = .SelectedItems(1)
    End With
    RelinkTo p
    MsgBox T("msg_povrzano") & p, vbInformation
End Function

Public Function IzberiPapka()
    Dim p As String
    With Application.FileDialog(4)
        .Title = T("dlg_papka")
        If .Show <> -1 Then Exit Function
        p = .SelectedItems(1)
    End With
    SetPostavka "DokumentiRoot", p
    MsgBox T("msg_papka") & p, vbInformation
End Function

' ---------------------------------------------------------------- runtime: entry forms (P-1 = frm_Pozar, P-2 = frm_Pozar2)
Private Function IsP2(f As Object) As Boolean
    IsP2 = (f.Name = "frm_Pozar2")
End Function

Private Function PKOf(f As Object) As String
    If IsP2(f) Then PKOf = "P2ID" Else PKOf = "PozarID"
End Function

Private Sub RequerySubs(f As Form)
    Dim c As Control
    For Each c In f.Controls
        If c.ControlType = acSubform Then c.Requery
    Next
End Sub

Public Function PoNovList()
    Dim f As Form, pid As Long
    Set f = CodeContextObject
    If IsNull(f!PozarID) Then Exit Function
    pid = f!PozarID
    CurrentDb.Execute "INSERT INTO tbl_PozarUcesnik (PozarID, TipUcesnikSifra) SELECT " & pid & _
        ", Sifra FROM lkp_TipUcesnik WHERE Sifra NOT IN (SELECT TipUcesnikSifra FROM tbl_PozarUcesnik WHERE PozarID=" & pid & ")", dbFailOnError
    f.Controls("sfUcesnici").Requery
End Function

' P-2: pre-create the rows of every grid on the paper form (7.1, 7.2, 9.3, 10.1, 10.2.3, 10.2.4)
Public Sub P2KreirajRedovi(ByVal id As Long)
    Dim g As Variant, p() As String, db As DAO.Database
    Set db = CurrentDb
    For Each g In Array("tbl_Pozar2Gasnaci|GrupaSifra|lkp_P2_Gasnaci", "tbl_Pozar2Vozila|VoziloSifra|lkp_P2_Vozilo", _
                        "tbl_Pozar2Steta|KategorijaSifra|lkp_P2_KategorijaSteta", "tbl_Pozar2Zemjodelski|KulturaSifra|lkp_P2_Kultura", _
                        "tbl_Pozar2Oddel|KolonaSifra|lkp_P2_OddelKolona")
        p = Split(g, "|")
        db.Execute "INSERT INTO " & p(0) & " (P2ID, " & p(1) & ") SELECT " & id & ", Sifra FROM " & p(2) & _
            " WHERE Sifra NOT IN (SELECT " & p(1) & " FROM " & p(0) & " WHERE P2ID=" & id & ")", dbFailOnError
    Next
    db.Execute "INSERT INTO tbl_Pozar2Suma (P2ID, MerkaSifra, StarostSifra) SELECT " & id & ", m.Sifra, s.Sifra " & _
        "FROM lkp_P2_Merka AS m, lkp_P2_Starost AS s WHERE NOT EXISTS (SELECT 1 FROM tbl_Pozar2Suma AS x " & _
        "WHERE x.P2ID=" & id & " AND x.MerkaSifra=m.Sifra AND x.StarostSifra=s.Sifra)", dbFailOnError
End Sub

Public Function PoNovList2()
    Dim f As Form
    Set f = CodeContextObject
    If IsNull(f!P2ID) Then Exit Function
    P2KreirajRedovi CLng(f!P2ID)
    RequerySubs f
End Function

Public Function NovList()
    Dim f As Form
    Set f = CodeContextObject
    If f.Dirty Then f.Dirty = False
    DoCmd.GoToRecord acDataForm, f.Name, acNewRec
End Function

Public Function NajdiList()
    Dim f As Form, g As String, b As String, rs As DAO.Recordset
    Set f = CodeContextObject
    g = InputBox(T("pr_godina"), T("btnBaraj"), CStr(Year(Date)))
    If Len(g) = 0 Or Not IsNumeric(g) Then Exit Function
    b = InputBox(T("pr_broj"), T("btnBaraj"))
    If Len(b) = 0 Then Exit Function
    If f.Dirty Then f.Dirty = False
    Set rs = f.RecordsetClone
    rs.FindFirst "Godina=" & CLng(g) & " AND RedenBroj='" & Replace(b, "'", "''") & "'"
    If rs.NoMatch Then
        MsgBox T("msg_nemalist"), vbExclamation
    Else
        f.Bookmark = rs.Bookmark
    End If
End Function

Public Function PecatiList()
    Dim f As Form, pk As String
    Set f = CodeContextObject
    pk = PKOf(f)
    If f.Dirty Then f.Dirty = False
    If IsNull(f(pk)) Then
        MsgBox T("msg_zacuvaj"), vbExclamation
        Exit Function
    End If
    DoCmd.OpenReport IIf(IsP2(f), "rpt_ListP2", "rpt_ListP1"), acViewPreview, , pk & "=" & f(pk)
End Function

Public Function ZatvoriForma()
    DoCmd.Close acForm, CodeContextObject.Name
End Function

' ---------------------------------------------------------------- runtime: documents (files on the share)
Private Function SafeName(ByVal s As String) As String
    Dim ch As Variant
    For Each ch In Array("\", "/", ":", "*", "?", """", "<", ">", "|")
        s = Replace(s, ch, "_")
    Next
    SafeName = Trim$(s)
End Function

Private Sub EnsureFolder(fso As Object, ByVal p As String)
    If fso.FolderExists(p) Then Exit Sub
    EnsureFolder fso, fso.GetParentFolderName(p)
    fso.CreateFolder p
End Sub

Public Function DodadiDokument()
    Dim f As Form, fso As Object, root As String, dest As String, src As Variant, pk As String
    Dim target As String, nm As String, rs As DAO.Recordset, n As Long
    Set f = CodeContextObject
    pk = PKOf(f)
    If f.Dirty Then f.Dirty = False
    If IsNull(f(pk)) Then
        MsgBox T("msg_zacuvaj"), vbExclamation
        Exit Function
    End If
    root = Postavka("DokumentiRoot")
    Do While Right$(root, 1) = "\"
        root = Left$(root, Len(root) - 1)
    Loop
    If Len(root) = 0 Then
        MsgBox T("msg_nemaroot"), vbExclamation
        Exit Function
    End If
    Set fso = CreateObject("Scripting.FileSystemObject")
    If Not fso.FolderExists(root) Then
        MsgBox T("msg_rootnedostapen") & root, vbExclamation
        Exit Function
    End If
    With Application.FileDialog(3)
        .AllowMultiSelect = True
        .Title = T("dlg_izberi")
        If .Show <> -1 Then Exit Function
        ' P-1: <root>\<year>\<no>   P-2: <root>\P2\<year>\<no>
        dest = root & IIf(IsP2(f), "\P2", "") & "\" & f!Godina & "\" & SafeName(Nz(f!RedenBroj, "bez_broj"))
        EnsureFolder fso, dest
        Set rs = CurrentDb.OpenRecordset("tbl_Dokument", dbOpenDynaset)
        For Each src In .SelectedItems
            nm = fso.GetFileName(src)
            target = dest & "\" & nm
            If fso.FileExists(target) Then target = dest & "\" & Format(Now, "yyyymmdd_hhnnss") & "_" & nm
            fso.CopyFile src, target, False
            rs.AddNew
            rs(pk) = f(pk)
            rs!TipDokumentSifra = IIf(IsP2(f), 6, 1)
            rs!ImeDatoteka = fso.GetFileName(target)
            rs!PatekaDatoteka = target
            rs!VnesenOd = KorisnikIme()
            rs.Update
            n = n + 1
        Next
        rs.Close
    End With
    f.Controls("sfDokumenti").Requery
    MsgBox T("msg_dodadeni") & n, vbInformation
End Function

Public Function OtvoriDokument()
    Dim f As Object, p As String
    Set f = CodeContextObject
    On Error Resume Next
    p = Nz(f!PatekaDatoteka, "")
    If Err.Number <> 0 Then
        Err.Clear
        p = Nz(f.Controls("sfDokumenti").Form!PatekaDatoteka, "")
    End If
    On Error GoTo 0
    If Len(p) = 0 Then Exit Function
    If CreateObject("Scripting.FileSystemObject").FileExists(p) Then
        CreateObject("Shell.Application").ShellExecute p
    Else
        MsgBox T("msg_nemadat") & p, vbExclamation
    End If
End Function

' ---------------------------------------------------------------- runtime: start menu
Public Function OtvoriNov(Optional ByVal fname As String = "frm_Pozar")
    DoCmd.OpenForm fname
    DoCmd.GoToRecord acDataForm, fname, acNewRec
End Function

Public Function OtvoriListovi(Optional ByVal fname As String = "frm_Pozar")
    DoCmd.OpenForm fname
End Function

Public Function OtvoriPrasalnik(ByVal q As String)
    DoCmd.OpenQuery q, acViewNormal, acReadOnly
End Function

Public Function Izlez()
    DoCmd.Quit acQuitSaveNone
End Function

' ---------------------------------------------------------------- report helpers
Public Function UcesniciTekst(ByVal pid As Variant) As String
    Dim rs As DAO.Recordset, s As String
    If IsNull(pid) Then Exit Function
    Set rs = CurrentDb.OpenRecordset("SELECT l.Naziv, u.BrojPPVozila, u.BrojUcesnici, u.BrojRabotniCasovi " & _
        "FROM tbl_PozarUcesnik u INNER JOIN lkp_TipUcesnik l ON u.TipUcesnikSifra=l.Sifra " & _
        "WHERE u.PozarID=" & CLng(pid) & " ORDER BY l.Sifra", dbOpenSnapshot)
    Do While Not rs.EOF
        If Nz(rs!BrojPPVozila, 0) + Nz(rs!BrojUcesnici, 0) + Nz(rs!BrojRabotniCasovi, 0) > 0 Then
            s = s & rs!Naziv & ":  " & T("r_vozila") & " " & Nz(rs!BrojPPVozila, 0) & ",  " & _
                T("r_ucesnici") & " " & Nz(rs!BrojUcesnici, 0) & ",  " & T("r_casovi") & " " & Nz(rs!BrojRabotniCasovi, 0) & vbCrLf
        End If
        rs.MoveNext
    Loop
    rs.Close
    If Len(s) > 2 Then s = Left$(s, Len(s) - 2)
    UcesniciTekst = s
End Function

Public Function TeskotiiTekst(ByVal pid As Variant) As String
    Dim rs As DAO.Recordset, s As String
    If IsNull(pid) Then Exit Function
    Set rs = CurrentDb.OpenRecordset("SELECT l.Sifra, l.Naziv FROM tbl_PozarTeskotija t INNER JOIN lkp_Teskotija l " & _
        "ON t.TeskotijaSifra=l.Sifra WHERE t.PozarID=" & CLng(pid) & " ORDER BY l.Sifra", dbOpenSnapshot)
    Do While Not rs.EOF
        s = s & IIf(Len(s) > 0, "; ", "") & rs!Sifra & " - " & rs!Naziv
        rs.MoveNext
    Loop
    rs.Close
    TeskotiiTekst = s
End Function

Private Function N2(ByVal v As Variant) As String
    If IsNull(v) Then N2 = "0" Else N2 = CStr(v)
End Function

Private Function P2Sql(ByVal kind As String, ByVal id As Long) As String
    Select Case kind
    Case "gasnaci"
        P2Sql = "SELECT l.Naziv, g.BrojLugje FROM tbl_Pozar2Gasnaci AS g INNER JOIN lkp_P2_Gasnaci AS l ON g.GrupaSifra=l.Sifra " & _
                "WHERE g.P2ID=" & id & " AND g.BrojLugje>0 ORDER BY l.Sifra"
    Case "vozila"
        P2Sql = "SELECT l.Naziv, v.Broj, v.BrojIsfrluvanja FROM tbl_Pozar2Vozila AS v INNER JOIN lkp_P2_Vozilo AS l ON v.VoziloSifra=l.Sifra " & _
                "WHERE v.P2ID=" & id & " AND (v.Broj>0 OR v.BrojIsfrluvanja>0) ORDER BY l.Sifra"
    Case "steta"
        P2Sql = "SELECT l.Naziv, s.Drzavni_ha, s.Privatni_ha, s.Drugi_ha, s.Zaguba_000den FROM tbl_Pozar2Steta AS s " & _
                "INNER JOIN lkp_P2_KategorijaSteta AS l ON s.KategorijaSifra=l.Sifra WHERE s.P2ID=" & id & _
                " AND (s.Drzavni_ha Is Not Null OR s.Privatni_ha Is Not Null OR s.Drugi_ha Is Not Null OR s.Zaguba_000den Is Not Null) ORDER BY l.Sifra"
    Case "zemj"
        P2Sql = "SELECT l.Naziv, z.Drz_Pov, z.Drz_Kol, z.Priv_Pov, z.Priv_Kol, z.Drug_Pov, z.Drug_Kol FROM tbl_Pozar2Zemjodelski AS z " & _
                "INNER JOIN lkp_P2_Kultura AS l ON z.KulturaSifra=l.Sifra WHERE z.P2ID=" & id & _
                " AND (z.Drz_Pov Is Not Null OR z.Drz_Kol Is Not Null OR z.Priv_Pov Is Not Null OR z.Priv_Kol Is Not Null" & _
                " OR z.Drug_Pov Is Not Null OR z.Drug_Kol Is Not Null) ORDER BY l.Sifra"
    Case "oddel"
        P2Sql = "SELECT o.KolonaSifra, o.Oddel, o.Pododdel, o.Zagrozenost FROM tbl_Pozar2Oddel AS o WHERE o.P2ID=" & id & _
                " AND (o.Oddel Is Not Null OR o.Pododdel Is Not Null OR o.Zagrozenost Is Not Null) ORDER BY o.KolonaSifra"
    Case "suma"
        P2Sql = "SELECT m.Naziv AS Merka, st.Naziv AS Starost, s.MerkaSifra, s.RedSifra, s.G1_Drz, s.G1_Priv, s.G2_Drz, s.G2_Priv, s.G3_Drz, s.G3_Priv " & _
                "FROM (tbl_Pozar2Suma AS s INNER JOIN lkp_P2_Merka AS m ON s.MerkaSifra=m.Sifra) INNER JOIN lkp_P2_Starost AS st ON s.StarostSifra=st.Sifra " & _
                "WHERE s.P2ID=" & id & " AND (s.RedSifra Is Not Null OR s.G1_Drz Is Not Null OR s.G1_Priv Is Not Null OR s.G2_Drz Is Not Null" & _
                " OR s.G2_Priv Is Not Null OR s.G3_Drz Is Not Null OR s.G3_Priv Is Not Null) ORDER BY s.MerkaSifra, s.StarostSifra"
    End Select
End Function

' Text blocks for rpt_ListP2. kind = gasnaci | vozila | steta | zemj | oddel | suma
Public Function P2Tekst(ByVal kind As String, ByVal id As Variant) As String
    Dim rs As DAO.Recordset, s As String, ln As String, sep As String, i As Integer
    Dim a(1 To 6) As Double, lastM As Long
    If IsNull(id) Then Exit Function
    sep = vbCrLf
    If kind = "gasnaci" Or kind = "vozila" Then sep = ";   "
    Set rs = CurrentDb.OpenRecordset(P2Sql(kind, CLng(id)), dbOpenSnapshot)
    Do While Not rs.EOF
        Select Case kind
        Case "gasnaci"
            ln = rs!Naziv & " " & rs!BrojLugje
        Case "vozila"
            ln = rs!Naziv & " " & N2(rs!Broj)
            If Not IsNull(rs!BrojIsfrluvanja) Then ln = ln & " (" & T("r2_isfr") & " " & rs!BrojIsfrluvanja & ")"
        Case "steta"
            ln = rs!Naziv & ":   " & T("r2_drz") & " " & N2(rs!Drzavni_ha) & " ha,  " & T("r2_priv") & " " & N2(rs!Privatni_ha) & _
                 " ha,  " & T("r2_drugi") & " " & N2(rs!Drugi_ha) & " ha,  " & T("r2_zaguba") & " " & N2(rs!Zaguba_000den)
            a(1) = a(1) + Nz(rs!Drzavni_ha, 0): a(2) = a(2) + Nz(rs!Privatni_ha, 0)
            a(3) = a(3) + Nz(rs!Drugi_ha, 0): a(4) = a(4) + Nz(rs!Zaguba_000den, 0)
        Case "zemj"
            ln = rs!Naziv & ":   " & T("r2_drz") & " " & N2(rs!Drz_Pov) & " / " & N2(rs!Drz_Kol) & ",  " & _
                 T("r2_priv") & " " & N2(rs!Priv_Pov) & " / " & N2(rs!Priv_Kol) & ",  " & T("r2_drugi") & " " & N2(rs!Drug_Pov) & " / " & N2(rs!Drug_Kol)
            For i = 1 To 6
                a(i) = a(i) + Nz(rs.Fields(i).Value, 0)
            Next
        Case "oddel"
            ln = rs!KolonaSifra & ":   " & T("r2_oddel") & " " & Nz(rs!Oddel, "-") & ",  " & T("r2_pododdel") & " " & _
                 Nz(rs!Pododdel, "-") & ",  " & T("r2_zagr") & " " & Nz(rs!Zagrozenost, "-")
        Case "suma"
            ln = ""
            If rs!MerkaSifra <> lastM Then
                If lastM <> 0 Then ln = SumaVkupno(a) & vbCrLf
                Erase a
                lastM = rs!MerkaSifra
                ln = ln & rs!Merka & ":" & vbCrLf
            End If
            ln = ln & "   " & rs!Starost & IIf(IsNull(rs!RedSifra), "", " [" & rs!RedSifra & "]") & ":   1: " & N2(rs!G1_Drz) & " / " & _
                 N2(rs!G1_Priv) & ",   2: " & N2(rs!G2_Drz) & " / " & N2(rs!G2_Priv) & ",   3: " & N2(rs!G3_Drz) & " / " & N2(rs!G3_Priv)
            For i = 1 To 6
                a(i) = a(i) + Nz(rs.Fields(3 + i).Value, 0)
            Next
        End Select
        s = s & IIf(Len(s) > 0, sep, "") & ln
        rs.MoveNext
    Loop
    rs.Close
    If Len(s) > 0 Then
        Select Case kind
        Case "steta"
            s = s & sep & T("r2_vkupno") & ":   " & T("r2_drz") & " " & a(1) & " ha,  " & T("r2_priv") & " " & a(2) & " ha,  " & _
                T("r2_drugi") & " " & a(3) & " ha,  " & T("r2_zaguba") & " " & a(4)
        Case "zemj"
            s = s & sep & T("r2_vkupno") & ":   " & T("r2_drz") & " " & a(1) & " / " & a(2) & ",  " & T("r2_priv") & " " & a(3) & _
                " / " & a(4) & ",  " & T("r2_drugi") & " " & a(5) & " / " & a(6)
        Case "suma"
            s = s & sep & SumaVkupno(a)
        End Select
    End If
    P2Tekst = s
End Function

Private Function SumaVkupno(a() As Double) As String
    SumaVkupno = "   " & T("r2_vkupno") & ":   1: " & a(1) & " / " & a(2) & ",   2: " & a(3) & " / " & a(4) & ",   3: " & a(5) & " / " & a(6)
End Function

' ===========================================================================
' SETUP / BUILDERS
' ===========================================================================
Public Function TPPE_Setup(Optional ByVal bePath As String = "", Optional ByVal docRoot As String = "", _
                           Optional ByVal quiet As Boolean = False) As Boolean
    On Error GoTo EH
    LogLine "Setup start. FE=" & CurrentProject.FullName
    gStep = "relink"
    If Len(bePath) > 0 Then RelinkTo bePath
    gStep = "docroot"
    If Len(docRoot) > 0 Then SetPostavka "DokumentiRoot", docRoot
    ' --- P-1
    gStep = "frm_sub_Ucesnici": BuildDatasheet "frm_sub_Ucesnici", "tbl_PozarUcesnik", True, True
    gStep = "frm_sub_Teskotii": BuildDatasheet "frm_sub_Teskotii", "tbl_PozarTeskotija", True, True
    gStep = "frm_sub_Dokumenti": BuildDatasheet "frm_sub_Dokumenti", "tbl_Dokument", False, True
    gStep = "frm_Pozar"
    BuildEntryForm "frm_Pozar", "tbl_Pozar", "PozarID", "tab", 7, "naslov", "frmPozar", "=PoNovList()", 7, _
        Array("4|lblTeskotii|frm_sub_Teskotii|sfTeskotii|7000|2300", "5|lblUcesnici|frm_sub_Ucesnici|sfUcesnici|10600|3600")
    gStep = "rpt_ListP1"
    BuildReport "rpt_ListP1", "frm_Pozar", "tbl_Pozar", "naslov", _
        Array("r_teskotii_hdr|=TeskotiiTekst([PozarID])", "r_ucesnici_hdr|=UcesniciTekst([PozarID])")
    ' --- P-2 (grids: rows are pre-created, so no add / delete in the sub forms)
    gStep = "frm_sub_P2Gasnaci": BuildDatasheet "frm_sub_P2Gasnaci", "SELECT * FROM tbl_Pozar2Gasnaci ORDER BY GrupaSifra", False, False
    gStep = "frm_sub_P2Vozila": BuildDatasheet "frm_sub_P2Vozila", "SELECT * FROM tbl_Pozar2Vozila ORDER BY VoziloSifra", False, False
    gStep = "frm_sub_P2Steta": BuildDatasheet "frm_sub_P2Steta", "SELECT * FROM tbl_Pozar2Steta ORDER BY KategorijaSifra", False, False
    gStep = "frm_sub_P2Zemjodelski": BuildDatasheet "frm_sub_P2Zemjodelski", "SELECT * FROM tbl_Pozar2Zemjodelski ORDER BY KulturaSifra", False, False
    gStep = "frm_sub_P2Oddel": BuildDatasheet "frm_sub_P2Oddel", "SELECT * FROM tbl_Pozar2Oddel ORDER BY KolonaSifra", False, False
    gStep = "frm_sub_P2Suma": BuildDatasheet "frm_sub_P2Suma", "SELECT * FROM tbl_Pozar2Suma ORDER BY MerkaSifra, StarostSifra", False, False
    gStep = "frm_Pozar2"
    BuildEntryForm "frm_Pozar2", "tbl_Pozar2", "P2ID", "p2tab", 9, "naslov2", "frmPozar2", "=PoNovList2()", 9, _
        Array("5|lbl2Gasnaci|frm_sub_P2Gasnaci|sfGasnaci|6200|2700", "5|lbl2Vozila|frm_sub_P2Vozila|sfVozila|6200|2400", _
              "6|lbl2Steta|frm_sub_P2Steta|sfSteta|8600|1700", "7|lbl2Zemjodelski|frm_sub_P2Zemjodelski|sfZemjodelski|10600|2700", _
              "8|lbl2Oddel|frm_sub_P2Oddel|sfOddel|6800|1600", "8|lbl2Suma|frm_sub_P2Suma|sfSuma|10600|2700")
    gStep = "rpt_ListP2"
    BuildReport "rpt_ListP2", "frm_Pozar2", "tbl_Pozar2", "naslov2", _
        Array("r2_hdr_gasnaci|=P2Tekst(""gasnaci"",[P2ID])", "r2_hdr_vozila|=P2Tekst(""vozila"",[P2ID])", _
              "r2_hdr_steta|=P2Tekst(""steta"",[P2ID])", "r2_hdr_zemj|=P2Tekst(""zemj"",[P2ID])", _
              "r2_hdr_oddel|=P2Tekst(""oddel"",[P2ID])", "r2_hdr_suma|=P2Tekst(""suma"",[P2ID])")
    ' --- shared
    gStep = "frm_Pocetna": BuildPocetna
    gStep = "startup": SetStartup
    LogLine "Setup OK"
    TPPE_Setup = True
    Exit Function
EH:
    LogLine "Setup ERROR at step '" & gStep & "': " & Err.Number & " " & Err.Description
    If Not quiet Then MsgBox "Setup error at step '" & gStep & "': " & Err.Number & " " & Err.Description, vbCritical
    TPPE_Setup = False
End Function

Private Sub DeleteObj(ByVal objType As AcObjectType, ByVal nm As String)
    On Error Resume Next
    DoCmd.Close objType, nm, acSaveNo
    DoCmd.DeleteObject objType, nm
    Err.Clear
End Sub

Private Sub SaveObjAs(ByVal objType As AcObjectType, ByVal tmpName As String, ByVal finalName As String)
    DoCmd.Close objType, tmpName, acSaveYes
    DeleteObj objType, finalName
    DoCmd.Rename finalName, objType, tmpName
End Sub

Private Sub MakeCombo(c As Control, ByVal lkp As String)
    c.RowSourceType = "Table/Query"
    c.RowSource = "SELECT Sifra, Naziv FROM " & lkp & " ORDER BY Sifra;"
    c.BoundColumn = 1
    c.ColumnCount = 2
    c.ColumnWidths = "567;4536"
    c.ListWidth = 5103
    c.ListRows = 20
    c.LimitToList = True
End Sub

Private Sub BuildDatasheet(ByVal formName As String, ByVal src As String, ByVal allowAdd As Boolean, ByVal allowDel As Boolean)
    Dim frm As Form, tmp As String, rs As DAO.Recordset, c As Control, l As Control, y As Long
    DeleteObj acForm, formName
    Set frm = CreateForm
    tmp = frm.Name
    frm.RecordSource = src
    frm.DefaultView = 2            ' datasheet
    frm.AllowAdditions = allowAdd
    frm.AllowDeletions = allowDel
    Set rs = CurrentDb.OpenRecordset("SELECT * FROM sys_Polinja WHERE Forma='" & formName & "' ORDER BY Redosled", dbOpenSnapshot)
    y = 100
    Do While Not rs.EOF
        If Len(Nz(rs!Lookup, "")) > 0 Then
            Set c = CreateControl(tmp, acComboBox, acDetail, "", CStr(rs!Pole), 2000, y, 3000, 300)
            MakeCombo c, rs!Lookup
        Else
            Set c = CreateControl(tmp, acTextBox, acDetail, "", CStr(rs!Pole), 2000, y, 3000, 300)
            If Len(Nz(rs!Format, "")) > 0 Then c.Format = rs!Format
        End If
        c.ColumnWidth = Nz(rs!Sirina, 2000)
        If rs!Zakl Then c.Locked = True
        If formName = "frm_sub_Dokumenti" And rs!Pole = "ImeDatoteka" Then c.OnDblClick = "=OtvoriDokument()"
        Set l = CreateControl(tmp, acLabel, acDetail, c.Name, "", 100, y, 1800, 300)
        l.Caption = rs!Natpis
        y = y + 400
        rs.MoveNext
    Loop
    rs.Close
    SaveObjAs acForm, tmp, formName
End Sub

Private Function Btn(ByVal fn As String, ByVal parentName As String, ByVal nm As String, ByVal cap As String, _
                     ByVal onClick As String, ByVal x As Long, ByVal y As Long, ByVal w As Long) As Control
    Dim b As Control
    Set b = CreateControl(fn, acCommandButton, acDetail, parentName, "", x, y, w, 400)
    b.Name = nm
    b.Caption = cap
    b.OnClick = onClick
    Set Btn = b
End Function

Private Function Lbl(ByVal fn As String, ByVal parentName As String, ByVal cap As String, ByVal x As Long, _
                     ByVal y As Long, ByVal w As Long, ByVal h As Long, Optional ByVal sz As Integer = 9, _
                     Optional ByVal bold As Boolean = False) As Control
    Dim l As Control
    Set l = CreateControl(fn, acLabel, acDetail, parentName, "", x, y, w, h)
    l.Caption = cap
    l.FontSize = sz
    l.FontBold = bold
    Set Lbl = l
End Function

' Generic entry form: fields from sys_Polinja (Forma=formName) on nPages tabs, sub forms "page|labelKey|form|ctlName|width|height",
' documents block on docPage.
Private Sub BuildEntryForm(ByVal formName As String, ByVal recSrc As String, ByVal pk As String, ByVal tabPrefix As String, _
                           ByVal nPages As Integer, ByVal titleKey As String, ByVal capKey As String, ByVal afterIns As String, _
                           ByVal docPage As Integer, ByVal subs As Variant)
    Const LBLW As Long = 4300, CTLW As Long = 5200, ROWH As Long = 390
    Dim frm As Form, fn As String, tb As Control, i As Integer, sv As Variant, p() As String
    Dim rs As DAO.Recordset, c As Control, x As Long, y As Long, h As Long
    Dim pageY() As Long, pgLeft As Long, pgTop As Long, sf As Control

    DeleteObj acForm, formName
    Set frm = CreateForm
    fn = frm.Name
    frm.RecordSource = recSrc
    frm.Caption = T(capKey)
    frm.DefaultView = 0
    frm.AfterInsert = afterIns
    frm.Width = 11800
    frm.Section(acDetail).Height = 10000

    Lbl fn, "", T(titleKey), 200, 100, 11000, 450, 14, True
    Btn fn, "", "btnNov", T("btnNov"), "=NovList()", 200, 650, 1800
    Btn fn, "", "btnBaraj", T("btnBaraj"), "=NajdiList()", 2100, 650, 1800
    Btn fn, "", "btnPecati", T("btnPecati"), "=PecatiList()", 4000, 650, 1800
    Btn fn, "", "btnZatvori", T("btnZatvori"), "=ZatvoriForma()", 5900, 650, 1800

    Set tb = CreateControl(fn, acTabCtl, acDetail, "", "", 200, 1200, 11400, 8600)
    tb.Name = "tabSekcii"
    Do While tb.Pages.Count < nPages
        tb.Pages.Add
    Loop
    For i = 0 To nPages - 1
        tb.Pages(i).Name = "pg" & (i + 1)
        tb.Pages(i).Caption = T(tabPrefix & (i + 1))
    Next
    pgLeft = tb.Pages(0).Left
    pgTop = tb.Pages(0).Top
    ReDim pageY(1 To nPages)
    For i = 1 To nPages
        pageY(i) = pgTop + 250
    Next
    x = pgLeft + 200

    Set rs = CurrentDb.OpenRecordset("SELECT * FROM sys_Polinja WHERE Forma='" & formName & "' ORDER BY Strana, Redosled", dbOpenSnapshot)
    Do While Not rs.EOF
        i = rs!Strana
        y = pageY(i)
        h = IIf(rs!Memo, 900, 300)
        gStep = formName & " field " & rs!Pole
        If Len(Nz(rs!Lookup, "")) > 0 Then
            Set c = CreateControl(fn, acComboBox, acDetail, "pg" & i, CStr(rs!Pole), x + LBLW, y, CTLW, h)
            MakeCombo c, rs!Lookup
        Else
            Set c = CreateControl(fn, acTextBox, acDetail, "pg" & i, CStr(rs!Pole), x + LBLW, y, CTLW, h)
            If Len(Nz(rs!Format, "")) > 0 Then c.Format = rs!Format
            If rs!Memo Then c.EnterKeyBehavior = True: c.ScrollBars = 2
        End If
        Select Case rs!Pole
            Case "Godina": c.DefaultValue = "=Year(Date())"
            Case "RedenBroj": c.DefaultValue = "=SledenBroj(""" & recSrc & """)"
            Case "VnesenOd": c.DefaultValue = "=KorisnikIme()"
            Case "VnesenoNa": c.Locked = True
        End Select
        Lbl fn, "pg" & i, rs!Natpis, x, y, LBLW - 100, 300
        pageY(i) = y + h + (ROWH - 300)
        rs.MoveNext
    Loop
    rs.Close

    For Each sv In subs
        p = Split(sv, "|")
        i = CInt(p(0))
        gStep = formName & " sub " & p(2)
        y = pageY(i) + 150
        Lbl fn, "pg" & i, T(p(1)), x, y, 10600, 300, 9, True
        Set sf = CreateControl(fn, acSubform, acDetail, "pg" & i, "", x, y + 350, CLng(p(4)), CLng(p(5)))
        sf.Name = p(3)
        sf.SourceObject = "Form." & p(2)
        sf.LinkMasterFields = pk
        sf.LinkChildFields = pk
        pageY(i) = y + 350 + CLng(p(5)) + 100
    Next

    gStep = formName & " sub Dokumenti"
    y = pageY(docPage) + 150
    Btn fn, "pg" & docPage, "btnDodadiDok", T("btnDodadiDok"), "=DodadiDokument()", x, y, 3000
    Btn fn, "pg" & docPage, "btnOtvoriDok", T("btnOtvoriDok"), "=OtvoriDokument()", x + 3100, y, 3000
    Lbl fn, "pg" & docPage, T("lblDokumenti"), x, y + 500, 9000, 300, 9, True
    Set sf = CreateControl(fn, acSubform, acDetail, "pg" & docPage, "", x, y + 850, 10600, 2600)
    sf.Name = "sfDokumenti"
    sf.SourceObject = "Form.frm_sub_Dokumenti"
    sf.LinkMasterFields = pk
    sf.LinkChildFields = pk

    gStep = formName & " save"
    SaveObjAs acForm, fn, formName
End Sub

Private Sub BuildPocetna()
    Dim frm As Form, fn As String, y As Long, q As Variant
    DeleteObj acForm, "frm_Pocetna"
    Set frm = CreateForm
    fn = frm.Name
    frm.Caption = T("pocetna")
    frm.RecordSelectors = False
    frm.NavigationButtons = False
    frm.DividingLines = False
    frm.Width = 8200
    frm.Section(acDetail).Height = 12500
    Lbl fn, "", T("hdr1"), 300, 150, 7600, 300, 9, True
    Lbl fn, "", T("hdr3"), 300, 450, 7600, 300, 9, True
    Lbl fn, "", T("pocetna"), 300, 850, 7600, 500, 16, True

    y = 1500
    Lbl fn, "", T("p_grupa1"), 300, y, 3700, 300, 9, True: y = y + 350
    Btn fn, "", "btnNov", T("p_nov"), "=OtvoriNov(""frm_Pozar"")", 300, y, 3700: y = y + 500
    Btn fn, "", "btnListovi", T("p_listovi"), "=OtvoriListovi(""frm_Pozar"")", 300, y, 3700: y = y + 500
    Btn fn, "", "btnPregled", T("p_pregled"), "=OtvoriPrasalnik(""qry_PregledPozari"")", 300, y, 3700: y = y + 500
    Btn fn, "", "btnBezDok", T("p_bezdok"), "=OtvoriPrasalnik(""qry_ListoviBezDokument"")", 300, y, 3700: y = y + 650
    Lbl fn, "", T("p_grupa2"), 300, y, 3700, 300, 9, True: y = y + 350
    Btn fn, "", "btnNov2", T("p2_nov"), "=OtvoriNov(""frm_Pozar2"")", 300, y, 3700: y = y + 500
    Btn fn, "", "btnListovi2", T("p_listovi"), "=OtvoriListovi(""frm_Pozar2"")", 300, y, 3700: y = y + 500
    Btn fn, "", "btnPregled2", T("p_pregled"), "=OtvoriPrasalnik(""qry_P2_Pregled"")", 300, y, 3700: y = y + 500
    Btn fn, "", "btnBezDok2", T("p_bezdok"), "=OtvoriPrasalnik(""qry_P2_ListoviBezDokument"")", 300, y, 3700: y = y + 650
    Lbl fn, "", T("p_postavki"), 300, y, 3700, 300, 9, True: y = y + 350
    Btn fn, "", "btnBaza", T("p_baza"), "=IzberiBaza()", 300, y, 3700: y = y + 500
    Btn fn, "", "btnPapka", T("p_papka"), "=IzberiPapka()", 300, y, 3700: y = y + 650
    Btn fn, "", "btnIzlez", T("p_izlez"), "=Izlez()", 300, y, 3700

    y = 1500
    Lbl fn, "", T("p_stat"), 4300, y, 3600, 300, 9, True: y = y + 350
    For Each q In Array("qry_Stat_PoGodinaMesec", "qry_Stat_PoOpstina", "qry_Stat_PoPricina", "qry_Stat_PoObjekt", _
                        "qry_Stat_Teskotii", "qry_Stat_Ucesnici", "qry_Stat_PotrosenoSredstva")
        Btn fn, "", "btn_" & q, T(CStr(q)), "=OtvoriPrasalnik(""" & q & """)", 4300, y, 3600
        y = y + 500
    Next
    y = y + 150
    Lbl fn, "", T("p2_stat"), 4300, y, 3600, 300, 9, True: y = y + 350
    For Each q In Array("qry_P2_Stat_PoGodinaMesec", "qry_P2_Stat_PoOpstina", "qry_P2_Stat_Pricini", "qry_P2_Stat_PoTip", _
                        "qry_P2_Stat_Steta", "qry_P2_Stat_Zemjodelski", "qry_P2_Stat_Sumi", "qry_P2_Stat_Angazman")
        Btn fn, "", "btn_" & q, T(CStr(q)), "=OtvoriPrasalnik(""" & q & """)", 4300, y, 3600
        y = y + 500
    Next
    SaveObjAs acForm, fn, "frm_Pocetna"
End Sub

Private Function RptBox(ByVal rn As String, ByVal src As String, ByVal x As Long, ByVal y As Long, ByVal w As Long, _
                        ByVal nm As String) As Control
    Dim c As Control
    Set c = CreateReportControl(rn, acTextBox, acDetail, "", "", x, y, w, 260)
    c.Name = nm
    c.ControlSource = src
    c.FontSize = 8
    c.CanGrow = True
    c.BorderStyle = 0
    Set RptBox = c
End Function

Private Function RptLbl(ByVal rn As String, ByVal cap As String, ByVal x As Long, ByVal y As Long, ByVal w As Long, _
                        Optional ByVal sz As Integer = 8, Optional ByVal bold As Boolean = False) As Control
    Dim l As Control
    Set l = CreateReportControl(rn, acLabel, acDetail, "", "", x, y, w, IIf(sz > 9, 360, 260))
    l.Caption = cap
    l.FontSize = sz
    l.FontBold = bold
    Set RptLbl = l
End Function

' Generic print report: header, all sys_Polinja fields of formName in 2 columns, text blocks "labelKey|=expr", signatures.
Private Sub BuildReport(ByVal rptName As String, ByVal formName As String, ByVal recSrc As String, ByVal titleKey As String, _
                        ByVal blocks As Variant)
    Const COLW As Long = 5300, LW As Long = 2800, CW As Long = 2450, RH As Long = 270
    Dim rpt As Report, rn As String, rs As DAO.Recordset, n As Long, half As Long, i As Long, bv As Variant, p() As String
    Dim x As Long, y As Long, y0 As Long, src As String, c As Control, f As String

    DeleteObj acReport, rptName
    Set rpt = CreateReport
    rn = rpt.Name
    rpt.RecordSource = recSrc
    rpt.Caption = T(titleKey)
    rpt.Width = 10700
    On Error Resume Next
    rpt.Printer.LeftMargin = 567: rpt.Printer.RightMargin = 567
    rpt.Printer.TopMargin = 567: rpt.Printer.BottomMargin = 567
    On Error GoTo 0

    RptLbl rn, T("hdr1"), 0, 0, 8000, 8, True
    RptLbl rn, T("hdr2"), 0, 260, 8000, 8, True
    RptLbl rn, T("hdr3"), 0, 520, 8000, 8, True
    RptLbl rn, T(titleKey), 0, 900, 10600, 12, True
    RptLbl rn, T("r_reden"), 6500, 1300, 2200, 8, True
    RptBox rn, "=[RedenBroj] & "" / "" & [Godina]", 8700, 1300, 1900, "r_hdrBroj"

    n = DCount("*", "sys_Polinja", "Forma='" & formName & "'")
    half = (n + 1) \ 2
    y0 = 1700
    Set rs = CurrentDb.OpenRecordset("SELECT * FROM sys_Polinja WHERE Forma='" & formName & "' ORDER BY Strana, Redosled", dbOpenSnapshot)
    i = 0
    Do While Not rs.EOF
        f = rs!Pole
        gStep = rptName & " field " & f
        x = IIf(i < half, 0, COLW + 100)
        y = y0 + (i Mod half) * RH
        If Len(Nz(rs!Lookup, "")) > 0 Then
            src = "=IIf(IsNull([" & f & "]),Null,[" & f & "] & "" - "" & DLookUp(""Naziv"",""" & rs!Lookup & """,""Sifra="" & [" & f & "]))"
        Else
            src = f
        End If
        RptLbl rn, rs!Natpis, x, y, LW
        Set c = RptBox(rn, src, x + LW, y, CW, "r_" & f)
        If Len(Nz(rs!Format, "")) > 0 Then c.Format = rs!Format
        c.CanGrow = False
        i = i + 1
        rs.MoveNext
    Loop
    rs.Close

    y = y0 + half * RH + 200
    gStep = rptName & " lists"
    i = 0
    For Each bv In blocks
        p = Split(bv, "|")
        RptLbl rn, T(p(0)), 0, y, 10600, 8, True
        RptBox rn, p(1), 0, y + RH, 10600, "r_blok" & i
        y = y + 2 * RH + 100
        i = i + 1
    Next
    y = y + 300

    RptLbl rn, T("r_datum"), 0, y, 800, 8, True
    Set c = RptBox(rn, "DatumNaListot", 800, y, 1500, "r_sigDatum")
    c.Format = "dd.mm.yyyy"
    RptLbl rn, T("r_komandir"), 2600, y, 1500, 8, True
    RptBox rn, "KomandirNaCeta", 4100, y, 2000, "r_sigKomandir"
    RptLbl rn, T("r_mp"), 6300, y, 500, 8, True
    RptLbl rn, T("r_komandant"), 7000, y, 1200, 8, True
    RptBox rn, "Komandant", 8200, y, 2400, "r_sigKomandant"

    rpt.Section(acDetail).Height = y + 600
    rpt.Section(acDetail).ForceNewPage = 2
    gStep = rptName & " save"
    SaveObjAs acReport, rn, rptName
End Sub

Private Sub SetStartup()
    Dim db As DAO.Database
    Set db = CurrentDb
    SetDbProp db, "StartUpForm", dbText, "frm_Pocetna"
    SetDbProp db, "AppTitle", dbText, T("app_title")
    Application.RefreshTitleBar
End Sub

Private Sub SetDbProp(db As DAO.Database, ByVal nm As String, ByVal typ As Integer, ByVal v As Variant)
    On Error Resume Next
    db.Properties(nm) = v
    If Err.Number <> 0 Then
        Err.Clear
        db.Properties.Append db.CreateProperty(nm, typ, v)
    End If
End Sub
