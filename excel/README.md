# Excel: punto de partida

`Monigas_inicio.xlsx` es una muestra de 120 depósito-días de E001 (últimos 30 días). No contiene macros incrustadas. Sus fórmulas recalculan inventario teórico, desviación y estado básico utilizando los datos de entrada y la etiqueta de calidad de la consulta SQL. El umbral de 100 L es ilustrativo, no regulatorio.

1. Abre el XLSX con Microsoft Excel de escritorio y revisa las fórmulas. Guarda una copia como XLSM.
2. Inspecciona `vba/MonigasStarter.bas` (código legible; sin eventos automáticos). Desde el editor VBA, Alt+F11, Archivo > Importar archivo, impórtalo en tu copia. Habilita macros solamente tras revisar el código y según las políticas de seguridad. No reduzcas la seguridad global de Office.
3. Prueba las dos macros con una copia: recalcular y exportar a PDF (el usuario elige el destino).
4. Antigravity debe añadir importación robusta, tablas dinámicas, Power Query, gestión de incidencias y pruebas reales en Excel. El módulo inicial no implementa esas funciones.

Para el conjunto completo usa Power Query con CSV/SQLite y agregaciones al nivel depósito-día, no una hoja por cada tabla masiva. El dataset está cerca del límite de filas de una hoja en las lecturas, y crecerá con nuevas ejecuciones. No exportar la verdad de referencia a la aplicación operativa.
