# Caso de estudio reproducible — Monigas

Este caso de estudio recorre **tres discrepancias reales del dataset sintético** desde el libro Excel/VBA (P0) hasta el motor analítico Python/SQL (P1) y la gestión de incidencias en la aplicación Cloudflare Workers + D1 (P2). Todas las cifras son verificables ejecutando los scripts del repositorio.

---

## Caso 1 — Superávit brusco en `E001-T1` el `2026-10-09` UTC (trazabilidad Excel ↔ Python ↔ Cloudflare)

- **Dónde reproducirlo**:
  - En Excel: abrir `excel/Monigas_operativo.xlsx`, hoja `Conciliacion`, filtrar `Deposito = E001-T1` y `Fecha UTC = 2026-10-09`.
  - En Cloudflare Web: `Estaciones y depósitos > E001 > E001-T1` (ventana 60 días).
- **Datos exactos observados**:
  - Apertura: `16.584 L` · Recepción: `0 L` · Ventas (6 lotes): `2.383 L` · Ajuste: `0 L`
  - Inventario teórico: `14.201 L` · Cierre medido: `18.575 L`
  - **Desviación diaria**: **`+4.374 L` (`+30,80 %`)** · $z$ robusta: `+312,43`
- **Comportamiento del sistema**:
  - En Excel, la fórmula marca la fila como `INVESTIGAR` y la macro `RegistrarIncidenciasIdempotente` la da de alta una sola vez en `Incidencias` (`INC-XLS-0001`, clave `2026-10-09|E001-T1|INVESTIGAR`).
  - En P1/P2 se clasifica como `ALERT / STEP_SURPLUS`.
- **Hipótesis operativa y siguiente paso**:
  - Un superávit brusco de más de 4.000 L en un solo día **no** indica pérdida física; la hipótesis principal es una descarga de cisterna parcial o completa sin albarán cargado (o asignada a otro depósito/fecha).
  - Acción: contrastar albaranes del operador ficticio `C001` y lecturas intermedias del día `2026-10-09` antes de registrar un ajuste.

---

## Caso 2 — Dato bloqueado en cola de calidad en `E032-T1` el `2026-11-11` UTC (`REVIEW_DATA`)

- **Dónde reproducirlo**:
  - En Excel: hoja `Calidad` (`tblCalidad`), buscar `E032-T1` el `2026-11-11`.
  - En Cloudflare Web: pestaña `Cola de calidad`, filtrar estación `E032` o abrir `E032 > E032-T1`.
- **Datos observados**:
  - Apertura: `13.084 L` · Ventas: `3.697 L` · Cierre medido: `13.084 L` (idéntico a la apertura) · Estado equipo ATG: **`stale`**.
- **Por qué importa el contrato de calidad**:
  - Si se calculara el balance sin puerta de calidad, el sistema arrojaría un superávit ficticio de `+3.697 L` y contaminaría la serie acumulada y los estadísticos móviles del depósito.
  - Al retener la fila como `REVIEW_DATA` (`equipo_stale`), `theoretical_l` y `deviation_l` permanecen en `NULL` (mostrados como `—` en la web y en blanco en Excel) y el caso entra en la cola de calidad para revisión de telemetría con mantenimiento ficticio.

---

## Caso 3 — Salto de gran magnitud y ciclo completo de incidencia en `E045-T1` el `2026-08-09` UTC

- **Dónde reproducirlo**:
  - En Cloudflare Web: pestaña `Incidencias`, expediente `INC-2026-0001` (y salto a `Ver serie temporal y movimientos` en ventana 180 días).
- **Datos observados**:
  - Apertura: `19.986 L` · Recepción: `0 L` · Ventas: `1.444 L` · Ajuste: `0 L`
  - Teórico: `18.542 L` · Medido: `39.848 L` · **Desviación: `+21.306 L` (`+114,91 %`)**.
- **Flujo operativo demostrado**:
  1. Detección automática en P1 (`ALERT / STEP_SURPLUS`) con trazabilidad a los registros originales en `raw_movements`.
  2. Seguimiento en D1 con prioridad `Alta`, cambio de estado auditado en `incident_history` y nota técnica en `incident_comments`.
  3. Registro de comunicación **simulada** (`[SIMULADO]`) al proveedor de mantenimiento / cliente ficticio en `simulated_comms` para solicitar comprobación de descarga y sonda, dejando evidencia sin realizar envíos reales.
  4. Consolidación en el informe de estación (`Informes > Por estación > E045`) exportable a CSV y PDF.
