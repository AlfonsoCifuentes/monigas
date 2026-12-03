# Guía de defensa técnica en entrevista — Monigas

Esta guía ayuda a Alfonso Cifuentes Alonso a explicar Monigas con rigor y honestidad, **separando claramente este proyecto de portfolio independiente de su experiencia laboral real**.

## 1. Cómo presentar el proyecto en 30 segundos (sin exagerar)
- «Monigas es un proyecto de portfolio propio, sobre datos 100 % sintéticos, que construí para practicar el ciclo completo de un analista de datos operativos en estaciones de servicio: control de calidad del dato, conciliación diaria y acumulada, automatización en Excel/VBA, detección estadística sin diagnóstico prematuro de fugas y una aplicación web con API en Cloudflare Workers y D1.»
- Dejar siempre claro: **no** son datos reales de ninguna empresa, **no** es experiencia laboral en Fullgas/Mides y **no** es un sistema certificado MI-IP 04 ni EPA.

## 2. Preguntas técnicas probables y respuestas sólidas

### «¿Por qué no pusiste todo el dataset en hojas de Excel?»
- Porque `readings.csv` tiene 980.592 filas (muy cerca del límite de 1.048.576 filas de Excel) y volvería el libro inestable. En su lugar, agrego primero por depósito-día desde SQLite/CSV, cargo en Excel una ventana operativa controlada (`tblConciliacion`, 960 filas) y la cola de calidad (`tblCalidad`), y mantengo las fuentes masivas fuera de las hojas.

### «¿Qué hace exactamente tu VBA y por qué entregaste `.xlsx` + `.bas`?»
- Los 5 módulos en `excel/vba/` cubren importación CSV con validación de cabeceras, recálculo con auditoría de errores de fórmula, actualización de tablas dinámicas, alta **idempotente** de incidencias (clave `Fecha_UTC|Deposito|INVESTIGAR` usando `Collection` nativa) y exportación a PDF con destino elegido por el usuario, todo registrado en la hoja `Log` con tiempos y errores.
- Office bloqueaba el acceso programático al proyecto VBA (`AccessVBOM`), y en vez de bajar la seguridad global de Excel o falsear la extensión `.xlsm`, generé el libro real por COM, verifiqué 0 errores de fórmula y exporté un PDF real, dejando los `.bas` listos para importar en 2 minutos.

### «¿Por qué elegiste mediana móvil, MAD, EWMA y CUSUM en vez de un modelo de Machine Learning?»
- En conciliación operativa necesitas explicar a mantenimiento o al cliente *por qué* saltó una alerta. Con mediana móvil y MAD por depósito la escala se adapta al volumen de cada tanque sin contaminarse por outliers; con CUSUM winsorizado detectas pérdidas graduales sin que un pico puntual de un día genere falsas alarmas durante meses (de hecho, corregir el *windup* del CUSUM redujo las falsas alarmas en prueba ciega de 0,058 a 0,00121 por depósito-día).

### «¿Por qué tu detector no detecta el 100 % de los escenarios?»
- Porque en evaluación ciega (`E025–E048`, Año 2, sin fuga de etiquetas) un sistema honesto tiene compromisos: si bajas demasiado los umbrales para cazar pérdidas minúsculas o ajustes pequeños, inundas a operaciones con falsas alarmas. Además, un sesgo constante de sonda se cancela en el balance diario (`medido - teórico`), por eso añadí el control de salto de continuidad (`opening_l - prev_closing_l`) y la puerta de calidad `REVIEW_DATA`.

### «¿Por qué desplegarías Web + API íntegramente en Cloudflare?»
- Un único Cloudflare Worker sirve tanto la API tipada (Hono + OpenAPI 3.1 + consultas parametrizadas) como los estáticos de React/Vite, conectado a D1 (SQLite gestionado). El coste de una demo pública de portfolio es mínimo o cero en el plan gratuito, mantiene compatibilidad SQL directa con el motor Python/SQLite y evita mantener servidores separados.
