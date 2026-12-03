# Metodología analítica y evaluación — Monigas

Monigas es un proyecto de portfolio independiente. Todos los operadores, instalaciones, equipos y movimientos son sintéticos (`UTC`, litros enteros nominales). No sustituye una calibración metrológica certificada ni acredita conformidad con la ITC MI-IP 04 (España) ni con EPA 40 CFR Part 280 (EE. UU.).

## 1. Contrato de calidad (puerta previa al cálculo)

Cada tabla de hechos (`readings`, `sales`, `deliveries`, `adjustments`) se agrega por `(tank_id, operational_date)` **antes** de unirse a la rejilla de `equipment_status`. Nunca se unen tablas de hechos fila contra fila.

Un depósito-día pasa a `REVIEW_DATA` (y sus campos `theoretical_l`, `deviation_l` y `deviation_pct` quedan en `NULL`, nunca en `0`) si incumple cualquiera de estas reglas:
- Lecturas de apertura o cierre ausentes o duplicadas (`opening_count <> 1` o `closing_count <> 1`).
- Lotes de ventas distintos de 6 en esta simulación (`sales_count <> 6`). Regla específica del dataset sintético, no extrapolable a instalaciones reales.
- Duplicados por `source_ref` en ventas (`sales_count <> sales_unique`) o recepciones (`delivery_count <> delivery_unique`).
- Incoherencia entre `substr(event_at, 1, 10)` y `operational_date` (`date_errors > 0`).
- Equipo fuera de línea u obsoleto (`equipment_status <> 'online'`).
- Lectura de apertura o cierre fuera de `[0, capacity_l]`.

## 2. Balances implementados

1. **Balance diario** (`analytics/reconcile.py` y `analytics/engine.py`):
   - $\text{Teórico} = \text{Apertura} + \text{Recepciones} - \text{Ventas} + \text{Ajustes}$
   - $\text{Desviación} = \text{Medido} - \text{Teórico}$ (negativo = déficit observado; positivo = superávit observado).
   - $\text{Desviación (\%)} = 100 \times \text{Desviación} / \text{Teórico}$, calculado únicamente cuando $\text{Teórico} > 0$.
   - En agregaciones por estación o red siempre se muestra tanto la desviación neta (con signo) como la suma de desviaciones absolutas (`SUM(ABS(deviation_l))`) para que déficits y superávits no se oculten entre sí.
2. **Balance acumulado de referencia fija**:
   - Toma una apertura válida de referencia y acumula $\text{Recepciones} - \text{Ventas} + \text{Ajustes}$ frente al cierre medido, reiniciando la referencia únicamente cuando un día queda en `REVIEW_DATA` o se produce un salto de continuidad (`|opening_l - prev_closing_l| >= 80 L`). Permite detectar derivas lentas que en el balance diario aislado quedan cerca del ruido.
3. **Conciliación *as-of* (recepción tardía)**:
   - Calcula un balance paralelo incluyendo únicamente ventas y recepciones con `substr(received_at, 1, 10) <= operational_date`. La diferencia `late_impact_l = deviation_l - asof_deviation_l` cuantifica el impacto de los datos que llegaron después del corte UTC.

## 3. Detector estadístico robusto por depósito (causal, sin ML innecesario)

No se añade aprendizaje automático supervisado porque el volumen de anomalías por tipo es pequeño, exige máxima interpretabilidad operativa y el control estadístico de procesos (SPC) cubre el problema sin riesgo de sobreajuste.

Para cada depósito, usando **exclusivamente observaciones válidas pasadas** (estrictamente causal):
- **Mediana móvil y MAD (ventana 21 días)**: estima nivel y escala robusta $\sigma_r = \max(\text{suelo}, 1{,}4826 \times \text{MAD})$, donde el suelo es $\max(14\text{ L}, 0{,}0025 \times \text{venta nominal})$.
- **Puntuación $z$ robusta**: $z_t = (d_t - \text{mediana}_{21}) / \sigma_r$. Detecta saltos bruscos (`|z| >= 4,2` → `STEP_DEFICIT` / `STEP_SURPLUS`).
- **EWMA ($\lambda = 0{,}20$) y CUSUM bilateral ($k = 0{,}55$, $h = 5{,}2$) con winsorización ($|z| \le 3{,}0$)**: la winsorización evita que un pico puntual de un día (p. ej., una descarga no registrada) sature el acumulador durante meses (efecto *windup*). Detecta derivas sostenidas (`SUSTAINED_DEFICIT` / `SUSTAINED_SURPLUS`).
- **Controles complementarios para sesgos que se cancelan en el balance diario**:
  - **Salto de continuidad** (`|opening_l - prev_closing_l| >= 80 L` → `CONTINUITY_SHIFT`): detecta la entrada o salida de un sesgo constante de sonda que desplaza igual apertura y cierre.
  - **Sonda congelada** (`FROZEN_SENSOR`): cierre idéntico a apertura o cierre previo habiendo ventas > 200 L sin descarga.
  - **Anomalía térmica** (`|temp_z| >= 4,5` → `WATCH / THERMAL_ANOMALY`): señala posibles sesgos por temperatura en volumen nominal.

Toda señal se traduce en una **hipótesis operativa** que orienta la revisión humana (descargas, surtidores, calibración, telemetría) y **nunca** emite un diagnóstico de fuga confirmada.

## 4. Evaluación ciega (`analytics/evaluate.py`)

`data/ground-truth/` se lee únicamente después de persistir todas las predicciones en `database/monigas_analytics.sqlite`.
- **Entrenamiento**: estaciones `E001–E024`, del `2024-12-03` al `2025-12-02`.
- **Prueba ciega**: estaciones `E025–E048`, del `2025-12-03` al `2026-12-02`.

| Partición | Precisión (día) | Sensibilidad (día) | F1 (día) | FA / dep-día | Cobertura eventos | Retardo mediano | Retardo medio |
|---|---:|---:|---:|---:|---:|---:|---:|
| Entrenamiento (`E001–E024`, Año 1) | 83,64 % | 53,18 % | 0,6502 | 0,00104 | 83,93 % (94/112) | 0,0 d | 0,45 d |
| **Prueba ciega (`E025–E048`, Año 2)** | **84,73 %** | **68,73 %** | **0,7590** | **0,00121** | **85,71 % (90/105)** | **0,0 d** | **0,03 d** |

Resultados detallados completos y desglose de los 18 escenarios en `data/derived/evaluation_report.json`.
