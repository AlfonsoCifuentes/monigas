# Monigas — instrucciones del repositorio

Lee README.md, docs/METHODOLOGY.md, data/manifest.json y data/validation.json antes de editar. Después lee PROMPT_ANTIGRAVITY.md, que define el trabajo.

## Calidad (AQF v0.2.0, adaptación operativa)
- Comprender el requisito, declarar supuestos y decisiones reversibles, distinguir hechos de inferencias, no inventar fuentes ni resultados.
- Mantener datos originales inmutables. No incluir ground truth en el bundle público ni en el motor operativo. Las pruebas deben detectar fallos y no premiar el uso de etiquetas de evaluación.
- Priorizar función, accesibilidad, estados reales de carga, error, sin datos y datos obsoletos. Nada de botones ficticios. No introducir IA si no está justificada.
- Evitar AI slop: títulos descriptivos, español peninsular natural, sin grandilocuencia ni relleno. Interfaz de operaciones: tablas densas legibles, filtros útiles, unidades y fecha de actualización visibles, tipografía sobria. Evitar gradientes, tarjetas redundantes, gráficas ornamentales y modales superfluos. Usar jerarquía, contraste, teclado, foco visible y texto además del color.
- Pruebas independientes para balances, casos extremos, errores, persistencia, estado de incidencias y coherencia de resultados Excel/API/web. No declarar resultados no ejecutados. Documentar límites reales y deuda técnica.
- Nunca etiquetar una desviación como fuga confirmada. Toda comunicación externa es simulada. No usar logos, nombres reales ni credenciales.
- Evitar cambios destructivos, publicación remota, gastos y uso de secretos sin autorización explícita. No subir archivos pesados a Git sin revisar límites. No sobreescribir archivos originales para corregir observaciones.
