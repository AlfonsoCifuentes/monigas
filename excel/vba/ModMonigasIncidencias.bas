Attribute VB_Name = "ModMonigasIncidencias"
Option Explicit

' =============================================================================
' Modulo: ModMonigasIncidencias
' Proposito: Alta idempotente de incidencias a partir de filas en estado
'            INVESTIGAR en tblConciliacion. Nunca diagnostica fuga confirmada.
' =============================================================================

Public Sub RegistrarIncidenciasIdempotente()
    Dim t0 As Double
    t0 = Timer
    On Error GoTo Fallo

    Dim wsCon As Worksheet
    Dim wsInc As Worksheet
    Dim loCon As ListObject
    Dim loInc As ListObject
    Set wsCon = ThisWorkbook.Worksheets("Conciliacion")
    Set wsInc = ThisWorkbook.Worksheets("Incidencias")
    Set loCon = wsCon.ListObjects("tblConciliacion")
    Set loInc = wsInc.ListObjects("tblIncidencias")

    ' 1. Cargar claves existentes en un diccionario (sin librerias externas: Collection)
    Dim existentes As Collection
    Set existentes = New Collection

    Dim r As Long
    Dim claveExist As String
    Dim maxNum As Long
    maxNum = 0

    If Not loInc.DataBodyRange Is Nothing Then
        For r = 1 To loInc.DataBodyRange.Rows.Count
            claveExist = Trim$(CStr(loInc.DataBodyRange.Cells(r, 2).Value))
            If Len(claveExist) > 0 Then
                On Error Resume Next
                existentes.Add True, claveExist
                On Error GoTo Fallo
            End If
            Dim idTxt As String
            idTxt = CStr(loInc.DataBodyRange.Cells(r, 1).Value)
            If Left$(idTxt, 8) = "INC-XLS-" And IsNumeric(Mid$(idTxt, 9)) Then
                If CLng(Mid$(idTxt, 9)) > maxNum Then maxNum = CLng(Mid$(idTxt, 9))
            End If
        Next r
    End If

    ' 2. Recorrer tblConciliacion y dar de alta solo las excepciones no registradas
    Dim nuevas As Long
    Dim omitidas As Long
    Dim totalCon As Long
    nuevas = 0
    omitidas = 0

    Application.ScreenUpdating = False

    If Not loCon.DataBodyRange Is Nothing Then
        totalCon = loCon.DataBodyRange.Rows.Count
        For r = 1 To totalCon
            If CStr(loCon.DataBodyRange.Cells(r, 18).Value) = "INVESTIGAR" Then
                Dim fechaUtc As String
                Dim estacion As String
                Dim deposito As String
                Dim desvL As Double
                Dim clave As String

                fechaUtc = Format$(loCon.DataBodyRange.Cells(r, 1).Value, "yyyy-mm-dd")
                estacion = CStr(loCon.DataBodyRange.Cells(r, 2).Value)
                deposito = CStr(loCon.DataBodyRange.Cells(r, 3).Value)
                desvL = CDbl(loCon.DataBodyRange.Cells(r, 15).Value)
                clave = fechaUtc & "|" & deposito & "|INVESTIGAR"

                If Not ExisteClave(existentes, clave) Then
                    maxNum = maxNum + 1
                    Dim nuevaFila As ListRow
                    Set nuevaFila = loInc.ListRows.Add
                    With nuevaFila.Range
                        .Cells(1, 1).Value = "INC-XLS-" & Format$(maxNum, "0000")
                        .Cells(1, 2).Value = clave
                        .Cells(1, 3).Value = fechaUtc
                        .Cells(1, 4).Value = estacion
                        .Cells(1, 5).Value = deposito
                        .Cells(1, 6).Value = desvL
                        .Cells(1, 7).Value = "DESVIACION_DIARIA"
                        If desvL < 0 Then
                            .Cells(1, 8).Value = "Deficit observado: revisar ventas, recepciones y sonda (no diagnostico de fuga)"
                        Else
                            .Cells(1, 8).Value = "Superavit observado: revisar descarga no registrada o ajuste"
                        End If
                        If Abs(desvL) >= 500 Then
                            .Cells(1, 9).Value = "Alta"
                        Else
                            .Cells(1, 9).Value = "Media"
                        End If
                        .Cells(1, 10).Value = "Abierta"
                        .Cells(1, 11).Value = "Pendiente asignar"
                        .Cells(1, 12).Value = Format$(Now, "yyyy-mm-dd\THH:nn:ss")
                        .Cells(1, 13).Value = "Alta automatica idempotente desde VBA"
                    End With
                    existentes.Add True, clave
                    nuevas = nuevas + 1
                Else
                    omitidas = omitidas + 1
                End If
            End If
        Next r
    End If

    Application.ScreenUpdating = True

    RegistrarLog "RegistrarIncidenciasIdempotente", "OK", nuevas, DuracionDesde(t0), _
        "Nuevas=" & nuevas & "; YaExistentesOmitidas=" & omitidas
    MsgBox "Registro de incidencias completado." & vbCrLf & _
           "Nuevas creadas: " & nuevas & vbCrLf & _
           "Duplicadas omitidas (idempotencia): " & omitidas, vbInformation
    Exit Sub

Fallo:
    Application.ScreenUpdating = True
    RegistrarLog "RegistrarIncidenciasIdempotente", "ERROR", 0, DuracionDesde(t0), "Err " & Err.Number & ": " & Err.Description
    MsgBox "Error al registrar incidencias (" & Err.Number & "): " & Err.Description, vbExclamation
End Sub

Private Function ExisteClave(ByVal col As Collection, ByVal clave As String) As Boolean
    On Error GoTo NoExiste
    Dim v As Variant
    v = col(clave)
    ExisteClave = True
    Exit Function
NoExiste:
    ExisteClave = False
End Function
