<p align="left">
  <img src="portfolio/monigas_logo.png" alt="Monigas" height="52" />
</p>

# Monigas — Monitorización y conciliación de inventarios de combustible

[![CI](https://github.com/AlfonsoCifuentes/monigas/actions/workflows/ci.yml/badge.svg)](https://github.com/AlfonsoCifuentes/monigas/actions/workflows/ci.yml)

**[Abrir demo en vivo (Cloudflare Workers + D1)](https://monigas.alfonsocifuentes83.workers.dev)** · **[Ver vídeo subtitulado (1:43)](https://github.com/AlfonsoCifuentes/monigas/releases/download/v2.0.0/monigas_demo_subtitulado.mp4)** · **[OpenAPI 3.1](https://monigas.alfonsocifuentes83.workers.dev/api/openapi.json)** · **[Portfolio de Alfonso Cifuentes](https://alfonsocifuentes.pages.dev/)**

Proyecto de portfolio técnico independiente que cubre el ciclo completo de un analista de datos operativos en redes de estaciones de servicio: **Excel y VBA**, **motor analítico en Python/SQLite con evaluación ciega** y **aplicación web + API desplegada íntegramente en Cloudflare Workers y D1**.

![Portada Monigas](portfolio/monigas_cover.jpg)

> **Alcance honesto**: todos los operadores, estaciones, depósitos, equipos y movimientos son **100 % sintéticos** (`UTC`, litros nominales). No existe relación comercial con empresas del sector ni certificación reglamentaria (MI-IP 04 / OCA / EPA 40 CFR Part 280). **Ninguna desviación estadística se etiqueta como fuga confirmada** y toda comunicación externa es simulada.

---

## Vídeo de demostración (1 min 43 s, locutado y subtitulado)

Haz clic en la imagen para reproducir o descargar el vídeo en `1280×720` (locución en español, música libre de derechos con auto-ducking y subtítulos integrados):

[![Ver vídeo de demostración de Monigas (1:43, subtitulado)](portfolio/captura_seg_15.png)](https://github.com/AlfonsoCifuentes/monigas/releases/download/v2.0.0/monigas_demo_subtitulado.mp4)

- Descarga directa MP4 (`16,5 MB`): [monigas_demo_subtitulado.mp4](https://github.com/AlfonsoCifuentes/monigas/releases/download/v2.0.0/monigas_demo_subtitulado.mp4)
- Subtítulos independientes: [monigas_subtitulos.srt](https://github.com/AlfonsoCifuentes/monigas/releases/download/v2.0.0/monigas_subtitulos.srt) · Guion sincronizado: [portfolio/GUION_VIDEO_90S.md](portfolio/GUION_VIDEO_90S.md)

---

## Capturas de la aplicación en producción

| Resumen por excepción y episodios agrupados | Caso investigado `E001-T1` (`+8.400 L`) y trazabilidad `source_ref` |
| :---: | :---: |
| ![Resumen por excepción](docs/screenshots/01_resumen_excepciones.png) | ![Caso E001-T1](docs/screenshots/02_caso_E001_T1.png) |
| **Incidencias persistentes en D1, auditoría y avisos `[SIMULADO]`** | **Informe consolidado de 120 estaciones en 13 regiones** |
| ![Incidencias](docs/screenshots/03_incidencias_d1.png) | ![Informe consolidado](docs/screenshots/04_informe_13_regiones.png) |

---

## Resultados verificados

| Dimensión | Evidencia comprobada |
|---|---|
| **Dataset ampliado `v2.0.0`** | **120 estaciones** en **13 comunidades autónomas** (Andalucía 22, Cataluña 18, Madrid 16, Comunitat Valenciana 14, Castilla y León 10, Galicia 8, Castilla-La Mancha 8, País Vasco 6, Aragón 5, Murcia 5, Extremadura 3, Asturias 3, Navarra 2), **480 depósitos**, **600 equipos**, **350.400 depósito-días** y **5.041.471 registros operativos**. |
| **Evaluación ciega P1 (`v2`, `E061–E120` Año 2)** | Precisión **`83,64 %`**, sensibilidad **`70,67 %`**, F1 **`0,7661`**, **`0,00131` falsas alarmas/depósito-día**, cobertura de eventos **`87,22 %`** (`232/266`), retardo mediano **`0,0 días`** (sin fuga de etiquetas; `data/ground-truth/` aislado). |
| **Excel y VBA (P0)** | [Monigas_operativo.xlsx](excel/Monigas_operativo.xlsx) generado en Excel 16.0 vía COM con 7 hojas, tabla dinámica, segmentador, gráfico operativo, **0 errores de fórmula**, PDF exportado ([Informe_Monigas_muestra.pdf](excel/Informe_Monigas_muestra.pdf)) y 5 módulos `.bas` documentados. |
| **Coherencia entre capas** | Contraste exacto **Excel == Python SQLite == Cloudflare D1 API** (`60/60` días en `E001-T1`, `120/120` filas Excel vs. Python). |
| **QA en producción (`workers.dev`)** | Auditoría automatizada con Playwright + API sobre todas las pantallas, filtros, paginación, CSV y 404/400: **0 errores de consola**, **0 errores de página**, **0 peticiones fallidas**. |

---

## Arquitectura en tres capas

1. **P0 — Excel operativo y VBA (`excel/`)**: evita volcar millones de lecturas a una hoja cargando agregados filtrados por depósito-día. Incluye `Configuracion`, `Conciliacion`, `Calidad`, `Incidencias`, `Informe`, `Dashboard` y `Log`, junto con cinco módulos `.bas` en `excel/vba/` (importación CSV validada, recálculo con auditoría de errores, alta idempotente de incidencias, log de tiempos y exportación a PDF) y la guía [excel/GUIA_MACROS_VBA.md](excel/GUIA_MACROS_VBA.md).
2. **P1 — Motor analítico Python/SQL (`analytics/`, `database/`)**: mantiene los datos originales inmutables en modo `mode=ro`. Agrega cada tabla de hechos antes de unir, aplica puerta de calidad (`REVIEW_DATA`, preservando nulos sin convertirlos a cero), calcula balance diario, balance acumulado de referencia fija y conciliación *as-of* (recepción tardía), y ejecuta un detector estadístico causal por depósito (mediana móvil 21 d, MAD, EWMA y CUSUM bilateral winsorizado) más controles de salto de continuidad, sonda congelada y anomalía térmica.
3. **P2 — Web y API íntegramente en Cloudflare (`cloudflare/`)**: un único **Cloudflare Worker** en TypeScript (Hono + OpenAPI 3.1 + consultas SQL parametrizadas) conectado a **Cloudflare D1** (`WEUR`) que sirve también los estáticos de **React + TypeScript + Vite**. Navegación `Red > Estación > Depósito > Desviación > Incidencia > Informe`, exportación CSV, impresión PDF y comunicaciones simuladas persistentes.

---

## Instalación y ejecución local

### Requisitos
- Python 3.11+ (`pandas`, `numpy`, `pytest`, `openpyxl`; `pywin32` solo en Windows para regenerar Excel).
- Node.js 20+ y `npm`.

### 1. Pruebas unitarias y motor analítico (Python / SQLite)
```powershell
python -m unittest discover -s tests -v
pytest -v
```
Para regenerar el dataset ampliado `v2.0.0` (120 estaciones, >5 M registros) y ejecutar el motor + evaluación ciega:
```powershell
python scripts/generate_v2.py
python -m analytics.engine --raw-db data/v2/monigas_v2.sqlite --analytics-db database/monigas_analytics_v2.sqlite
python -m analytics.evaluate --analytics-db database/monigas_analytics_v2.sqlite --events data/v2/ground-truth/events.csv --physical data/v2/ground-truth/physical_daily.csv --report data/derived/evaluation_report_v2.json --train-max 60 --total-stations 120
```

### 2. Regenerar Excel operativo y PDF (Windows con Excel de escritorio)
```powershell
python scripts/build_excel_package.py
```

### 3. Arrancar Web y API en Cloudflare local (`wrangler dev` + D1 local)
```powershell
python scripts/export_d1_seed.py --raw-db data/v2/monigas_v2.sqlite --analytics-db database/monigas_analytics_v2.sqlite --window-start 2026-06-06 --version 2.0.0
cd cloudflare
npm ci
npx wrangler d1 migrations apply monigas-db --local
npx wrangler d1 execute monigas-db --local --file=./seed/01_masters.sql
npx wrangler d1 execute monigas-db --local --file=./seed/02_reconciliation.sql
npx wrangler d1 execute monigas-db --local --file=./seed/03_movements.sql
npm run build:web
npx wrangler dev --port 8787 --local
```

---

## Documentación del proyecto

| Documento | Contenido |
|---|---|
| [docs/METHODOLOGY.md](docs/METHODOLOGY.md) | Contrato de calidad, fórmulas, MAD/EWMA/CUSUM y resultados de evaluación ciega |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Diagrama y diseño de capas (SQLite inmutable, Excel/VBA y Cloudflare Workers + D1) |
| [docs/RESEARCH.md](docs/RESEARCH.md) | Referencias CEI/SIR, ATG, distinción US EPA (40 CFR Part 280) vs. ITC MI-IP 04 (España) |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Registro de decisiones técnicas y alternativas descartadas |
| [QA_REPORT.md](QA_REPORT.md) | Comandos ejecutados, resultados de pruebas y auditoría visual |
| [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) | Bloqueos reales (`AccessVBOM`) y límites del modelo sintético |
| [portfolio/CASO_DE_ESTUDIO.md](portfolio/CASO_DE_ESTUDIO.md) | Tres discrepancias investigadas de extremo a extremo (Excel ↔ Python ↔ Cloudflare) |
| [portfolio/GUIA_ENTREVISTA.md](portfolio/GUIA_ENTREVISTA.md) | Defensa técnica honesta separando portfolio de experiencia laboral real |
| [excel/GUIA_MACROS_VBA.md](excel/GUIA_MACROS_VBA.md) | Importación segura a `Monigas.xlsm` y explicación de cada módulo VBA |
