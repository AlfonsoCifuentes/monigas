# Arquitectura técnica — Monigas

## Visión general

Monigas se estructura en cuatro capas desacopladas que comparten el mismo contrato de conciliación y calidad de datos, manteniendo siempre inmutable el origen (`data/raw/*.csv` y `database/monigas.sqlite`) y aislando por completo `data/ground-truth/`.

```
[Origen inmutable: database/monigas.sqlite (mode=ro)]
          │
          ├──► P0: scripts/build_excel_package.py ──► data/derived/excel/*.csv
          │                                       ──► excel/Monigas_operativo.xlsx (Excel COM)
          │                                       ──► excel/Informe_Monigas_muestra.pdf
          │                                       ──► excel/vba/*.bas (importables a .xlsm)
          │
          ├──► P1: analytics/engine.py ──► database/monigas_analytics.sqlite (140.160 dep-días)
          │              │
          │              └──► analytics/evaluate.py (+ data/ground-truth/ SOLO aquí)
          │                        └──► data/derived/evaluation_report.json
          │
          └──► P2: scripts/export_d1_seed.py ──► cloudflare/seed/*.sql (SIN ground-truth)
                         │
                         ▼
               [Cloudflare D1 (SQLite)]
                         │
               [Cloudflare Worker (Hono + TypeScript + OpenAPI 3.1)]
                         │
               [Cloudflare Static Assets (React + TypeScript + Vite)]
```

## Separación de responsabilidades

1. **Inmutabilidad del dato bruto**: ningún script operativo modifica `database/monigas.sqlite` ni `data/raw/*.csv`. Todas las conexiones de lectura usan `file:...?mode=ro`.
2. **Aislamiento estricto de `data/ground-truth/`**: sólo `analytics/evaluate.py` (y `scripts/validate.py` para el dataset original) lee `events.csv` y `physical_daily.csv`. Ni Excel, ni `monigas_analytics.sqlite`, ni D1, ni el bundle de React contienen etiquetas de verdad de referencia.
3. **Capa Cloudflare 100 % nativa (P2)**:
   - Un único Worker (`cloudflare/worker/index.ts`) sirve la API `/api/*` con consultas SQL parametrizadas sobre D1 (`env.DB`) y delega las rutas de interfaz al binding `env.ASSETS` (`run_worker_first: ["/api/*"]`, `not_found_handling: "single-page-application"`).
   - Observabilidad habilitada en `wrangler.jsonc` (`observability.enabled` y `observability.traces.enabled`).
   - Tipos generados automáticamente con `wrangler types` (`worker-configuration.d.ts`).
   - Persistencia real en D1 para incidencias (`incidents`), comentarios (`incident_comments`), historial de auditoría (`incident_history`) y comunicaciones simuladas (`simulated_comms`).
4. **Control de volumen**: en lugar de enviar millones de filas al navegador o a hojas de Excel, se agregan hechos por depósito-día antes de unirlos; en D1 se carga la ventana operativa de 180 días (34.560 balances diarios + 4.089 movimientos trazables `source_ref` de los últimos 30 días y días con alerta/calidad) y todos los listados usan paginación y filtrado en servidor.
