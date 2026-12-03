Attribute VB_Name = "MonigasStarter"
Option Explicit

' Starter code, not tested in desktop Excel. No external calls, no auto-run.
Public Sub RecalcularConciliacion()
    On Error GoTo Fallo
    Dim ws As Worksheet
    Set ws = ThisWorkbook.Worksheets("Conciliacion")
    ws.Calculate
    MsgBox "Conciliacion recalculada. Revise las filas con datos pendientes.", vbInformation
    Exit Sub
Fallo:
    MsgBox "Error " & Err.Number & ": " & Err.Description, vbExclamation
End Sub

Public Sub ExportarConciliacionPDF()
    On Error GoTo Fallo
    Dim destino As Variant
    destino = Application.GetSaveAsFilename(InitialFileName:="Monigas_conciliacion.pdf", FileFilter:="PDF (*.pdf), *.pdf")
    If VarType(destino) = vbBoolean Then Exit Sub
    ThisWorkbook.Worksheets("Conciliacion").ExportAsFixedFormat Type:=xlTypePDF, Filename:=CStr(destino), IgnorePrintAreas:=False, OpenAfterPublish:=False
    Exit Sub
Fallo:
    MsgBox "Error " & Err.Number & ": " & Err.Description, vbExclamation
End Sub
