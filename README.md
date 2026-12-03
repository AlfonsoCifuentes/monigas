<p align="left">
  <img src="portfolio/monigas_logo.png" alt="Monigas" height="54" />
</p>

# Monigas — Monitorización y conciliación de inventarios de combustible

![Portada Monigas — Monitorización y conciliación de inventarios de combustible](portfolio/monigas_cover.jpg)

Proyecto de portfolio técnico independiente desarrollado por **Alfonso Cifuentes Alonso** ([alfonsocifuentes.pages.dev](https://alfonsocifuentes.pages.dev/)).

- **Demo pública en vivo (Cloudflare Workers + D1)**: [monigas.alfonsocifuentes83.workers.dev](https://monigas.alfonsocifuentes83.workers.dev)
- **Especificación OpenAPI 3.1**: [monigas.alfonsocifuentes83.workers.dev/api/openapi.json](https://monigas.alfonsocifuentes83.workers.dev/api/openapi.json)

El sistema modela un flujo de trabajo operativo de control de inventarios en estaciones de servicio: calidad del dato, conciliación diaria y acumulada, seguimiento de equipos, detección estadística no diagnóstica, gestión de incidencias e informes.

> **Aviso de alcance**: todos los operadores, estaciones, depósitos, equipos y movimientos son **100 % sintéticos** (`UTC`, litros nominales). No existe relación comercial con ninguna empresa del sector ni certificación reglamentaria (MI-IP 04 / OCA / EPA 40 CFR Part 280). **Ninguna desviación estadística se etiqueta como fuga confirmada.**

---

## Arquitectura del proyecto

- **P0 — Excel y VBA (`excel/`)**: libro operativo [Monigas_operativo.xlsx](excel/Monigas_operativo.xlsx) generado en Excel de escritorio con 7 hojas (`Configuracion`, `Conciliacion`, `Calidad`, `Incidencias`, `Informe`, `Dashboard`, `Log`), tablas estructuradas, tabla dinámica, segmentador, gráfico operativo y exportación real a [Informe_Monigas_muestra.pdf](excel/Informe_Monigas_muestra.pdf). Cinco módulos VBA documentados en `excel/vba/` y guía de importación y estudio en [GUIA_MACROS_VBA.md](excel/GUIA_MACROS_VBA.md).
- **P1 — Motor analítico Python/SQL (`analytics/`, `database/`)**: mantiene el dataset original v1 (`database/monigas.sqlite`, 48 estaciones, 2.016.878 registros) inmutable en modo sólo lectura e incluye el generador ampliado **v2.0.0** ([generate_v2.py](scripts/generate_v2.py)) con **120 estaciones distribuidas de forma realista en 13 comunidades autónomas**, 480 depósitos, 600 equipos, 730 días (`350.400` depósito-días y `5.041.471` registros operativos). Contrato de calidad, balance diario, balance acumulado de referencia fija, conciliación *as-of*, detector robusto por depósito (mediana móvil 21 d, MAD, EWMA, CUSUM bilateral winsorizado) y evaluación ciega por partición de estaciones y tiempo en `analytics/evaluate.py` (prueba ciega v2 `E061–E120` Año 2: precisión `83,64 %`, `0,00131` FA/dep-día, cobertura de eventos `87,22 %`).
- **P2 — Aplicación Web y API íntegramente en Cloudflare (`cloudflare/`)**: un único **Cloudflare Worker** en TypeScript (Hono + OpenAPI 3.1 en `/api/openapi.json`) con **Cloudflare D1** (SQLite gestionado) y **Static Assets** (React + TypeScript + Vite). Persistencia real de incidencias, comentarios, historial de auditoría y comunicaciones **simuladas** con clientes/mantenimiento.
- **P3 — Documentación y portfolio (`docs/`, `portfolio/`)**: metodología, investigación CEI/SIR/ATG (distinguiendo EPA EE. UU. de MI-IP 04 España), arquitectura, informe QA, caso de estudio reproducible, guía de entrevista, guion de vídeo de 60–90 s y publicación para LinkedIn.

---

## Instalación y arranque local

### Requisitos
- Python 3.11+ (`pandas`, `numpy`, `pytest`, `openpyxl`, `pywin32` para regenerar Excel en Windows).
- Node.js 20+ y `npm`.
- Microsoft Excel de escritorio (opcional; solo para abrir/importar macros `.bas` en `Monigas.xlsm`).

### 1. Verificar datos y ejecutar pruebas base y P1
```powershell
python -m unittest discover -s tests -v
python -m analytics.engine
python -m analytics.evaluate
pytest -v
```

### 2. Regenerar paquete Excel (P0, Windows con Excel de escritorio)
```powershell
python scripts/build_excel_package.py
```
Para crear `Monigas.xlsm` con las macros importadas de forma segura (sin modificar la seguridad global de Office), sigue los pasos de [excel/GUIA_MACROS_VBA.md](excel/GUIA_MACROS_VBA.md).

### 3. Arrancar Web y API en Cloudflare local (`wrangler dev` + D1 local)
```powershell
python scripts/export_d1_seed.py
cd cloudflare
npm install
npx wrangler d1 migrations apply monigas-db --local
npx wrangler d1 execute monigas-db --local --file=./seed/01_masters.sql
npx wrangler d1 execute monigas-db --local --file=./seed/02_reconciliation.sql
npx wrangler d1 execute monigas-db --local --file=./seed/03_movements.sql
npm run build:web
npx wrangler dev --port 8787 --local
```
Abrir en el navegador: `http://127.0.0.1:8787/` (y especificación OpenAPI en `http://127.0.0.1:8787/api/openapi.json`).

### 4. Despliegue en Cloudflare Workers + D1
```powershell
cd cloudflare
npm run build:web
npx wrangler deploy
```

---

## Documentación clave
- [docs/METHODOLOGY.md](docs/METHODOLOGY.md) — Fórmulas, contrato de calidad, detector robusto y evaluación ciega.
- [docs/RESEARCH.md](docs/RESEARCH.md) — Investigación CEI/SIR, ATG, US EPA vs. ITC MI-IP 04 (España).
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Arquitectura integral (SQLite, Excel/VBA y Cloudflare Workers + D1).
- [docs/DECISIONS.md](docs/DECISIONS.md) — Decisiones técnicas y alternativas descartadas.
- [QA_REPORT.md](QA_REPORT.md) — Comandos ejecutados, resultados de pruebas y auditoría visual.
- [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) — Límites reales y bloqueos documentados.
- [portfolio/CASO_DE_ESTUDIO.md](portfolio/CASO_DE_ESTUDIO.md) — Tres discrepancias reales investigadas de extremo a extremo.
