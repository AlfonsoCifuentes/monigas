# Guion de vídeo de demostración (60–90 segundos)

**Duración objetivo**: ~75 segundos (ritmo pausado, tono directo y técnico, voz propia).

---

**[0:00 – 0:12] Contexto (pantalla: Resumen por excepción en `http://127.0.0.1:8787/`)**
«Hola, soy Alfonso Cifuentes. Esto es Monigas, un proyecto propio de portfolio sobre datos sintéticos para practicar la conciliación de inventarios de combustible, el control de calidad del dato y el seguimiento de incidencias.»

**[0:12 – 0:28] Excel y automatización VBA (pantalla: `excel/Monigas_operativo.xlsx` — `Conciliacion`, `Dashboard` e `Informe`)**
«Empecé por la herramienta que se usa cada día en operaciones: Excel. En lugar de volcar dos millones de registros a una hoja, cargo agregados por depósito-día, conservo los nulos sin convertirlos en cero y automatizo con módulos VBA la importación, el recálculo, el alta sin duplicados de incidencias y la exportación a PDF.»

**[0:28 – 0:46] Criterio analítico y caso real (pantalla: `E001-T1` el `2026-10-09` y `Cola de calidad` `E032-T1`)**
«Por debajo, un motor en Python y SQLite separa siempre calidad de detección. Si una sonda está obsoleta —como en E032-T1— el día se retiene en la cola de calidad en vez de inventar una desviación. Cuando la entrada es válida, aplico balance diario, acumulado y control estadístico con MAD y CUSUM, evaluado a ciegas en estaciones y fechas separadas: 84,7 % de precisión y 1,2 falsas alarmas por cada mil depósito-días.»

**[0:46 – 1:05] Aplicación Cloudflare e incidencia (pantalla: `Incidencias` -> `INC-2026-0001` -> `Informes`)**
«La interfaz y la API corren íntegramente en Cloudflare Workers con base de datos D1. Desde una anomalía como el superávit de E001-T1 o E045-T1 abrimos una incidencia con hipótesis —nunca diagnóstico de fuga confirmada—, registramos cambios, comentarios y avisos simulados a mantenimiento, y sacamos el informe en CSV o PDF.»

**[1:05 – 1:15] Cierre**
«Todo el código, las pruebas y las limitaciones reales están documentados en el repositorio. Gracias por verlo.»
