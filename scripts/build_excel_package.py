#!/usr/bin/env python3
"""Build P0 operational Excel workbook (excel/Monigas_operativo.xlsx) via desktop Excel COM.

Rules enforced:
- Reads database/monigas.sqlite in read-only mode (mode=ro). Never modifies original data.
- Never reads or exports data/ground-truth/.
- Copies excel/Monigas_inicio.xlsx as base; never overwrites original.
- Does not modify global Office security or fake .xlsm extensions.
- Exports a real sample PDF from Excel COM to verify print layout and calculations.
"""
from __future__ import annotations

import csv
import datetime as dt
import shutil
import sqlite3
from pathlib import Path

import win32com.client as win32

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "database" / "monigas.sqlite"
DERIVED_DIR = ROOT / "data" / "derived" / "excel"
TEMPLATE_XLSX = ROOT / "excel" / "Monigas_inicio.xlsx"
OUTPUT_XLSX = ROOT / "excel" / "Monigas_operativo.xlsx"
OUTPUT_PDF = ROOT / "excel" / "Informe_Monigas_muestra.pdf"


def export_excel_csvs() -> dict[str, list[list]]:
    """Export filtered operational datasets from read-only SQLite (no ground-truth)."""
    DERIVED_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)

    # 1. Operational window: 4 stations (E001-E004), last 60 days (2026-10-04 to 2026-12-02) = 960 tank-days
    q_concil = """
    SELECT
        b.operational_date,
        b.station_id,
        b.tank_id,
        b.product_id,
        b.capacity_l,
        b.opening_l,
        b.deliveries_l,
        b.sales_l,
        b.adjustments_l,
        b.measured_l,
        ROUND(b.temperature_c, 2) AS temperature_c,
        b.quality_status,
        b.equipment_status
    FROM v_daily_baseline b
    WHERE b.station_id IN ('E001', 'E002', 'E003', 'E004')
      AND b.operational_date BETWEEN '2026-10-04' AND '2026-12-02'
    ORDER BY b.operational_date, b.tank_id
    """
    cur = con.execute(q_concil)
    concil_headers = [c[0] for c in cur.description]
    concil_rows = [list(r) for r in cur.fetchall()]
    with (DERIVED_DIR / "conciliacion_ventana.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(concil_headers)
        w.writerows(concil_rows)

    # 2. Quality queue: all REVIEW_DATA rows across the 48-station network in the last 180 days
    q_quality = """
    SELECT
        b.operational_date,
        b.station_id,
        b.tank_id,
        b.product_id,
        b.opening_count,
        b.closing_count,
        b.sales_count,
        b.sales_unique,
        b.delivery_count,
        b.delivery_unique,
        b.date_errors,
        b.late_count,
        b.equipment_status,
        TRIM(
            CASE WHEN b.opening_count <> 1 THEN 'Apertura ausente/duplicada; ' ELSE '' END ||
            CASE WHEN b.closing_count <> 1 THEN 'Cierre ausente/duplicado; ' ELSE '' END ||
            CASE WHEN b.sales_count <> 6 THEN 'Lotes ventas <> 6; ' ELSE '' END ||
            CASE WHEN b.sales_count <> b.sales_unique THEN 'Ventas duplicadas; ' ELSE '' END ||
            CASE WHEN b.delivery_count <> b.delivery_unique THEN 'Recepcion duplicada; ' ELSE '' END ||
            CASE WHEN b.date_errors > 0 THEN 'Fecha operativa incoherente; ' ELSE '' END ||
            CASE WHEN b.equipment_status <> 'online' THEN 'Equipo ' || b.equipment_status || '; ' ELSE '' END ||
            CASE WHEN b.opening_l IS NOT NULL AND (b.opening_l < 0 OR b.opening_l > b.capacity_l) THEN 'Apertura fuera de rango; ' ELSE '' END ||
            CASE WHEN b.measured_l IS NOT NULL AND (b.measured_l < 0 OR b.measured_l > b.capacity_l) THEN 'Cierre fuera de rango; ' ELSE '' END
        ) AS motivo_calidad
    FROM v_daily_baseline b
    WHERE b.quality_status = 'REVIEW_DATA'
      AND b.operational_date BETWEEN '2026-06-06' AND '2026-12-02'
    ORDER BY b.operational_date DESC, b.station_id, b.tank_id
    """
    cur = con.execute(q_quality)
    quality_headers = [c[0] for c in cur.description]
    quality_rows = [list(r) for r in cur.fetchall()]
    with (DERIVED_DIR / "calidad_cola.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(quality_headers)
        w.writerows(quality_rows)

    # 3. Network station summary (48 stations, last 90 days) for Power Query / reporting
    q_stations = """
    SELECT
        s.station_id,
        s.name AS station_name,
        s.region,
        s.station_type,
        COUNT(*) AS tank_days,
        SUM(CASE WHEN b.quality_status = 'VALID_INPUT' THEN 1 ELSE 0 END) AS valid_days,
        SUM(CASE WHEN b.quality_status = 'REVIEW_DATA' THEN 1 ELSE 0 END) AS review_days,
        SUM(CASE WHEN b.quality_status = 'VALID_INPUT' THEN b.sales_l ELSE 0 END) AS total_sales_l,
        SUM(CASE WHEN b.deviation_l IS NOT NULL THEN b.deviation_l ELSE 0 END) AS net_deviation_l,
        SUM(CASE WHEN b.deviation_l IS NOT NULL THEN ABS(b.deviation_l) ELSE 0 END) AS abs_deviation_l,
        MAX(CASE WHEN b.deviation_l IS NOT NULL THEN ABS(b.deviation_l) ELSE 0 END) AS max_abs_deviation_l,
        SUM(CASE WHEN b.deviation_l IS NOT NULL AND ABS(b.deviation_l) >= 100 THEN 1 ELSE 0 END) AS alert_days_100l
    FROM v_daily_baseline b
    JOIN stations s ON s.station_id = b.station_id
    WHERE b.operational_date BETWEEN '2026-09-04' AND '2026-12-02'
    GROUP BY s.station_id, s.name, s.region, s.station_type
    ORDER BY abs_deviation_l DESC
    """
    cur = con.execute(q_stations)
    station_headers = [c[0] for c in cur.description]
    station_rows = [list(r) for r in cur.fetchall()]
    with (DERIVED_DIR / "resumen_estaciones_90d.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(station_headers)
        w.writerows(station_rows)

    con.close()
    return {
        "concil_headers": concil_headers,
        "concil_rows": concil_rows,
        "quality_headers": quality_headers,
        "quality_rows": quality_rows,
        "station_headers": station_headers,
        "station_rows": station_rows,
    }


def _to_excel_val(v):
    return "" if v is None else v


def _style_header_row(ws, row: int, col_start: int, col_end: int) -> None:
    rng = ws.Range(ws.Cells(row, col_start), ws.Cells(row, col_end))
    rng.Font.Bold = True
    rng.Font.Color = 0xFFFFFF
    rng.Interior.Color = 0x3B2B1E  # dark slate-navy (BGR)
    rng.HorizontalAlignment = -4108  # xlCenter


def build_workbook(data: dict) -> dict:
    """Build excel/Monigas_operativo.xlsx using desktop Excel COM."""
    if OUTPUT_XLSX.exists():
        OUTPUT_XLSX.unlink()
    shutil.copy2(TEMPLATE_XLSX, OUTPUT_XLSX)

    excel = win32.DispatchEx("Excel.Application")
    excel.Visible = False
    excel.DisplayAlerts = False
    excel.ScreenUpdating = False

    stats = {"errors_found": [], "sheets": [], "pdf_exported": False}

    try:
        wb = excel.Workbooks.Open(str(OUTPUT_XLSX.resolve()))

        # Ensure all 7 sheets exist in desired order
        desired = ["Configuracion", "Conciliacion", "Calidad", "Incidencias", "Informe", "Dashboard", "Log"]
        existing = [s.Name for s in wb.Worksheets]
        for name in desired:
            if name not in existing:
                ws_new = wb.Worksheets.Add(After=wb.Worksheets(wb.Worksheets.Count))
                ws_new.Name = name

        # Reorder sheets cleanly
        for idx, name in enumerate(desired, start=1):
            ws = wb.Worksheets(name)
            ws.Move(Before=wb.Worksheets(idx))

        # --- 1. Configuracion ---
        ws_cfg = wb.Worksheets("Configuracion")
        ws_cfg.Cells.Clear()
        cfg_rows = [
            ["Parametro", "Valor", "Unidad / Tipo", "Descripcion operativa"],
            ["Umbral diario ilustrativo (L)", 100, "L", "Umbral absoluto de demostracion (no regulatorio) para marcar INVESTIGAR"],
            ["Umbral porcentaje ilustrativo", 0.015, "%", "Umbral porcentual de demostracion (1,5 % sobre teorico positivo)"],
            ["Fecha corte UTC", "2026-12-02", "YYYY-MM-DD", "Ultima fecha operativa cargada del dataset sintetico"],
            ["Ventana operativa", "2026-10-04 a 2026-12-02", "60 dias", "4 estaciones (E001-E004), 16 depositos = 960 deposito-dias"],
            ["Ruta CSV Conciliacion", str((DERIVED_DIR / "conciliacion_ventana.csv").resolve()), "Ruta local", "Origen CSV agregado para importacion/actualizacion VBA o Power Query"],
            ["Ruta CSV Calidad", str((DERIVED_DIR / "calidad_cola.csv").resolve()), "Ruta local", "Cola de registros REVIEW_DATA de los ultimos 180 dias"],
            ["Dataset", "Sintetico / UTC", "Aviso", "Datos 100 % sinteticos; sin verdad de referencia (ground-truth)"],
            ["Uso", "No regulatorio", "Aviso", "Ninguna desviacion equivale a fuga confirmada; requiere investigacion"],
        ]
        ws_cfg.Range(ws_cfg.Cells(1, 1), ws_cfg.Cells(len(cfg_rows), 4)).Value = cfg_rows
        _style_header_row(ws_cfg, 1, 1, 4)
        ws_cfg.Cells(2, 2).NumberFormat = "#,##0"
        ws_cfg.Cells(3, 2).NumberFormat = "0.0%"
        ws_cfg.Columns("A:D").AutoFit()

        # --- 2. Conciliacion ---
        ws_con = wb.Worksheets("Conciliacion")
        ws_con.Cells.Clear()
        headers_con = [
            "Fecha UTC", "Estacion", "Deposito", "Producto", "Capacidad (L)",
            "Apertura (L)", "Recepcion (L)", "Ventas (L)", "Ajuste (L)", "Medido (L)",
            "Temp (C)", "Calidad origen", "Estado equipo",
            "Teorico (L)", "Desviacion (L)", "Abs Desviacion (L)", "Desviacion (%)", "Estado"
        ]
        n_con = len(data["concil_rows"])
        ws_con.Range(ws_con.Cells(1, 1), ws_con.Cells(1, len(headers_con))).Value = [headers_con]
        # Bulk write input columns (A:M)
        input_matrix = [[_to_excel_val(v) for v in row] for row in data["concil_rows"]]
        ws_con.Range(ws_con.Cells(2, 1), ws_con.Cells(1 + n_con, 13)).Value = input_matrix

        # Write live Excel formulas for columns N:R (14..18)
        formulas = []
        for r in range(2, 2 + n_con):
            f_theo = f'=IF(AND(L{r}="VALID_INPUT",COUNT(F{r}:J{r})=5),F{r}+G{r}-H{r}+I{r},"")'
            f_dev = f'=IF(ISNUMBER(N{r}),J{r}-N{r},"")'
            f_abs = f'=IF(ISNUMBER(O{r}),ABS(O{r}),"")'
            f_pct = f'=IF(AND(ISNUMBER(N{r}),N{r}>0),O{r}/N{r},"")'
            f_st = f'=IF(NOT(ISNUMBER(O{r})),"REVISAR DATOS",IF(OR(P{r}>=Configuracion!$B$2,AND(ISNUMBER(Q{r}),ABS(Q{r})>=Configuracion!$B$3)),"INVESTIGAR","SIN ALERTA"))'
            formulas.append([f_theo, f_dev, f_abs, f_pct, f_st])
        ws_con.Range(ws_con.Cells(2, 14), ws_con.Cells(1 + n_con, 18)).Formula = formulas

        # Convert to structured Excel Table (ListObject)
        lo_con = ws_con.ListObjects.Add(1, ws_con.Range(ws_con.Cells(1, 1), ws_con.Cells(1 + n_con, 18)), None, 1)
        lo_con.Name = "tblConciliacion"
        lo_con.TableStyle = "TableStyleMedium2"
        ws_con.Range(ws_con.Cells(2, 5), ws_con.Cells(1 + n_con, 10)).NumberFormat = "#,##0"
        ws_con.Range(ws_con.Cells(2, 11), ws_con.Cells(1 + n_con, 11)).NumberFormat = "0.00"
        ws_con.Range(ws_con.Cells(2, 14), ws_con.Cells(1 + n_con, 16)).NumberFormat = "#,##0"
        ws_con.Range(ws_con.Cells(2, 17), ws_con.Cells(1 + n_con, 17)).NumberFormat = "0.00%"
        ws_con.Columns("A:R").AutoFit()

        # --- 3. Calidad ---
        ws_cal = wb.Worksheets("Calidad")
        ws_cal.Cells.Clear()
        headers_cal = [
            "Fecha UTC", "Estacion", "Deposito", "Producto", "N Apertura", "N Cierre",
            "Lotes Ventas", "Ventas Unicas", "N Recepciones", "Recep Unicas",
            "Errores Fecha", "Ventas Tardias", "Estado Equipo", "Motivo Calidad"
        ]
        n_cal = len(data["quality_rows"])
        ws_cal.Range(ws_cal.Cells(1, 1), ws_cal.Cells(1, len(headers_cal))).Value = [headers_cal]
        if n_cal > 0:
            q_matrix = [[_to_excel_val(v) for v in row] for row in data["quality_rows"]]
            ws_cal.Range(ws_cal.Cells(2, 1), ws_cal.Cells(1 + n_cal, len(headers_cal))).Value = q_matrix
        lo_cal = ws_cal.ListObjects.Add(1, ws_cal.Range(ws_cal.Cells(1, 1), ws_cal.Cells(1 + max(1, n_cal), len(headers_cal))), None, 1)
        lo_cal.Name = "tblCalidad"
        lo_cal.TableStyle = "TableStyleMedium3"
        ws_cal.Columns("A:N").AutoFit()

        # --- 4. Incidencias ---
        ws_inc = wb.Worksheets("Incidencias")
        ws_inc.Cells.Clear()
        headers_inc = [
            "ID_Incidencia", "Clave_Idempotencia", "Fecha_UTC", "Estacion", "Deposito",
            "Desviacion_L", "Tipo_Alerta", "Hipotesis_Inicial", "Prioridad",
            "Estado", "Asignado_A", "Creada_UTC", "Notas"
        ]
        # Pre-seed 3 real exceptions from the operational window (computed deterministically)
        seed_incidents = []
        now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        idx_inc = 1
        for row in data["concil_rows"]:
            f_date, st_id, tk_id, _prod, _cap, op_l, del_l, sal_l, adj_l, meas_l, _t, qual, _eq = row
            if qual == "VALID_INPUT" and None not in (op_l, del_l, sal_l, adj_l, meas_l):
                theo = op_l + del_l - sal_l + adj_l
                dev = meas_l - theo
                if abs(dev) >= 100:
                    key = f"{f_date}|{tk_id}|INVESTIGAR"
                    hip = "Deficit observado: revisar ventas, recepciones y sonda (no diagnostico de fuga)" if dev < 0 else "Superavit observado: revisar descarga no registrada o ajuste"
                    prio = "Alta" if abs(dev) >= 500 else "Media"
                    seed_incidents.append([
                        f"INC-XLS-{idx_inc:04d}", key, f_date, st_id, tk_id, dev,
                        "DESVIACION_DIARIA", hip, prio, "Abierta", "Analista Operaciones",
                        now_utc, "Alta inicial automatica desde ventana operativa"
                    ])
                    idx_inc += 1
                    if idx_inc > 5:
                        break
        ws_inc.Range(ws_inc.Cells(1, 1), ws_inc.Cells(1, len(headers_inc))).Value = [headers_inc]
        if seed_incidents:
            ws_inc.Range(ws_inc.Cells(2, 1), ws_inc.Cells(1 + len(seed_incidents), len(headers_inc))).Value = seed_incidents
        lo_inc = ws_inc.ListObjects.Add(1, ws_inc.Range(ws_inc.Cells(1, 1), ws_inc.Cells(1 + max(1, len(seed_incidents)), len(headers_inc))), None, 1)
        lo_inc.Name = "tblIncidencias"
        lo_inc.TableStyle = "TableStyleMedium4"
        ws_inc.Columns("F").NumberFormat = "#,##0"
        ws_inc.Columns("A:M").AutoFit()

        # --- 5. Informe (print-ready, formula-driven) ---
        ws_inf = wb.Worksheets("Informe")
        ws_inf.Cells.Clear()
        ws_inf.Cells(1, 1).Value = "MONIGAS — INFORME OPERATIVO DE CONCILIACION DE INVENTARIOS"
        ws_inf.Cells(1, 1).Font.Bold = True
        ws_inf.Cells(1, 1).Font.Size = 14
        ws_inf.Cells(2, 1).Value = "Proyecto de portfolio (Alfonso Cifuentes Alonso) | Dataset sintetico UTC | No regulatorio; ninguna desviacion es fuga confirmada."
        ws_inf.Cells(2, 1).Font.Italic = True

        ws_inf.Cells(4, 1).Value = "Fecha de corte UTC"
        ws_inf.Cells(4, 2).Formula = "=Configuracion!B4"
        ws_inf.Cells(5, 1).Value = "Umbral ilustrativo (L)"
        ws_inf.Cells(5, 2).Formula = "=Configuracion!B2"
        ws_inf.Cells(5, 2).NumberFormat = "#,##0"
        ws_inf.Cells(6, 1).Value = "Umbral ilustrativo (%)"
        ws_inf.Cells(6, 2).Formula = "=Configuracion!B3"
        ws_inf.Cells(6, 2).NumberFormat = "0.0%"

        kpi_headers = ["Indicador operativo (ventana Conciliacion)", "Valor", "Unidad"]
        ws_inf.Range("A8:C8").Value = [kpi_headers]
        _style_header_row(ws_inf, 8, 1, 3)

        kpis = [
            ["Total deposito-dias cargados", "=ROWS(tblConciliacion)", "deposito-dias"],
            ["Registros con entrada valida (VALID_INPUT)", '=COUNTIF(tblConciliacion[Calidad origen],"VALID_INPUT")', "deposito-dias"],
            ["Registros retenidos en calidad (REVISAR DATOS)", '=COUNTIF(tblConciliacion[Estado],"REVISAR DATOS")', "deposito-dias"],
            ["Registros en estado INVESTIGAR", '=COUNTIF(tblConciliacion[Estado],"INVESTIGAR")', "deposito-dias"],
            ["Ventas totales (entradas validas)", '=SUMIF(tblConciliacion[Calidad origen],"VALID_INPUT",tblConciliacion[Ventas (L)])', "L"],
            ["Desviacion neta acumulada (con signo)", "=SUM(tblConciliacion[Desviacion (L)])", "L"],
            ["Suma de desviaciones absolutas (magnitud)", "=SUM(tblConciliacion[Abs Desviacion (L)])", "L"],
            ["Mayor desviacion absoluta diaria", "=MAX(tblConciliacion[Abs Desviacion (L)])", "L"],
            ["Cola de calidad red 180 dias (hoja Calidad)", "=ROWS(tblCalidad)", "registros"],
            ["Incidencias abiertas (hoja Incidencias)", '=COUNTIF(tblIncidencias[Estado],"Abierta")', "incidencias"],
        ]
        for i, (label, formula, unit) in enumerate(kpis, start=9):
            ws_inf.Cells(i, 1).Value = label
            ws_inf.Cells(i, 2).Formula = formula
            ws_inf.Cells(i, 2).NumberFormat = "#,##0"
            ws_inf.Cells(i, 3).Value = unit

        # Summary by station (E001-E004) in Informe
        ws_inf.Range("A21:G21").Value = [["Estacion", "Deposito-dias", "Revisar datos", "Investigar", "Ventas (L)", "Desviacion neta (L)", "Suma Abs Desv (L)"]]
        _style_header_row(ws_inf, 21, 1, 7)
        for idx_s, st in enumerate(["E001", "E002", "E003", "E004"], start=22):
            ws_inf.Cells(idx_s, 1).Value = st
            ws_inf.Cells(idx_s, 2).Formula = f'=COUNTIF(tblConciliacion[Estacion],A{idx_s})'
            ws_inf.Cells(idx_s, 3).Formula = f'=COUNTIFS(tblConciliacion[Estacion],A{idx_s},tblConciliacion[Estado],"REVISAR DATOS")'
            ws_inf.Cells(idx_s, 4).Formula = f'=COUNTIFS(tblConciliacion[Estacion],A{idx_s},tblConciliacion[Estado],"INVESTIGAR")'
            ws_inf.Cells(idx_s, 5).Formula = f'=SUMIFS(tblConciliacion[Ventas (L)],tblConciliacion[Estacion],A{idx_s},tblConciliacion[Calidad origen],"VALID_INPUT")'
            ws_inf.Cells(idx_s, 6).Formula = f'=SUMIFS(tblConciliacion[Desviacion (L)],tblConciliacion[Estacion],A{idx_s})'
            ws_inf.Cells(idx_s, 7).Formula = f'=SUMIFS(tblConciliacion[Abs Desviacion (L)],tblConciliacion[Estacion],A{idx_s})'
            ws_inf.Range(ws_inf.Cells(idx_s, 2), ws_inf.Cells(idx_s, 7)).NumberFormat = "#,##0"

        ws_inf.Columns("A:G").AutoFit()
        ws_inf.PageSetup.Orientation = 2  # xlLandscape
        ws_inf.PageSetup.Zoom = False
        ws_inf.PageSetup.FitToPagesWide = 1
        ws_inf.PageSetup.FitToPagesTall = 1
        ws_inf.PageSetup.PrintArea = "$A$1:$G$26"

        # --- 6. Dashboard (Real PivotTable + Slicer + Operational Chart) ---
        ws_dash = wb.Worksheets("Dashboard")
        ws_dash.Cells.Clear()
        ws_dash.Cells(1, 1).Value = "MONIGAS — PANEL OPERATIVO DE EXCEPCIONES (TABLA DINAMICA Y SEGMENTADOR)"
        ws_dash.Cells(1, 1).Font.Bold = True
        ws_dash.Cells(1, 1).Font.Size = 13
        ws_dash.Cells(2, 1).Value = "Fuente: tblConciliacion (ventana 60 dias, UTC). Use el segmentador de Estado o Estacion para filtrar."

        # Create real PivotCache & PivotTable
        pc = wb.PivotCaches().Create(SourceType=1, SourceData="tblConciliacion")  # xlDatabase = 1
        pt = pc.CreatePivotTable(TableDestination=ws_dash.Range("A4"), TableName="ptResumenEstaciones")
        pt.PivotFields("Estacion").Orientation = 1  # xlRowField
        pt.PivotFields("Estacion").Position = 1
        pt.PivotFields("Producto").Orientation = 1  # xlRowField
        pt.PivotFields("Producto").Position = 2

        pf_cnt = pt.AddDataField(pt.PivotFields("Deposito"), "Deposito-dias", -4112)  # xlCount
        pf_cnt.NumberFormat = "#,##0"
        pf_net = pt.AddDataField(pt.PivotFields("Desviacion (L)"), "Desv. Neta (L)", -4157)  # xlSum
        pf_net.NumberFormat = "#,##0"
        pf_abs = pt.AddDataField(pt.PivotFields("Abs Desviacion (L)"), "Suma Abs Desv. (L)", -4157)
        pf_abs.NumberFormat = "#,##0"

        # Add real Slicer on Estado connected to PivotTable
        sc = wb.SlicerCaches.Add2(pt, "Estado")
        sc.Slicers.Add(ws_dash, Name="slcEstado", Caption="Estado conciliacion", Top=55, Left=420, Width=170, Height=135)

        # Add clean operational column chart referencing Informe station summary (A21:A25, F21:G25)
        chart_obj = ws_dash.ChartObjects().Add(Left=420, Top=205, Width=420, Height=230)
        chart = chart_obj.Chart
        chart.ChartType = 51  # xlColumnClustered
        chart.SetSourceData(excel.Union(ws_inf.Range("A21:A25"), ws_inf.Range("F21:G25")))
        chart.HasTitle = True
        chart.ChartTitle.Text = "Desviacion neta vs. suma absoluta por estacion (L, 60 dias UTC)"
        chart.Axes(2).HasTitle = True
        chart.Axes(2).AxisTitle.Text = "Litros (L)"

        ws_dash.Columns("A:E").AutoFit()

        # --- 7. Log ---
        ws_log = wb.Worksheets("Log")
        ws_log.Cells.Clear()
        headers_log = ["Timestamp_UTC", "Procedimiento", "Estado", "Filas_Procesadas", "Duracion_s", "Detalle"]
        log_rows = [
            headers_log,
            [now_utc, "build_excel_package.py", "OK", n_con, 0.0, "Generacion inicial de Monigas_operativo.xlsx via Excel COM (sin macros incrustadas por politica AccessVBOM)"]
        ]
        ws_log.Range(ws_log.Cells(1, 1), ws_log.Cells(2, 6)).Value = log_rows
        lo_log = ws_log.ListObjects.Add(1, ws_log.Range("A1:F2"), None, 1)
        lo_log.Name = "tblLog"
        lo_log.TableStyle = "TableStyleMedium1"
        ws_log.Columns("A:F").AutoFit()

        # Full recalculation & formula error audit across all sheets
        excel.CalculateFullRebuild()
        wb.RefreshAll()
        excel.CalculateUntilAsyncQueriesDone()

        error_tokens = {"#REF!", "#NAME?", "#VALUE!", "#DIV/0!", "#N/A", "#NUM!"}
        for ws in wb.Worksheets:
            stats["sheets"].append(ws.Name)
            used = ws.UsedRange
            vals = used.Value
            if vals is None:
                continue
            if not isinstance(vals, tuple):
                vals = ((vals,),)
            for r_i, row in enumerate(vals, start=1):
                if not isinstance(row, tuple):
                    row = (row,)
                for c_i, v in enumerate(row, start=1):
                    if isinstance(v, str) and v in error_tokens:
                        stats["errors_found"].append(f"{ws.Name}!R{r_i}C{c_i}={v}")
                    elif isinstance(v, int) and v <= -2146826000:
                        stats["errors_found"].append(f"{ws.Name}!R{r_i}C{c_i}=EXCEL_ERR({v})")

        # Export Informe to PDF directly from Excel COM
        ws_inf.ExportAsFixedFormat(Type=0, Filename=str(OUTPUT_PDF.resolve()), IgnorePrintAreas=False, OpenAfterPublish=False)
        stats["pdf_exported"] = OUTPUT_PDF.exists() and OUTPUT_PDF.stat().st_size > 1000

        # Read back key Informe KPIs for verification
        stats["informe_kpis"] = {
            ws_inf.Cells(r, 1).Value: ws_inf.Cells(r, 2).Value for r in range(9, 19)
        }

        wb.Save()
        wb.Close(False)
    finally:
        excel.Quit()

    return stats


if __name__ == "__main__":
    data = export_excel_csvs()
    print(f"Exported CSVs: concil={len(data['concil_rows'])}, quality={len(data['quality_rows'])}, stations={len(data['station_rows'])}")
    stats = build_workbook(data)
    print("Workbook build stats:", stats)
    assert not stats["errors_found"], f"Excel formula errors found: {stats['errors_found']}"
    assert stats["pdf_exported"], "PDF export failed"
