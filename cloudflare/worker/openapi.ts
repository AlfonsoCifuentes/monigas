export const openApiSpec = {
  openapi: "3.1.0",
  info: {
    title: "Monigas — API operativa de conciliación de inventarios (Cloudflare Workers + D1)",
    version: "1.0.0",
    description:
      "API operativa sintética de portfolio (Alfonso Cifuentes Alonso). No contiene verdad de referencia (ground-truth), no diagnostica fugas confirmadas y toda comunicación externa es simulada.",
  },
  servers: [{ url: "/api", description: "Cloudflare Worker API" }],
  paths: {
    "/meta": { get: { summary: "Metadatos del corte UTC y aviso sintético", responses: { "200": { description: "OK" } } } },
    "/overview": {
      get: {
        summary: "Resumen por excepción de la red",
        parameters: [{ name: "days", in: "query", schema: { type: "integer", enum: [30, 60, 90, 180], default: 30 } }],
        responses: { "200": { description: "OK" } },
      },
    },
    "/stations": {
      get: {
        summary: "Tabla paginada y filtrable de estaciones",
        parameters: [
          { name: "days", in: "query", schema: { type: "integer", default: 30 } },
          { name: "region", in: "query", schema: { type: "string" } },
          { name: "search", in: "query", schema: { type: "string" } },
          { name: "onlyExceptions", in: "query", schema: { type: "boolean" } },
          { name: "sort", in: "query", schema: { type: "string" } },
          { name: "page", in: "query", schema: { type: "integer", default: 1 } },
          { name: "pageSize", in: "query", schema: { type: "integer", default: 20 } },
        ],
        responses: { "200": { description: "OK" } },
      },
    },
    "/stations/{stationId}": {
      get: {
        summary: "Detalle de estación, depósitos, equipos y órdenes de trabajo",
        parameters: [{ name: "stationId", in: "path", required: true, schema: { type: "string" } }],
        responses: { "200": { description: "OK" }, "404": { description: "Estación no encontrada" } },
      },
    },
    "/tanks/{tankId}/series": {
      get: {
        summary: "Serie temporal diaria (teórico, medido, desviación, acumulado, as-of y estadísticos)",
        parameters: [
          { name: "tankId", in: "path", required: true, schema: { type: "string" } },
          { name: "days", in: "query", schema: { type: "integer", default: 90 } },
        ],
        responses: { "200": { description: "OK" } },
      },
    },
    "/tanks/{tankId}/movements": {
      get: {
        summary: "Movimientos y lecturas originales con trazabilidad source_ref",
        parameters: [
          { name: "tankId", in: "path", required: true, schema: { type: "string" } },
          { name: "date", in: "query", schema: { type: "string" } },
        ],
        responses: { "200": { description: "OK" } },
      },
    },
    "/quality": { get: { summary: "Cola paginada de registros retenidos por calidad (REVIEW_DATA)", responses: { "200": { description: "OK" } } } },
    "/equipment": { get: { summary: "Salud de equipos ATG/gateway y órdenes de mantenimiento", responses: { "200": { description: "OK" } } } },
    "/incidents": {
      get: { summary: "Listado de incidencias operativas", responses: { "200": { description: "OK" } } },
      post: { summary: "Alta idempotente de incidencia operativa", responses: { "200": { description: "Existente" }, "201": { description: "Creada" } } },
    },
    "/incidents/{incidentId}": {
      get: { summary: "Detalle de incidencia con evidencias, comentarios, historial y comunicaciones simuladas", responses: { "200": { description: "OK" } } },
      patch: { summary: "Actualizar estado, prioridad o asignación con historial de cambios", responses: { "200": { description: "OK" } } },
    },
    "/incidents/{incidentId}/comments": { post: { summary: "Añadir comentario técnico a una incidencia", responses: { "201": { description: "Creado" } } } },
    "/incidents/{incidentId}/comms": { post: { summary: "Registrar comunicación simulada (cliente o mantenimiento; sin envío real)", responses: { "201": { description: "Registrada" } } } },
    "/reports/station/{stationId}": { get: { summary: "Informe operativo por estación", responses: { "200": { description: "OK" } } } },
    "/reports/consolidated": { get: { summary: "Informe consolidado de red", responses: { "200": { description: "OK" } } } },
    "/export/csv": { get: { summary: "Exportación CSV (stations, reconciliation, quality, incidents)", responses: { "200": { description: "text/csv" } } } },
  },
};
