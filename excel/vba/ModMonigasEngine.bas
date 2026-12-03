Attribute VB_Name = "ModMonigasEngine"
Option Explicit

' =============================================================================
' Modulo: ModMonigasEngine
' Proposito: Validacion de calidad, recalculo completo y actualizacion de
'            tablas dinamicas en Monigas.
' =============================================================================

Public Sub ValidarYRecalcular()
    Dim t0 As Double
    t0 = Timer
    On Error GoTo Fallo

    Dim wsCon As Worksheet
    Dim lo As ListObject
    Dim r As Long
    Dim nFilas As Long
    Dim nRevisar As Long
    Dim nInvestigar As Long
    Dim nErroresFormula As Long

    Set wsCon = ThisWorkbook.Worksheets("Conciliacion")
    Set lo = wsCon.ListObjects("tblConciliacion")

    Application.ScreenUpdating = False
    Application.CalculateFull

    If Not lo.DataBodyRange Is Nothing Then
        nFilas = lo.DataBodyRange.Rows.Count
        For r = 1 To nFilas
            Dim valEstado As Variant
            valEstado = lo.DataBodyRange.Cells(r, 18).Value
            If IsError(valEstado) Then
                nErroresFormula = nErroresFormula + 1
            ElseIf CStr(valEstado) = "REVISAR DATOS" Then
                nRevisar = nRevisar + 1
            ElseIf CStr(valEstado) = "INVESTIGAR" Then
                nInvestigar = nInvestigar + 1
            End If
        Next r
    End If

    ' Actualizar tablas dinamicas en Dashboard
    Dim wsDash As Worksheet
    Dim pt As PivotTable
    Set wsDash = ThisWorkbook.Worksheets("Dashboard")
    For Each pt In wsDash.PivotTables
        pt.RefreshTable
    Next pt

    Application.ScreenUpdating = True

    Dim resumen As String
    resumen = "Filas=" & nFilas & "; Revisar=" & nRevisar & "; Investigar=" & nInvestigar & "; ErroresFormula=" & nErroresFormula

    If nErroresFormula > 0 Then
        RegistrarLog "ValidarYRecalcular", "AVISO", nFilas, DuracionDesde(t0), resumen
        MsgBox "Recalculo completado con " & nErroresFormula & " errores de formula. Revise la hoja Conciliacion.", vbExclamation
    Else
        RegistrarLog "ValidarYRecalcular", "OK", nFilas, DuracionDesde(t0), resumen
        MsgBox "Validacion y recalculo completados." & vbCrLf & resumen, vbInformation
    End If
    Exit Sub

Fallo:
    Application.ScreenUpdating = True
    RegistrarLog "ValidarYRecalcular", "ERROR", 0, DuracionDesde(t0), "Err " & Err.Number & ": " & Err.Description
    MsgBox "Error en validacion (" & Err.Number & "): " & Err.Description, vbExclamation
End Sub
