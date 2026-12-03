# Borrador de publicación para LinkedIn

He terminado **Monigas**, un proyecto de portfolio independiente (con datos 100 % sintéticos) centrado en algo muy concreto: cómo controlar inventarios de combustible en estaciones de servicio sin ahogar al equipo de operaciones en falsas alarmas ni mezclar problemas de calidad del dato con pérdidas reales.

Qué he construido y comprobado:
- **Excel operativo + VBA modular**: en vez de meter casi un millón de lecturas en una hoja, el libro trabaja sobre ventanas agregadas por depósito-día, con tabla dinámica, segmentador, control de nulos, módulos VBA documentados (importación, recálculo, alta idempotente de incidencias, log de tiempos y exportación a PDF) y guía para importarlos sin bajar la seguridad de Office.
- **Motor analítico en Python y SQLite**: balance diario, balance acumulado de referencia fija, conciliación *as-of* para ventas tardías y detector estadístico por depósito (mediana móvil, MAD, EWMA y CUSUM bilateral con winsorización). Al evaluar a ciegas sobre 24 estaciones y un año completo no vistos durante el ajuste, el sistema obtuvo 84,7 % de precisión, 85,7 % de cobertura de eventos y 0,0012 falsas alarmas por depósito-día.
- **Web y API íntegramente en Cloudflare**: un único Worker en TypeScript con OpenAPI 3.1, base de datos D1 (SQLite) e interfaz operativa en React/Vite para navegar de red a estación, depósito, movimientos originales, incidencias persistentes e informes, con todas las comunicaciones externas simuladas.

Una lección práctica que me llevo: al principio, un pico aislado de un solo día disparaba el acumulador CUSUM durante meses y hundía la precisión. Winsorizar la entrada del acumulador y separar la puerta de calidad (`REVIEW_DATA`) resolvió el problema mucho mejor que meter un modelo complejo difícil de explicar.

Aclaro lo importante: no son datos reales, no tiene relación con ninguna empresa del sector ni sustituye ningún sistema certificado de detección de fugas. Es un ejercicio técnico reproducible de punta a punta.

Demo en vivo (Cloudflare Workers + D1): https://monigas.alfonsocifuentes83.workers.dev
Repositorio en GitHub: https://github.com/AlfonsoCifuentes/monigas
