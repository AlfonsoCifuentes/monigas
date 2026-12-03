# Seguimiento de tareas y evidencia (TASKS.md)

Leyenda: `[x]` completado y verificado · `[!]` bloqueado externamente (con alternativa entregada)

## Preparación y verificación base
- [x] Lectura completa de documentación inicial, `data/manifest.json`, `data/validation.json`, `data/data_dictionary.csv` y `PROMPT_ANTIGRAVITY.md`.
- [x] Pruebas base (`python -m unittest discover -s tests -v`: 2/2 OK) y comprobación read-only de `database/monigas.sqlite`.
- [x] Ampliación de investigación CEI/SIR, ATG, US EPA (40 CFR Part 280) vs. ITC MI-IP 04 (RD 706/2017) en `docs/RESEARCH.md`.

## P0 — Excel y VBA
- [x] Exportación de agregados operativos desde SQLite read-only (`data/derived/excel/*.csv`, sin `ground-truth`).
- [x] Generación de `excel/Monigas_operativo.xlsx` desde copia de `excel/Monigas_inicio.xlsx` vía Excel 16.0 COM con 7 hojas, tablas estructuradas, tabla dinámica, segmentador, gráfico operativo y 0 errores de fórmula.
- [!] Incrustación automática de macros en `.xlsm` bloqueada por política de seguridad Office (`AccessVBOM`: `-2146827284`). No se modifica seguridad global ni se simula `.xlsm`.
- [x] Cinco módulos VBA completos y documentados en `excel/vba/` (`ModMonigasLog.bas`, `ModMonigasImport.bas`, `ModMonigasEngine.bas`, `ModMonigasIncidencias.bas`, `ModMonigasInforme.bas`), conservando `MonigasStarter.bas`.
- [x] Exportación PDF real desde Excel COM (`excel/Informe_Monigas_muestra.pdf`) y guía de importación/estudio (`excel/GUIA_MACROS_VBA.md`).

## P1 — Motor analítico Python/SQL y evaluación ciega
- [x] Contrato derivado y esquema en `database/schema_analytics.sql` y `database/monigas_analytics.sqlite` (original inmutable).
- [x] Motor completo en `analytics/engine.py`: calidad de datos, balance diario, balance acumulado de referencia fija, conciliación *as-of* y detector robusto por depósito (mediana móvil 21 d, MAD, EWMA, CUSUM bilateral con winsorización) sin diagnóstico de fuga.
- [x] Evaluación ciega sin fuga de etiquetas en `analytics/evaluate.py` (`data/derived/evaluation_report.json`): prueba ciega precisión `84,73 %`, `0,00121` FA/dep-día, `85,71 %` cobertura de eventos.
- [x] Suite `pytest -v`: 11/11 tests aprobados (fixtures, nulos, cero, duplicados, retrasos, continuidad, CUSUM, integridad sin ground-truth y contraste Excel/Python 120/120).

## P2 — Web y API íntegramente en Cloudflare (Workers + D1 + React/TS/Vite)
- [x] Esquema D1 (`cloudflare/migrations/0001_init.sql`) y exportador de semillas (`scripts/export_d1_seed.py`) sin `ground-truth`.
- [x] Worker API TypeScript (`cloudflare/worker/index.ts`, `openapi.ts`) con OpenAPI 3.1, consultas parametrizadas, paginación, CSV, persistencia de incidencias/comentarios/historial y comunicaciones simuladas (`[SIMULADO]`).
- [x] Interfaz React/TypeScript/Vite (`cloudflare/web/`) con navegación `Red > Estación > Depósito > Desviación > Incidencia > Informe`, estética operativa sobria (AQF), gráfico SVG técnico, accesibilidad teclado y móvil.
- [x] Validación local: `wrangler types`, migración y carga D1 local, `tsc --noEmit` (0 errores), `vite build`, `wrangler deploy --dry-run` (OK, sin despliegue remoto ni gasto).

## P3 — Presentación, QA integrado y entrega
- [x] Contraste cruzado E2E a tres bandas (`scripts/verify_e2e_cloudflare.py`): 60/60 días exactos Excel == Python == Cloudflare D1 API.
- [x] Auditoría visual, teclado y móvil en navegador real sobre `http://127.0.0.1:8787/` (0 errores consola/red) y corrección de 3 defectos menores de presentación.
- [x] Actualización de `.gitignore` para excluir archivos pesados y artefactos locales antes de publicar en GitHub.
- [x] Documentación final (`README.md`, `docs/METHODOLOGY.md`, `docs/ARCHITECTURE.md`, `docs/DECISIONS.md`, `KNOWN_LIMITATIONS.md`, `QA_REPORT.md`) y materiales de `portfolio/`.
