Attribute VB_Name = "ModMonigasImport"
Option Explicit

' =============================================================================
' Modulo: ModMonigasImport
' Proposito: Importacion controlada de CSV agregado a tblConciliacion y
'            actualizacion de conexiones Power Query existentes.
' Seguridad: El usuario selecciona o confirma la ruta local. Sin red ni auto-run.
' =============================================================================

Public Sub ImportarConciliacionCSV()
    Dim t0 As Double
    t0 = Timer

    On Error GoTo Fallo

    Dim ruta As Variant
    ruta = Application.GetOpenFilename( _
        FileFilter:="Archivos CSV (*.csv), *.csv", _
        Title:="Seleccione el CSV agregado de conciliacion (conciliacion_ventana.csv)")

    If VarType(ruta) = vbBoolean Then
        RegistrarLog "ImportarConciliacionCSV", "CANCELADO", 0, DuracionDesde(t0), "Seleccion cancelada por el usuario."
        Exit Sub
    End If

    Dim wsCon As Worksheet
    Dim lo As ListObject
    Set wsCon = ThisWorkbook.Worksheets("Conciliacion")
    Set lo = wsCon.ListObjects("tblConciliacion")

    Dim fNum As Integer
    Dim linea As String
    Dim campos() As String
    Dim esperado As Variant
    Dim i As Long
    Dim filas As Collection
    Set filas = New Collection

    esperado = Array("operational_date", "station_id", "tank_id", "product_id", _
                     "capacity_l", "opening_l", "deliveries_l", "sales_l", _
                     "adjustments_l", "measured_l", "temperature_c", _
                     "quality_status", "equipment_status")

    fNum = FreeFile
    Open CStr(ruta) For Input As #fNum

    If EOF(fNum) Then
        Close #fNum
        Err.Raise vbObjectError + 1001, "ImportarConciliacionCSV", "El archivo CSV esta vacio."
    End If

    Line Input #fNum, linea
    campos = Split(Replace(linea, vbCr, ""), ",")
    If UBound(campos) < UBound(esperado) Then
        Close #fNum
        Err.Raise vbObjectError + 1002, "ImportarConciliacionCSV", "Cabecera CSV incompleta; revise el contrato de columnas."
    End If

    For i = LBound(esperado) To UBound(esperado)
        If LCase$(Trim$(campos(i))) <> esperado(i) Then
            Close #fNum
            Err.Raise vbObjectError + 1003, "ImportarConciliacionCSV", _
                "Columna inesperada en posicion " & (i + 1) & ": se esperaba '" & esperado(i) & "'."
        End If
    Next i

    Do While Not EOF(fNum)
        Line Input #fNum, linea
        linea = Trim$(Replace(linea, vbCr, ""))
        If Len(linea) > 0 Then
            filas.Add Split(linea, ",")
        End If
    Loop
    Close #fNum

    If filas.Count = 0 Then
        Err.Raise vbObjectError + 1004, "ImportarConciliacionCSV", "El archivo CSV no contiene filas de datos."
    End If

    Application.ScreenUpdating = False
    Application.Calculation = xlCalculationManual

    ' Vaciar datos previos conservando encabezados y formulas
    If Not lo.DataBodyRange Is Nothing Then
        lo.DataBodyRange.Delete
    End If

    Dim matriz() As Variant
    ReDim matriz(1 To filas.Count, 1 To 13)
    Dim r As Long
    Dim rowArr As Variant
    For r = 1 To filas.Count
        rowArr = filas(r)
        For i = 0 To 12
            If i <= UBound(rowArr) Then
                If Trim$(rowArr(i)) = "" Then
                    matriz(r, i + 1) = Empty
                ElseIf i >= 4 And i <= 10 And IsNumeric(rowArr(i)) Then
                    matriz(r, i + 1) = CDbl(rowArr(i))
                Else
                    matriz(r, i + 1) = Trim$(rowArr(i))
                End If
            Else
                matriz(r, i + 1) = Empty
            End If
        Next i
    Next r

    wsCon.Range(wsCon.Cells(2, 1), wsCon.Cells(1 + filas.Count, 13)).Value = matriz
    lo.Resize wsCon.Range(wsCon.Cells(1, 1), wsCon.Cells(1 + filas.Count, 18))

    ' Restaurar formulas de balance diario sin convertir nulos en cero
    Dim fRow As Long
    For fRow = 2 To 1 + filas.Count
        wsCon.Cells(fRow, 14).Formula = "=IF(AND(L" & fRow & "=""VALID_INPUT"",COUNT(F" & fRow & ":J" & fRow & ")=5),F" & fRow & "+G" & fRow & "-H" & fRow & "+I" & fRow & ","""")"
        wsCon.Cells(fRow, 15).Formula = "=IF(ISNUMBER(N" & fRow & "),J" & fRow & "-N" & fRow & ","""")"
        wsCon.Cells(fRow, 16).Formula = "=IF(ISNUMBER(O" & fRow & "),ABS(O" & fRow & "),"""")"
        wsCon.Cells(fRow, 17).Formula = "=IF(AND(ISNUMBER(N" & fRow & "),N" & fRow & ">0),O" & fRow & "/N" & fRow & ","""")"
        wsCon.Cells(fRow, 18).Formula = "=IF(NOT(ISNUMBER(O" & fRow & ")),""REVISAR DATOS"",IF(OR(P" & fRow & ">=Configuracion!$B$2,AND(ISNUMBER(Q" & fRow & "),ABS(Q" & fRow & ")>=Configuracion!$B$3)),""INVESTIGAR"",""SIN ALERTA""))"
    Next fRow

    Application.Calculation = xlCalculationAutomatic
    Application.CalculateFull
    Application.ScreenUpdating = True

    RegistrarLog "ImportarConciliacionCSV", "OK", filas.Count, DuracionDesde(t0), "Importado desde " & CStr(ruta)
    MsgBox "Importacion completada: " & filas.Count & " filas cargadas en tblConciliacion.", vbInformation
    Exit Sub

Fallo:
    On Error Resume Next
    If fNum > 0 Then Close #fNum
    Application.Calculation = xlCalculationAutomatic
    Application.ScreenUpdating = True
    RegistrarLog "ImportarConciliacionCSV", "ERROR", 0, DuracionDesde(t0), "Err " & Err.Number & ": " & Err.Description
    MsgBox "Error en importacion (" & Err.Number & "): " & Err.Description, vbExclamation
End Sub

Public Sub ActualizarConexionesPQ()
    Dim t0 As Double
    t0 = Timer
    On Error GoTo Fallo

    ThisWorkbook.RefreshAll
    Application.CalculateUntilAsyncQueriesDone
    RegistrarLog "ActualizarConexionesPQ", "OK", 0, DuracionDesde(t0), "RefreshAll ejecutado sobre conexiones y tablas dinamicas."
    MsgBox "Conexiones y tablas dinamicas actualizadas.", vbInformation
    Exit Sub

Fallo:
    RegistrarLog "ActualizarConexionesPQ", "ERROR", 0, DuracionDesde(t0), "Err " & Err.Number & ": " & Err.Description
    MsgBox "Error al actualizar conexiones (" & Err.Number & "): " & Err.Description, vbExclamation
End Sub
