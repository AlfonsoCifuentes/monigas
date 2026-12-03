# Limitaciones conocidas y bloqueos documentados

## 1. Bloqueos externos reales
- **Incrustación automática de macros VBA en `.xlsm` vía COM**: Microsoft Excel 16.0 en el equipo local tiene deshabilitado *Confiar en el acceso al modelo de objetos de proyectos de VBA* (`AccessVBOM`). Al consultar `wb.VBProject` por COM, Office devuelve el error `-2146827284 (Programmatic access to Visual Basic Project is not trusted)`.
  - **Política aplicada**: no se ha modificado el registro de Windows ni se ha reducido la seguridad global de Office, ni se ha renombrado un `.xlsx` a `.xlsm` sin macros reales.
  - **Alternativa entregada y verificada**: libro `excel/Monigas_operativo.xlsx` construido y recalculado en Excel real (0 errores de fórmula, tabla dinámica, segmentador, gráfico y PDF exportado) + cinco módulos `.bas` completos en `excel/vba/` + guía paso a paso en `excel/GUIA_MACROS_VBA.md`.

## 2. Límites del dominio y de los datos sintéticos
- **Sin validez reglamentaria**: todos los datos son sintéticos (`UTC`, litros enteros nominales). El sistema no implementa ni certifica cumplimiento de la ITC MI-IP 04 (Real Decreto 706/2017), norma EN 13160 ni US EPA 40 CFR Part 280.
- **Sin diagnóstico de fugas**: una desviación o alerta estadística (incluida `SUSTAINED_DEFICIT`) no demuestra una fuga física; puede deberse a errores de descarga, calibración de sonda/surtidor, temperatura o ajustes pendientes.
- **Granularidad de ventas**: las ventas llegan en seis lotes diarios por depósito, no en tickets individuales. La regla `sales_count = 6` es específica de este contrato sintético y no debe extrapolarse a una estación real.
- **Modelado físico simplificado**: no se modelan geometría de tanque (tablas de aforo), agua de fondo, presión ni compensación térmica metrológica a 15 °C certificada.

## 3. Límites del detector estadístico (verificados en evaluación ciega)
- **No se promete detectar el 100 %**: en prueba ciega (`E025–E048`, Año 2), la cobertura de eventos es del 85,71 % (90/105) con 0,00121 falsas alarmas/depósito-día.
- **Sesgos pequeños y pérdidas graduales muy lentas**: `physical_loss_gradual` se detecta en el 58,3 % de los casos (retardo medio de 6,0 días) porque las pérdidas por debajo del ruido diario tardan días en acumular señal en CUSUM.
- **Ajustes pendientes pequeños (`pending_adjustment`)**: si el ajuste sin registrar es menor que la escala robusta del depósito, queda dentro del ruido habitual hasta revisión contable.
- **Sesgo constante de sonda (`sensor_bias`)**: se cancela en el balance diario cuando desplaza igual apertura y cierre; el motor lo captura en el cambio de régimen mediante el salto de continuidad (`continuity_gap_l`), pero no mientras permanece constante sin salto.
- **Datos tardíos (`late_sale`)**: se señalan como `WATCH / LATE_DATA_ARRIVAL` junto con el impacto *as-of*, no como `ALERT` grave, para evitar falsas alarmas operativas.

## 4. Límites de la capa Cloudflare (P2)
- **Ventana cargada en D1**: para respetar límites del plan gratuito y tiempos de carga rápidos, D1 almacena la ventana operativa de 180 días (34.560 balances diarios de las 48 estaciones) y 4.089 movimientos/lecturas originales (últimos 30 días + todos los días con alerta o calidad). El histórico completo de 730 días (140.160 depósito-días) reside en `database/monigas_analytics.sqlite`.
- **Sin despliegue remoto ni gastos**: la aplicación está validada localmente con `wrangler dev --local`, D1 local y `wrangler deploy --dry-run`. El despliegue a producción en Cloudflare requiere autorización explícita del autor y creación de una instancia D1 remota.
- **Comunicaciones simuladas**: el registro de mensajes a clientes y mantenimiento únicamente persiste en la tabla `simulated_comms` de D1 con el prefijo `[SIMULADO]`. No existe integración SMTP, SMS ni webhooks externos.
