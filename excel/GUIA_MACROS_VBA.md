# Guía de Excel y macros VBA — Monigas (P0)

Esta guía sirve para dos objetivos:
1. **Importar y ejecutar las macros** en Microsoft Excel de escritorio sobre una copia guardada como `Monigas.xlsm`, sin reducir la seguridad global de Office.
2. **Comprender, modificar y defender** cada fórmula y cada módulo VBA en una entrevista técnica o demostración operativa.

---

## 1. Estado del libro entregado y bloqueo documentado

- Se ha generado **`excel/Monigas_operativo.xlsx`** mediante Excel de escritorio real (Excel 16.0 vía COM) a partir de una copia de `excel/Monigas_inicio.xlsx` (el archivo original no se ha modificado).
- Contiene las 7 hojas operativas: `Configuracion`, `Conciliacion`, `Calidad`, `Incidencias`, `Informe`, `Dashboard` y `Log`, con tablas estructuradas (`tblConciliacion`, `tblCalidad`, `tblIncidencias`, `tblLog`), fórmulas activas, una tabla dinámica real (`ptResumenEstaciones`), un segmentador (`slcEstado`) y un gráfico operativo.
- **Motivo por el que no se entrega `.xlsm` pre-incrustado**: al intentar acceder al proyecto VBA por COM, Office bloquea la inyección programática con el error `-2146827284 (Programmatic access to Visual Basic Project is not trusted)`. Por política de seguridad del proyecto, **no** se ha modificado el registro de Windows ni se ha simulado un `.xlsm` cambiando extensiones.
- Todos los módulos VBA están listos en `excel/vba/` como archivos `.bas` legibles y auditables.

---

## 2. Cómo crear `Monigas.xlsm` en 2 minutos (paso a paso)

1. Abre **`excel/Monigas_operativo.xlsx`** en Microsoft Excel de escritorio.
2. Pulsa **Archivo > Guardar como** y guárdalo como **`excel/Monigas.xlsm`** (*Libro de Excel habilitado para macros*).
3. Pulsa **Alt + F11** para abrir el editor VBA.
4. En el menú superior: **Archivo > Importar archivo...** e importa los cinco módulos en `excel/vba/`:
   - `ModMonigasLog.bas`
   - `ModMonigasImport.bas`
   - `ModMonigasEngine.bas`
   - `ModMonigasIncidencias.bas`
   - `ModMonigasInforme.bas`
5. Pulsa **Depuración > Compilar VBAProject** para comprobar que no hay errores de sintaxis ni variables sin declarar (`Option Explicit` en todos los módulos).
6. Guarda el archivo (`Ctrl + S`) y cierra el editor VBA.
7. Para ejecutar cualquier macro: pulsa **Alt + F8**, elige la macro y pulsa **Ejecutar**.

> **Nota de seguridad**: ningún módulo usa `Auto_Open` ni `Workbook_Open`, ni ejecuta comandos del sistema, ni realiza conexiones de red.

---

## 3. Cómo usar Power Query con el dataset completo

El dataset completo contiene 980.592 lecturas y 840.960 registros de ventas, muy cerca del límite de 1.048.576 filas por hoja de Excel. Por eso **nunca** se vuelcan las tablas brutas a una hoja:
- Los agregados operativos se exportan en `data/derived/excel/` (`conciliacion_ventana.csv`, `calidad_cola.csv`, `resumen_estaciones_90d.csv`).
- En Excel: **Datos > Obtener datos > Desde un archivo > Desde texto/CSV**, selecciona el CSV deseado y elige **Cargar en... > Crear únicamente conexión** (o cargar sólo el agregado por estación/ventana).
- Cuando regeneres los CSV con `python scripts/build_excel_package.py`, basta ejecutar `ActualizarConexionesPQ` (o `Datos > Actualizar todo`).

---

## 4. Explicación técnica de cada módulo (para modificar y defender)

### `ModMonigasLog.bas`
- **Qué hace**: añade una fila a `tblLog` con fecha/hora, nombre de la macro, estado (`OK`, `AVISO`, `CANCELADO`, `ERROR`), filas procesadas, duración en segundos (`DuracionDesde`) y detalle.
- **Cómo modificarlo**: si añades una columna nueva en `tblLog`, actualiza las asignaciones `.Cells(1, 1..6)`.

### `ModMonigasImport.bas`
- **Qué hace**: `ImportarConciliacionCSV` abre el selector nativo de archivos (`GetOpenFilename`), valida que la cabecera coincida exactamente con las 13 columnas esperadas, carga los datos en memoria (`matriz`) para escribir en bloque (mucho más rápido que celda a celda), conserva los valores vacíos como `Empty` (nunca convierte nulo en cero), redimensiona `tblConciliacion` y restaura las fórmulas de balance diario.
- **Por qué es defendible**: desactiva `ScreenUpdating` y `Calculation` durante la carga y los restaura incluso en el manejador `Fallo:` para no dejar Excel bloqueado si ocurre un error.

### `ModMonigasEngine.bas`
- **Qué hace**: `ValidarYRecalcular` fuerza el recálculo completo (`Application.CalculateFull`), audita las filas de `tblConciliacion` contando cuántas están en `REVISAR DATOS`, `INVESTIGAR` y cuántas tienen error de fórmula (`IsError`), actualiza las tablas dinámicas de `Dashboard` y deja constancia en `Log`.

### `ModMonigasIncidencias.bas`
- **Qué hace**: `RegistrarIncidenciasIdempotente` recorre `tblConciliacion` y crea una incidencia en `tblIncidencias` por cada fila en estado `INVESTIGAR` que no exista todavía.
- **Clave de idempotencia**: `Fecha_UTC|Deposito|INVESTIGAR` (columna B de `tblIncidencias`). Se almacena en una `Collection` nativa de VBA (sin depender de `Scripting.Dictionary`, que puede fallar en ciertos entornos corporativos). Si ejecutas la macro dos veces seguidas, la segunda ejecución crea `0` incidencias nuevas y registra cuántas omitió.
- **Prudencia operativa**: la hipótesis inicial distingue déficit vs. superávit y aclara explícitamente que **no** es diagnóstico de fuga.

### `ModMonigasInforme.bas`
- **Qué hace**: `ExportarInformePDF` pide destino explícito al usuario mediante `Application.GetSaveAsFilename`, recalcula la hoja `Informe` y exporta usando `ExportAsFixedFormat` respetando el área de impresión (`$A$1:$G$26`, 1 página horizontal).

---

## 5. Fórmulas clave que conviene dominar

- **Teórico (L)**: `=IF(AND(L2="VALID_INPUT",COUNT(F2:J2)=5),F2+G2-H2+I2,"")`
  - Bloquea el cálculo si la calidad no es `VALID_INPUT` o si falta cualquiera de los cinco valores numéricos (`Apertura`, `Recepcion`, `Ventas`, `Ajuste`, `Medido`).
- **Desviación (L)**: `=IF(ISNUMBER(N2),J2-N2,"")`
  - Negativo = déficit observado; positivo = superávit observado.
- **Desviación (%)**: `=IF(AND(ISNUMBER(N2),N2>0),O2/N2,"")`
  - Solo divide cuando el teórico es estrictamente positivo (evita `#DIV/0!` cuando el depósito queda a 0 L, como en el caso `no_stock` de `reconciliation_cases.csv`).
- **Estado**: compara `ABS(Desviacion)` contra `Configuracion!$B$2` (100 L) y `ABS(Desviacion %)` contra `Configuracion!$B$3` (1,5 %). Ambos umbrales son ilustrativos y modificables desde `Configuracion` sin tocar fórmulas.
