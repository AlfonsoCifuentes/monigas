Attribute VB_Name = "ModMonigasLog"
Option Explicit

' =============================================================================
' Modulo: ModMonigasLog
' Proposito: Registro estructurado de ejecuciones, tiempos y errores en hoja Log.
' Seguridad: Sin auto-run, sin llamadas externas, sin cambios de configuracion.
' =============================================================================

Public Sub RegistrarLog( _
    ByVal procedimiento As String, _
    ByVal estado As String, _
    ByVal filasProcesadas As Long, _
    ByVal duracionSeg As Double, _
    ByVal detalle As String)

    On Error Resume Next
    Dim ws As Worksheet
    Dim lo As ListObject
    Dim nuevaFila As ListRow

    Set ws = ThisWorkbook.Worksheets("Log")
    If ws Is Nothing Then Exit Sub

    If ws.ListObjects.Count > 0 Then
        Set lo = ws.ListObjects("tblLog")
        Set nuevaFila = lo.ListRows.Add
        With nuevaFila.Range
            .Cells(1, 1).Value = Format$(Now, "yyyy-mm-dd\THH:nn:ss") & " (local)"
            .Cells(1, 2).Value = procedimiento
            .Cells(1, 3).Value = estado
            .Cells(1, 4).Value = filasProcesadas
            .Cells(1, 5).Value = Round(duracionSeg, 3)
            .Cells(1, 6).Value = detalle
        End With
    Else
        Dim nextRow As Long
        nextRow = ws.Cells(ws.Rows.Count, 1).End(xlUp).Row + 1
        ws.Cells(nextRow, 1).Value = Format$(Now, "yyyy-mm-dd\THH:nn:ss") & " (local)"
        ws.Cells(nextRow, 2).Value = procedimiento
        ws.Cells(nextRow, 3).Value = estado
        ws.Cells(nextRow, 4).Value = filasProcesadas
        ws.Cells(nextRow, 5).Value = Round(duracionSeg, 3)
        ws.Cells(nextRow, 6).Value = detalle
    End If
End Sub

Public Function DuracionDesde(ByVal tInicio As Double) As Double
    Dim tFin As Double
    tFin = Timer
    If tFin < tInicio Then
        DuracionDesde = (86400# - tInicio) + tFin
    Else
        DuracionDesde = tFin - tInicio
    End If
End Function
