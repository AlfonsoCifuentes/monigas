# Informe de QA y verificación (QA_REPORT.md)

Fecha de ejecución: 2 de diciembre de 2026. Todos los resultados listados corresponden a ejecuciones reales realizadas en este repositorio.

## 1. Integridad del dataset original (lectura `mode=ro`)
- `PRAGMA integrity_check` en `database/monigas.sqlite`: `ok`.
- `PRAGMA foreign_key_check`: `None` (0 infracciones).
- `v_daily_baseline`: `140.160` filas (`VALID_INPUT`: `139.704`, `REVIEW_DATA`: `456`), `0` desviaciones calculadas sobre filas `REVIEW_DATA`.
- `python -m unittest discover -s tests -v`: **2/2 tests OK** (`test_fixtures` con 8 subtests + `test_missing_data`).

## 2. Verificación P0 — Excel y VBA
- Comando: `python scripts/build_excel_package.py` (ejecutado contra Microsoft Excel 16.0 de escritorio vía COM).
- Hojas generadas y verificadas: `Configuracion`, `Conciliacion` (960 filas, tabla `tblConciliacion`), `Calidad` (126 filas, tabla `tblCalidad`), `Incidencias` (tabla `tblIncidencias`), `Informe`, `Dashboard` (tabla dinámica `ptResumenEstaciones`, segmentador `slcEstado`, gráfico operativo), `Log` (tabla `tblLog`).
- Auditoría de fórmulas en Excel real tras `CalculateFullRebuild`: **0 errores** (`#REF!`, `#NAME?`, `#VALUE!`, `#DIV/0!`, `#N/A`, `#NUM!`).
- Exportación PDF real desde Excel COM: `excel/Informe_Monigas_muestra.pdf` generado correctamente.
- Bloqueo documentado: acceso programático `VBProject` bloqueado por Office (`-2146827284`, `AccessVBOM` deshabilitado). Entregados 5 módulos `.bas` en `excel/vba/` y guía de importación `excel/GUIA_MACROS_VBA.md`.

## 3. Verificación P1 — Motor analítico y evaluación ciega
- Comando: `python -m analytics.engine`
  - Procesados: `140.160` depósito-días en `39,53 s` (`valid_rows: 139.704`, `review_rows: 456`, `alert_rows: 534`, `watch_rows: 963`).
- Comando: `python -m analytics.evaluate` (guardado en `data/derived/evaluation_report.json`)
  - **Entrenamiento (`E001–E024`, 2024-12-03 a 2025-12-02)**:
    - Nivel día: Precisión `83,64 %`, Sensibilidad `53,18 %`, F1 `0,6502`, Falsas alarmas/depósito-día `0,00104`.
    - Nivel evento: Cobertura `83,93 %` (`94/112`), retardo mediano `0,0 d`, retardo medio `0,45 d`.
  - **Prueba ciega (`E025–E048`, 2025-12-03 a 2026-12-02)**:
    - Nivel día: Precisión `84,73 %`, Sensibilidad `68,73 %`, F1 `0,7590`, Falsas alarmas/depósito-día `0,00121`.
    - Nivel evento: Cobertura `85,71 %` (`90/105`), retardo mediano `0,0 d`, retardo medio `0,03 d`.
- Comando: `pytest -v`
  - **11/11 tests PASSED** (incluyendo fixtures, preservación de nulos, teórico cero sin `#DIV/0!`, duplicados `source_ref`, errores de fecha, recepción tardía *as-of*, sonda congelada, salto de continuidad, CUSUM sin diagnóstico de fuga, integridad sin `ground-truth`, y contraste Excel vs. Python en 120/120 filas).

## 4. Verificación P2 — Cloudflare Workers + D1 + React/TS/Vite
- Generación de tipos y carga local D1:
  - `npx wrangler types`: OK (`worker-configuration.d.ts`).
  - `npx wrangler d1 migrations apply monigas-db --local`: `0001_init.sql` aplicada (19 comandos OK).
  - Semillas cargadas en D1 local: `48` estaciones, `192` depósitos, `240` equipos, `72` órdenes de trabajo, `8` incidencias iniciales, `34.560` balances diarios (180 d) y `4.089` movimientos originales trazables.
- Compilación y empaquetado:
  - `npm run typecheck` (`tsc --noEmit`): **0 errores**.
  - `npm run build:web` (`vite build`): **OK** en `1,32 s` (`82,37 kB` gzip).
  - `npx wrangler deploy --dry-run`: **OK** (`Total Upload: 99,02 KiB / gzip: 22,91 KiB`, bindings `env.DB` y `env.ASSETS` verificados).
- Verificación E2E y contraste a tres bandas (`python scripts/verify_e2e_cloudflare.py` contra `wrangler dev --port 8787 --local`):
  - **PASS**: `/api/meta`, `/api/openapi.json`, `/api/overview`, `/api/stations`, `/api/stations/E001`, `/api/tanks/E001-T1/series`, `/api/quality`, `/api/equipment`, `/api/reports/*`, `/api/export/csv`.
  - **Contraste cruzado Excel == Python SQLite == Cloudflare D1 API**: **60/60 días exactos** en `E001-T1` (`2026-10-04` a `2026-12-02`).
  - **Persistencia e idempotencia**: `POST /api/incidents` idempotente, `PATCH` con historial en `incident_history`, `POST /comments`, `POST /comms` con `is_simulated: 1`.
  - **Anti-fuga de etiquetas**: comprobación automática sobre `cloudflare/dist/` con 0 referencias a `physical_daily` ni etiquetas de `ground-truth`.

## 5. Auditoría visual, teclado y móvil (navegador real sobre `http://127.0.0.1:8787`)
- Pantallas verificadas a `1280×800` y `390×844`: Resumen por excepción, Estaciones y depósitos, Detalle de estación (`E046`), Detalle de depósito (`E046-T1`, 3 modos del gráfico SVG + movimientos `source_ref` + tabla diaria), Cola de calidad (126 registros), Salud de equipos (240 equipos), Incidencias (expediente, historial, comentarios y comunicaciones `[SIMULADO]`), Informes (consolidado y por estación).
- Errores de consola: **0**. Peticiones HTTP fallidas: **0** (43/43 peticiones OK).
- Navegación por teclado (`Tab`): foco visible azul de alto contraste en controles de cabecera, 6 pestañas principales, migas de pan y controles de vista.
- Responsive `390×844`: sin desbordamiento horizontal de página; tablas anchas contenidas en `.table-wrap` desplazable; gráfico SVG escalado limpiamente.
- Defectos menores detectados y corregidos inmediatamente (con recompilación `vite build` + `wrangler deploy --dry-run` posterior):
  1. Recorte de la última etiqueta de fecha en el borde derecho del gráfico SVG → corregido ampliando `padR` de `16` a `46` px (`DeviationChart.tsx`).
  2. Falta de tilde visual en `En investigacion` en la tabla de incidencias → formateado como `En investigación` (`IncidentsView.tsx`).
  3. Salto de línea en fechas y códigos de depósito en columnas estrechas → añadido `white-space: nowrap` en `.mono` (`styles.css`).
