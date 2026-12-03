# Referencias e investigación de dominio

Consultadas y ampliadas el 2 de diciembre de 2026 como marco técnico de referencia para el proyecto educativo **Monigas**. No acreditan la metodología interna de ninguna empresa ni equivalen a una certificación reglamentaria o auditoría legal en España.

## 1. Contexto funcional público (CEI / monitorización de estaciones)

- **Grupo Mides — Monitorización (FullGas / CEI)**: https://mides.es/monitorizacion/
  - Referencia funcional pública del sector: supervisión centralizada de estaciones de servicio, integración de datos de consolas de medición de tanques, compras/descargas y ventas, control de mermas y gestión de incidencias/alarmas mediante Conciliación Estadística de Inventarios (CEI).
  - En Monigas se toma únicamente como inspiración funcional del flujo de trabajo operativo (inventario, equipos, desviaciones, incidencias e informes). No se reproducen diseños, algoritmos internos, marcas ni datos reales.
- **Oferta pública de referencia**: https://www.infojobs.net/coslada/analista-datos/of-ia423c902034d42aed3e003266050e2
  - Define funciones típicas de un puesto de analista de datos operativos en este ámbito: seguimiento de inventarios y equipos, análisis de diferencias, apertura y seguimiento de incidencias, elaboración de informes y automatización en Excel/VBA.

## 2. Referencias técnicas estadounidenses (US EPA — 40 CFR Part 280)

Las guías de la Agencia de Protección Ambiental de Estados Unidos (EPA) son una fuente primaria pública muy detallada sobre métodos internos de detección de pérdidas en tanques subterráneos (UST). **Son referencias técnicas estadounidenses y no constituyen normativa legal española.**

- **US EPA — Release Detection for Underground Storage Tanks (Internal Methods)**: https://www.epa.gov/ust/release-detection-underground-storage-tanks-internal-methods
  - Distingue entre distintos métodos internos: medición automática de tanques (*Automatic Tank Gauging*, ATG), conciliación estadística de inventarios (*Statistical Inventory Reconciliation*, SIR), control manual de inventario combinado con ensayos de estanqueidad, y monitorización intersticial en sistemas de doble pared.
- **US EPA — Introduction to Statistical Inventory Reconciliation (SIR)**: https://www.epa.gov/ust/introduction-statistical-inventory-reconciliation-underground-storage-tanks
  - Describe cómo el método SIR analiza series temporales de inventario diario (apertura/cierre), descargas y ventas dispensadas para separar el ruido habitual de medición/operación de una pérdida sostenida.
  - En el marco regulatorio estadounidense (40 CFR Part 280), un método SIR certificado por terceros debe evaluarse cuantitativamente (por ejemplo, capacidad de detectar 0,2 galones/hora con probabilidad de detección $P_d \ge 95\%$ y probabilidad de falsa alarma $P_{FA} \le 5\%$) y emitir un dictamen mensual de tres estados: **Pass**, **Fail** o **Inconclusive**.
  - Un punto crítico en SIR es la **disciplina del dato**: lecturas incompletas, descargas no registradas o desfasadas, errores de fecha o calibración deficiente producen resultados inconcluyentes o falsas alarmas.
- **US EPA — Doing Inventory Control Right**: https://www.epa.gov/ust/doing-inventory-control-right-underground-storage-tanks
  - Destaca las fuentes prácticas de error en conciliación diaria: lecturas manuales o sondas mal calibradas, expansión/contracción térmica (el volumen nominal varía con la temperatura del producto), redondeos, tablas de aforo (conversión altura-volumen) y descuadres temporales entre el corte del surtidor y el cierre del depósito.

## 3. Marco general en España (distinción respecto a EE. UU.)

- **ITC MI-IP 04 (Real Decreto 706/2017)** — *Instalaciones para suministro a vehículos* (seguridad industrial de instalaciones petrolíferas en España):
  - Regula en España las exigencias sobre tanques enterrados, doble pared, sistemas de detección de fugas (incluidos sistemas electrónicos de detección temprana y conciliación estadística de inventario homologados) e inspecciones periódicas por Organismos de Control Autorizado (OCA).
  - La equivalencia entre umbrales técnicos EPA y exigencias españolas **no es automática**: en España la conformidad depende de la ITC MI-IP 04, las normas UNE/EN aplicables (p. ej., serie EN 13160 sobre sistemas de detección de fugas) y la certificación/homologación específica de cada equipo o servicio.
  - **Límite explícito de Monigas**: este proyecto **no** implementa ni certifica cumplimiento de MI-IP 04, EN 13160 ni EPA 40 CFR 280. Todos los umbrales usados en Monigas son **umbrales parametrizables de demostración** calibrados únicamente sobre una partición de entrenamiento del dataset sintético.

## 4. Implicaciones directas para el diseño técnico de Monigas

1. **Separación entre calidad del dato y alerta estadística**: siguiendo el principio de resultado *Inconclusive* de SIR, un depósito-día con lecturas faltantes, duplicados, errores de fecha operativa o equipo fuera de línea (`REVIEW_DATA`) **no** debe producir una desviación ni una alerta de pérdida; pasa a la cola de calidad de datos.
2. **Doble perspectiva: balance diario y balance acumulado**: el balance diario detecta saltos bruscos y errores puntuales de registro, pero un sesgo pequeño o una pérdida gradual pequeña puede quedar por debajo del ruido diario; por eso se combina con estadísticos acumulados y robustos por depósito (mediana móvil, MAD, EWMA y CUSUM) y con un balance acumulado de referencia fija.
3. **Sesgos no visibles en el balance diario aislado**: un sesgo constante de sonda que afecta por igual a apertura y cierre se cancela en la diferencia diaria (`medido - teórico`), por lo que requiere controles complementarios (continuidad entre cierre de día $t-1$ y apertura de día $t$, sensor congelado, temperatura anómala, límites de capacidad y seguimiento de equipos).
4. **Principio de prudencia operativa**: ninguna desviación estadística se etiqueta como «fuga confirmada». El sistema genera alertas estadísticas e hipótesis de trabajo (p. ej., posible error de descarga, posible sesgo térmico, posible pérdida sostenida) sujetas a revisión humana e investigación.
