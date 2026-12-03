Attribute VB_Name = "ModMonigasInforme"
Option Explicit

' =============================================================================
' Modulo: ModMonigasInforme
' Proposito: Exportacion controlada de la hoja Informe a PDF con destino
'            elegido explicitamente por el usuario y registro en Log.
' =============================================================================

Public Sub ExportarInformePDF()
    Dim t0 As Double
    t0 = Timer
    On Error GoTo Fallo

    Dim wsInf As Worksheet
    Set wsInf = ThisWorkbook.Worksheets("Informe")

    Dim fechaCorte As String
    fechaCorte = CStr(ThisWorkbook.Worksheets("Configuracion").Range("B4").Value)
    If Len(Trim$(fechaCorte)) = 0 Then fechaCorte = Format$(Date, "yyyy-mm-dd")

    Dim nombreSugerido As String
    nombreSugerido = "Monigas_Informe_" & Replace(fechaCorte, "/", "-") & ".pdf"

    Dim destino As Variant
    destino = Application.GetSaveAsFilename( _
        InitialFileName:=nombreSugerido, _
        FileFilter:="PDF (*.pdf), *.pdf", _
        Title:="Guardar informe operativo Monigas en PDF")

    If VarType(destino) = vbBoolean Then
        RegistrarLog "ExportarInformePDF", "CANCELADO", 0, DuracionDesde(t0), "Exportacion cancelada por el usuario."
        Exit Sub
    End If

    wsInf.Calculate
    wsInf.ExportAsFixedFormat _
        Type:=xlTypePDF, _
        Filename:=CStr(destino), _
        Quality:=xlQualityStandard, _
        IncludeDocProperties:=True, _
        IgnorePrintAreas:=False, _
        OpenAfterPublish:=False

    RegistrarLog "ExportarInformePDF", "OK", 1, DuracionDesde(t0), "PDF exportado en " & CStr(destino)
    MsgBox "Informe PDF generado correctamente en:" & vbCrLf & CStr(destino), vbInformation
    Exit Sub

Fallo:
    RegistrarLog "ExportarInformePDF", "ERROR", 0, DuracionDesde(t0), "Err " & Err.Number & ": " & Err.Description
    MsgBox "Error al exportar PDF (" & Err.Number & "): " & Err.Description, vbExclamation
End Sub
