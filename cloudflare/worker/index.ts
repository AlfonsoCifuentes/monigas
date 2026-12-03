import { Hono } from "hono";
import { openApiSpec } from "./openapi";

export interface Env {
  DB: D1Database;
  ASSETS: Fetcher;
}

const CUTOFF_DATE = "2026-12-02";
const ALLOWED_WINDOWS = new Set([30, 60, 90, 180]);
const VALID_PRIORITIES = new Set(["Baja", "Media", "Alta", "Critica"]);
const VALID_STATUSES = new Set(["Abierta", "En investigacion", "En seguimiento", "Resuelta", "Cerrada"]);

function normalizeWindowDays(raw: string | undefined, fallback = 30): number {
  const n = Number.parseInt(raw ?? "", 10);
  if (Number.isNaN(n)) return fallback;
  if (ALLOWED_WINDOWS.has(n)) return n;
  if (n <= 45) return 30;
  if (n <= 75) return 60;
  if (n <= 135) return 90;
  return 180;
}

function windowStartDate(days: number): string {
  const safeDays = ALLOWED_WINDOWS.has(days) ? days : 30;
  const end = new Date(`${CUTOFF_DATE}T00:00:00Z`);
  end.setUTCDate(end.getUTCDate() - (safeDays - 1));
  return end.toISOString().slice(0, 10);
}

async function parseJsonBody<T>(req: Request): Promise<{ ok: true; data: T } | { ok: false }> {
  try {
    const data = (await req.json()) as T;
    if (!data || typeof data !== "object") return { ok: false };
    return { ok: true, data };
  } catch {
    return { ok: false };
  }
}

function parseIntClamped(raw: string | undefined, fallback: number, min: number, max: number): number {
  const n = Number.parseInt(raw ?? "", 10);
  if (Number.isNaN(n)) return fallback;
  return Math.max(min, Math.min(max, n));
}

function escapeCsvCell(val: unknown): string {
  if (val === null || val === undefined) return "";
  const s = String(val);
  if (s.includes(",") || s.includes('"') || s.includes("\n")) {
    return `"${s.replaceAll('"', '""')}"`;
  }
  return s;
}

const app = new Hono<{ Bindings: Env }>();

// Structured error handler
app.onError((err, c) => {
  console.error(JSON.stringify({ level: "error", path: c.req.path, message: err.message }));
  return c.json({ error: "Error interno al procesar la solicitud operativa." }, 500);
});

app.get("/api/openapi.json", (c) => c.json(openApiSpec));

app.get("/api/meta", async (c) => {
  const { results } = await c.env.DB.prepare("SELECT key, value FROM meta_info").all<{ key: string; value: string }>();
  const meta: Record<string, string> = {};
  for (const r of results) meta[r.key] = r.value;
  return c.json({
    ...meta,
    runtime: "Cloudflare Workers + D1 (SQLite)",
    serverTimeUtc: new Date().toISOString(),
  });
});

app.get("/api/overview", async (c) => {
  const days = normalizeWindowDays(c.req.query("days"), 30);
  const start = windowStartDate(days);

  const kpi = await c.env.DB.prepare(
    `SELECT
      COUNT(*) AS total_tank_days,
      SUM(CASE WHEN quality_status = 'VALID_INPUT' THEN 1 ELSE 0 END) AS valid_tank_days,
      SUM(CASE WHEN quality_status = 'REVIEW_DATA' THEN 1 ELSE 0 END) AS review_tank_days,
      SUM(CASE WHEN alert_level = 'ALERT' THEN 1 ELSE 0 END) AS alert_tank_days,
      SUM(CASE WHEN alert_level = 'WATCH' THEN 1 ELSE 0 END) AS watch_tank_days,
      SUM(CASE WHEN quality_status = 'VALID_INPUT' THEN sales_l ELSE 0 END) AS total_sales_l,
      SUM(CASE WHEN deviation_l IS NOT NULL THEN deviation_l ELSE 0 END) AS net_deviation_l,
      SUM(CASE WHEN abs_deviation_l IS NOT NULL THEN abs_deviation_l ELSE 0 END) AS sum_abs_deviation_l,
      MAX(CASE WHEN abs_deviation_l IS NOT NULL THEN abs_deviation_l ELSE 0 END) AS max_abs_deviation_l
     FROM daily_reconciliation
     WHERE operational_date BETWEEN ? AND ?`
  )
    .bind(start, CUTOFF_DATE)
    .first();

  const eqKpi = await c.env.DB.prepare(
    `SELECT
      COUNT(*) AS total_equipment,
      SUM(CASE WHEN latest_status = 'online' THEN 1 ELSE 0 END) AS online_count,
      SUM(CASE WHEN latest_status = 'offline' THEN 1 ELSE 0 END) AS offline_count,
      SUM(CASE WHEN latest_status = 'stale' THEN 1 ELSE 0 END) AS stale_count
     FROM equipment`
  ).first();

  const incKpi = await c.env.DB.prepare(
    `SELECT
      COUNT(*) AS total_incidents,
      SUM(CASE WHEN status IN ('Abierta', 'En investigacion', 'En seguimiento') THEN 1 ELSE 0 END) AS open_incidents,
      SUM(CASE WHEN priority IN ('Alta', 'Critica') AND status NOT IN ('Resuelta', 'Cerrada') THEN 1 ELSE 0 END) AS high_priority_open
     FROM incidents`
  ).first();

  const topStations = await c.env.DB.prepare(
    `SELECT
      s.station_id, s.name, s.region, s.station_type,
      SUM(CASE WHEN d.alert_level = 'ALERT' THEN 1 ELSE 0 END) AS alert_days,
      SUM(CASE WHEN d.quality_status = 'REVIEW_DATA' THEN 1 ELSE 0 END) AS review_days,
      SUM(CASE WHEN d.deviation_l IS NOT NULL THEN d.deviation_l ELSE 0 END) AS net_deviation_l,
      SUM(CASE WHEN d.abs_deviation_l IS NOT NULL THEN d.abs_deviation_l ELSE 0 END) AS sum_abs_deviation_l,
      MAX(CASE WHEN d.abs_deviation_l IS NOT NULL THEN d.abs_deviation_l ELSE 0 END) AS max_abs_deviation_l
     FROM daily_reconciliation d
     JOIN stations s ON s.station_id = d.station_id
     WHERE d.operational_date BETWEEN ? AND ?
     GROUP BY s.station_id, s.name, s.region, s.station_type
     HAVING alert_days > 0 OR review_days > 0
     ORDER BY alert_days DESC, sum_abs_deviation_l DESC
     LIMIT 12`
  )
    .bind(start, CUTOFF_DATE)
    .all();

  const recentAlerts = await c.env.DB.prepare(
    `SELECT
      MAX(d.operational_date) AS operational_date,
      MIN(d.operational_date) AS first_date,
      COUNT(*) AS days_affected,
      d.station_id, s.name AS station_name, d.tank_id, d.product_id,
      CASE
        WHEN MAX(ABS(COALESCE(d.deviation_l, 0))) = 0 AND MAX(d.deviation_l) IS NULL THEN NULL
        WHEN ABS(MIN(d.deviation_l)) >= ABS(MAX(d.deviation_l)) THEN MIN(d.deviation_l)
        ELSE MAX(d.deviation_l)
      END AS deviation_l,
      MAX(ABS(d.robust_z)) AS max_abs_z,
      d.alert_level, d.alert_type,
      MAX(d.hypothesis) AS hypothesis
     FROM daily_reconciliation d
     JOIN stations s ON s.station_id = d.station_id
     WHERE d.operational_date BETWEEN ? AND ?
       AND d.alert_level IN ('ALERT', 'REVIEW_DATA')
     GROUP BY d.station_id, s.name, d.tank_id, d.product_id, d.alert_level, d.alert_type
     ORDER BY MAX(d.operational_date) DESC, MAX(ABS(COALESCE(d.deviation_l, 0))) DESC
     LIMIT 15`
  )
    .bind(start, CUTOFF_DATE)
    .all();

  return c.json({
    window: { days, startDateUtc: start, cutoffDateUtc: CUTOFF_DATE },
    kpi,
    equipment: eqKpi,
    incidents: incKpi,
    topExceptionStations: topStations.results,
    recentExceptions: recentAlerts.results,
  });
});

app.get("/api/stations", async (c) => {
  const days = normalizeWindowDays(c.req.query("days"), 30);
  const start = windowStartDate(days);
  const region = (c.req.query("region") ?? "").trim();
  const search = (c.req.query("search") ?? "").trim();
  const onlyExceptions = c.req.query("onlyExceptions") === "true";
  const page = parseIntClamped(c.req.query("page"), 1, 1, 100);
  const pageSize = parseIntClamped(c.req.query("pageSize"), 20, 5, 100);
  const sortKey = c.req.query("sort") ?? "alerts_desc";

  const orderMap: Record<string, string> = {
    alerts_desc: "alert_days DESC, review_days DESC, sum_abs_deviation_l DESC",
    abs_desc: "sum_abs_deviation_l DESC",
    net_asc: "net_deviation_l ASC",
    station_asc: "s.station_id ASC",
    sales_desc: "total_sales_l DESC",
  };
  const orderBy = orderMap[sortKey] ?? orderMap.alerts_desc;

  const whereClauses: string[] = [];
  const params: unknown[] = [start, CUTOFF_DATE];
  if (region) {
    whereClauses.push("s.region = ?");
    params.push(region);
  }
  if (search) {
    whereClauses.push("(s.station_id LIKE ? OR s.name LIKE ? OR c.name LIKE ?)");
    const like = `%${search}%`;
    params.push(like, like, like);
  }
  const whereSql = whereClauses.length ? `WHERE ${whereClauses.join(" AND ")}` : "";
  const havingSql = onlyExceptions ? "HAVING alert_days > 0 OR review_days > 0 OR open_incidents > 0" : "";

  const baseSql = `
    SELECT
      s.station_id, s.name, s.region, s.station_type,
      c.name AS customer_name, p.name AS provider_name,
      COUNT(d.tank_id) AS tank_days,
      SUM(CASE WHEN d.quality_status = 'VALID_INPUT' THEN 1 ELSE 0 END) AS valid_days,
      SUM(CASE WHEN d.quality_status = 'REVIEW_DATA' THEN 1 ELSE 0 END) AS review_days,
      SUM(CASE WHEN d.alert_level = 'ALERT' THEN 1 ELSE 0 END) AS alert_days,
      SUM(CASE WHEN d.alert_level = 'WATCH' THEN 1 ELSE 0 END) AS watch_days,
      SUM(CASE WHEN d.quality_status = 'VALID_INPUT' THEN d.sales_l ELSE 0 END) AS total_sales_l,
      SUM(CASE WHEN d.deviation_l IS NOT NULL THEN d.deviation_l ELSE 0 END) AS net_deviation_l,
      SUM(CASE WHEN d.abs_deviation_l IS NOT NULL THEN d.abs_deviation_l ELSE 0 END) AS sum_abs_deviation_l,
      MAX(CASE WHEN d.abs_deviation_l IS NOT NULL THEN d.abs_deviation_l ELSE 0 END) AS max_abs_deviation_l,
      (SELECT COUNT(*) FROM incidents i WHERE i.station_id = s.station_id AND i.status NOT IN ('Resuelta', 'Cerrada')) AS open_incidents,
      (SELECT COUNT(*) FROM equipment eq WHERE eq.station_id = s.station_id AND eq.latest_status <> 'online') AS degraded_equipment
    FROM stations s
    JOIN customers c ON c.customer_id = s.customer_id
    JOIN providers p ON p.provider_id = s.provider_id
    LEFT JOIN daily_reconciliation d
      ON d.station_id = s.station_id AND d.operational_date BETWEEN ? AND ?
    ${whereSql}
    GROUP BY s.station_id, s.name, s.region, s.station_type, c.name, p.name
    ${havingSql}
  `;

  const allRows = await c.env.DB.prepare(`${baseSql} ORDER BY ${orderBy}`).bind(...params).all();
  const total = allRows.results.length;
  const offset = (page - 1) * pageSize;
  const items = allRows.results.slice(offset, offset + pageSize);

  const regionsRes = await c.env.DB.prepare("SELECT DISTINCT region FROM stations ORDER BY region").all<{ region: string }>();

  return c.json({
    window: { days, startDateUtc: start, cutoffDateUtc: CUTOFF_DATE },
    pagination: { page, pageSize, total, totalPages: Math.max(1, Math.ceil(total / pageSize)) },
    regions: regionsRes.results.map((r) => r.region),
    items,
  });
});

app.get("/api/stations/:stationId", async (c) => {
  const stationId = c.req.param("stationId").trim();
  const days = parseIntClamped(c.req.query("days"), 60, 30, 180);
  const start = windowStartDate(days);

  const station = await c.env.DB.prepare(
    `SELECT s.*, c.name AS customer_name, c.segment AS customer_segment,
            p.name AS provider_name, p.specialty AS provider_specialty
     FROM stations s
     JOIN customers c ON c.customer_id = s.customer_id
     JOIN providers p ON p.provider_id = s.provider_id
     WHERE s.station_id = ?`
  )
    .bind(stationId)
    .first();

  if (!station) return c.json({ error: `Estación ${stationId} no encontrada.` }, 404);

  const tanks = await c.env.DB.prepare(
    `SELECT
      t.tank_id, t.product_id, pr.name AS product_name, t.capacity_l, t.nominal_sales_l_day,
      COUNT(d.operational_date) AS days_count,
      SUM(CASE WHEN d.quality_status = 'REVIEW_DATA' THEN 1 ELSE 0 END) AS review_days,
      SUM(CASE WHEN d.alert_level = 'ALERT' THEN 1 ELSE 0 END) AS alert_days,
      SUM(CASE WHEN d.alert_level = 'WATCH' THEN 1 ELSE 0 END) AS watch_days,
      SUM(CASE WHEN d.quality_status = 'VALID_INPUT' THEN d.sales_l ELSE 0 END) AS total_sales_l,
      SUM(CASE WHEN d.deviation_l IS NOT NULL THEN d.deviation_l ELSE 0 END) AS net_deviation_l,
      SUM(CASE WHEN d.abs_deviation_l IS NOT NULL THEN d.abs_deviation_l ELSE 0 END) AS sum_abs_deviation_l,
      MAX(CASE WHEN d.abs_deviation_l IS NOT NULL THEN d.abs_deviation_l ELSE 0 END) AS max_abs_deviation_l
     FROM tanks t
     JOIN products pr ON pr.product_id = t.product_id
     LEFT JOIN daily_reconciliation d
       ON d.tank_id = t.tank_id AND d.operational_date BETWEEN ? AND ?
     WHERE t.station_id = ?
     GROUP BY t.tank_id, t.product_id, pr.name, t.capacity_l, t.nominal_sales_l_day
     ORDER BY t.tank_id`
  )
    .bind(start, CUTOFF_DATE, stationId)
    .all();

  const equipment = await c.env.DB.prepare("SELECT * FROM equipment WHERE station_id = ? ORDER BY equipment_id")
    .bind(stationId)
    .all();

  const workOrders = await c.env.DB.prepare("SELECT * FROM work_orders WHERE station_id = ? ORDER BY opened_at DESC")
    .bind(stationId)
    .all();

  const incidents = await c.env.DB.prepare("SELECT * FROM incidents WHERE station_id = ? ORDER BY created_at_utc DESC")
    .bind(stationId)
    .all();

  return c.json({
    window: { days, startDateUtc: start, cutoffDateUtc: CUTOFF_DATE },
    station,
    tanks: tanks.results,
    equipment: equipment.results,
    workOrders: workOrders.results,
    incidents: incidents.results,
  });
});

app.get("/api/tanks/:tankId/series", async (c) => {
  const tankId = c.req.param("tankId").trim();
  const days = parseIntClamped(c.req.query("days"), 90, 30, 180);
  const start = windowStartDate(days);

  const tank = await c.env.DB.prepare(
    `SELECT t.*, p.name AS product_name, s.name AS station_name, s.region
     FROM tanks t
     JOIN products p ON p.product_id = t.product_id
     JOIN stations s ON s.station_id = t.station_id
     WHERE t.tank_id = ?`
  )
    .bind(tankId)
    .first();

  if (!tank) return c.json({ error: `Depósito ${tankId} no encontrado.` }, 404);

  const series = await c.env.DB.prepare(
    `SELECT * FROM daily_reconciliation
     WHERE tank_id = ? AND operational_date BETWEEN ? AND ?
     ORDER BY operational_date ASC`
  )
    .bind(tankId, start, CUTOFF_DATE)
    .all();

  return c.json({
    window: { days, startDateUtc: start, cutoffDateUtc: CUTOFF_DATE },
    tank,
    series: series.results,
  });
});

app.get("/api/tanks/:tankId/movements", async (c) => {
  const tankId = c.req.param("tankId").trim();
  const opDate = (c.req.query("date") ?? "").trim();

  let res;
  if (opDate) {
    res = await c.env.DB.prepare(
      `SELECT * FROM raw_movements
       WHERE tank_id = ? AND operational_date = ?
       ORDER BY event_at ASC`
    )
      .bind(tankId, opDate)
      .all();
  } else {
    res = await c.env.DB.prepare(
      `SELECT * FROM raw_movements
       WHERE tank_id = ?
       ORDER BY operational_date DESC, event_at DESC
       LIMIT 100`
    )
      .bind(tankId)
      .all();
  }

  return c.json({ tankId, operationalDate: opDate || null, items: res.results });
});

app.get("/api/quality", async (c) => {
  const stationId = (c.req.query("stationId") ?? "").trim();
  const reason = (c.req.query("reason") ?? "").trim();
  const page = parseIntClamped(c.req.query("page"), 1, 1, 200);
  const pageSize = parseIntClamped(c.req.query("pageSize"), 25, 5, 100);

  const where = ["d.quality_status = 'REVIEW_DATA'"];
  const params: unknown[] = [];
  if (stationId) {
    where.push("d.station_id = ?");
    params.push(stationId);
  }
  if (reason) {
    where.push("d.quality_reasons LIKE ?");
    params.push(`%${reason}%`);
  }

  const countRow = await c.env.DB.prepare(`SELECT COUNT(*) AS cnt FROM daily_reconciliation d WHERE ${where.join(" AND ")}`)
    .bind(...params)
    .first<{ cnt: number }>();
  const total = countRow?.cnt ?? 0;

  const offset = (page - 1) * pageSize;
  const rows = await c.env.DB.prepare(
    `SELECT
      d.operational_date, d.station_id, s.name AS station_name, d.tank_id, d.product_id,
      d.opening_count, d.closing_count, d.sales_count, d.sales_unique,
      d.delivery_count, d.delivery_unique, d.date_errors, d.late_sales_count,
      d.equipment_status, d.quality_reasons, d.hypothesis
     FROM daily_reconciliation d
     JOIN stations s ON s.station_id = d.station_id
     WHERE ${where.join(" AND ")}
     ORDER BY d.operational_date DESC, d.station_id, d.tank_id
     LIMIT ? OFFSET ?`
  )
    .bind(...params, pageSize, offset)
    .all();

  return c.json({
    pagination: { page, pageSize, total, totalPages: Math.max(1, Math.ceil(total / pageSize)) },
    items: rows.results,
  });
});

app.get("/api/equipment", async (c) => {
  const status = (c.req.query("status") ?? "").trim();
  const stationId = (c.req.query("stationId") ?? "").trim();

  const where: string[] = [];
  const params: unknown[] = [];
  if (status) {
    where.push("e.latest_status = ?");
    params.push(status);
  }
  if (stationId) {
    where.push("e.station_id = ?");
    params.push(stationId);
  }
  const whereSql = where.length ? `WHERE ${where.join(" AND ")}` : "";

  const eq = await c.env.DB.prepare(
    `SELECT e.*, s.name AS station_name, s.region, p.name AS provider_name
     FROM equipment e
     JOIN stations s ON s.station_id = e.station_id
     JOIN providers p ON p.provider_id = s.provider_id
     ${whereSql}
     ORDER BY (e.latest_status <> 'online') DESC, e.offline_days_90d DESC, e.stale_days_90d DESC, e.equipment_id ASC`
  )
    .bind(...params)
    .all();

  const wo = await c.env.DB.prepare(
    `SELECT w.*, s.name AS station_name
     FROM work_orders w
     JOIN stations s ON s.station_id = w.station_id
     ORDER BY (w.status <> 'closed') DESC, w.opened_at DESC
     LIMIT 50`
  ).all();

  return c.json({ equipment: eq.results, workOrders: wo.results });
});

app.use("/api/incidents/*", async (c, next) => {
  await next();
  c.header("Cache-Control", "no-store");
});

app.get("/api/incidents", async (c) => {
  c.header("Cache-Control", "no-store");
  const status = (c.req.query("status") ?? "").trim();
  const priority = (c.req.query("priority") ?? "").trim();
  const stationId = (c.req.query("stationId") ?? "").trim();

  const where: string[] = [];
  const params: unknown[] = [];
  if (status) {
    where.push("i.status = ?");
    params.push(status);
  }
  if (priority) {
    where.push("i.priority = ?");
    params.push(priority);
  }
  if (stationId) {
    where.push("i.station_id = ?");
    params.push(stationId);
  }
  const whereSql = where.length ? `WHERE ${where.join(" AND ")}` : "";

  const rows = await c.env.DB.prepare(
    `SELECT i.*, s.name AS station_name, s.region,
      (SELECT COUNT(*) FROM incident_comments ic WHERE ic.incident_id = i.incident_id) AS comment_count,
      (SELECT COUNT(*) FROM simulated_comms sc WHERE sc.incident_id = i.incident_id) AS comms_count
     FROM incidents i
     JOIN stations s ON s.station_id = i.station_id
     ${whereSql}
     ORDER BY i.updated_at_utc DESC, i.created_at_utc DESC`
  )
    .bind(...params)
    .all();

  return c.json({ items: rows.results });
});

app.post("/api/incidents", async (c) => {
  const parsed = await parseJsonBody<{
    station_id?: string;
    tank_id?: string;
    operational_date?: string;
    alert_type?: string;
    deviation_l?: number | null;
    hypothesis?: string;
    priority?: string;
    assignee?: string;
  }>(c.req.raw);
  if (!parsed.ok) return c.json({ error: "Cuerpo JSON inválido." }, 400);
  const body = parsed.data;

  if (!body.station_id || !body.tank_id || !body.operational_date) {
    return c.json({ error: "station_id, tank_id y operational_date son obligatorios." }, 400);
  }
  const tankExists = await c.env.DB.prepare("SELECT tank_id FROM tanks WHERE tank_id = ? AND station_id = ?")
    .bind(body.tank_id, body.station_id)
    .first();
  if (!tankExists) {
    return c.json({ error: `Combinación estación/depósito no válida (${body.station_id} / ${body.tank_id}).` }, 404);
  }
  const alertType = (body.alert_type ?? "MANUAL_REVIEW").trim();
  const key = `${body.operational_date}|${body.tank_id}|${alertType}`;

  const existing = await c.env.DB.prepare("SELECT * FROM incidents WHERE idempotency_key = ?").bind(key).first();
  if (existing) {
    return c.json({ created: false, incident: existing }, 200);
  }

  const priority = VALID_PRIORITIES.has(body.priority ?? "") ? body.priority! : "Media";
  const assignee = (body.assignee ?? "Sin asignar").trim() || "Sin asignar";
  const hypothesis =
    (body.hypothesis ?? "Desviación bajo investigación operativa (no diagnóstico de fuga).").trim();
  const nowUtc = new Date().toISOString();
  const incidentId = `INC-${crypto.randomUUID().slice(0, 8).toUpperCase()}`;

  await c.env.DB.prepare(
    `INSERT INTO incidents (
      incident_id, idempotency_key, station_id, tank_id, operational_date,
      alert_type, deviation_l, hypothesis, priority, status, assignee, created_at_utc, updated_at_utc
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Abierta', ?, ?, ?)`
  )
    .bind(
      incidentId,
      key,
      body.station_id,
      body.tank_id,
      body.operational_date,
      alertType,
      body.deviation_l ?? null,
      hypothesis,
      priority,
      assignee,
      nowUtc,
      nowUtc
    )
    .run();

  await c.env.DB.prepare(
    `INSERT INTO incident_history (history_id, incident_id, field_changed, old_value, new_value, changed_by, changed_at_utc)
     VALUES (?, ?, 'status', NULL, 'Abierta', ?, ?)`
  )
    .bind(`HIS-${crypto.randomUUID().slice(0, 8)}`, incidentId, assignee, nowUtc)
    .run();

  const created = await c.env.DB.prepare("SELECT * FROM incidents WHERE incident_id = ?").bind(incidentId).first();
  return c.json({ created: true, incident: created }, 201);
});

app.get("/api/incidents/:incidentId", async (c) => {
  const incidentId = c.req.param("incidentId").trim();
  const incident = await c.env.DB.prepare(
    `SELECT i.*, s.name AS station_name, s.region,
            cu.name AS customer_name, pr.name AS provider_name
     FROM incidents i
     JOIN stations s ON s.station_id = i.station_id
     JOIN customers cu ON cu.customer_id = s.customer_id
     JOIN providers pr ON pr.provider_id = s.provider_id
     WHERE i.incident_id = ?`
  )
    .bind(incidentId)
    .first<{ tank_id: string; operational_date: string }>();

  if (!incident) return c.json({ error: `Incidencia ${incidentId} no encontrada.` }, 404);

  const evidence = await c.env.DB.prepare(
    "SELECT * FROM daily_reconciliation WHERE tank_id = ? AND operational_date = ?"
  )
    .bind(incident.tank_id, incident.operational_date)
    .first();

  const movements = await c.env.DB.prepare(
    "SELECT * FROM raw_movements WHERE tank_id = ? AND operational_date = ? ORDER BY event_at ASC"
  )
    .bind(incident.tank_id, incident.operational_date)
    .all();

  const comments = await c.env.DB.prepare(
    "SELECT * FROM incident_comments WHERE incident_id = ? ORDER BY created_at_utc ASC"
  )
    .bind(incidentId)
    .all();

  const history = await c.env.DB.prepare(
    "SELECT * FROM incident_history WHERE incident_id = ? ORDER BY changed_at_utc DESC"
  )
    .bind(incidentId)
    .all();

  const comms = await c.env.DB.prepare(
    "SELECT * FROM simulated_comms WHERE incident_id = ? ORDER BY created_at_utc DESC"
  )
    .bind(incidentId)
    .all();

  return c.json({
    incident,
    evidence,
    movements: movements.results,
    comments: comments.results,
    history: history.results,
    simulatedComms: comms.results,
  });
});

app.patch("/api/incidents/:incidentId", async (c) => {
  const incidentId = c.req.param("incidentId").trim();
  const parsed = await parseJsonBody<{ status?: string; priority?: string; assignee?: string; changedBy?: string }>(c.req.raw);
  if (!parsed.ok) return c.json({ error: "Cuerpo JSON inválido." }, 400);
  const body = parsed.data;

  const current = await c.env.DB.prepare("SELECT * FROM incidents WHERE incident_id = ?")
    .bind(incidentId)
    .first<{ status: string; priority: string; assignee: string }>();
  if (!current) return c.json({ error: `Incidencia ${incidentId} no encontrada.` }, 404);

  const nextStatus = body.status && VALID_STATUSES.has(body.status) ? body.status : current.status;
  const nextPriority = body.priority && VALID_PRIORITIES.has(body.priority) ? body.priority : current.priority;
  const nextAssignee = body.assignee !== undefined && body.assignee.trim() ? body.assignee.trim() : current.assignee;
  const actor = (body.changedBy ?? "Operador Demo").trim() || "Operador Demo";
  const nowUtc = new Date().toISOString();

  await c.env.DB.prepare(
    `UPDATE incidents SET status = ?, priority = ?, assignee = ?, updated_at_utc = ? WHERE incident_id = ?`
  )
    .bind(nextStatus, nextPriority, nextAssignee, nowUtc, incidentId)
    .run();

  const changes: Array<[string, string, string]> = [];
  if (nextStatus !== current.status) changes.push(["status", current.status, nextStatus]);
  if (nextPriority !== current.priority) changes.push(["priority", current.priority, nextPriority]);
  if (nextAssignee !== current.assignee) changes.push(["assignee", current.assignee, nextAssignee]);

  for (const [field, oldVal, newVal] of changes) {
    await c.env.DB.prepare(
      `INSERT INTO incident_history (history_id, incident_id, field_changed, old_value, new_value, changed_by, changed_at_utc)
       VALUES (?, ?, ?, ?, ?, ?, ?)`
    )
      .bind(`HIS-${crypto.randomUUID().slice(0, 8)}`, incidentId, field, oldVal, newVal, actor, nowUtc)
      .run();
  }

  const updated = await c.env.DB.prepare("SELECT * FROM incidents WHERE incident_id = ?").bind(incidentId).first();
  return c.json({ incident: updated, changesRecorded: changes.length });
});

app.post("/api/incidents/:incidentId/comments", async (c) => {
  const incidentId = c.req.param("incidentId").trim();
  const parsed = await parseJsonBody<{ author?: string; body?: string }>(c.req.raw);
  if (!parsed.ok) return c.json({ error: "Cuerpo JSON inválido." }, 400);
  const body = parsed.data;
  if (!body.body || !body.body.trim()) {
    return c.json({ error: "El comentario no puede estar vacío." }, 400);
  }
  const exists = await c.env.DB.prepare("SELECT incident_id FROM incidents WHERE incident_id = ?").bind(incidentId).first();
  if (!exists) return c.json({ error: `Incidencia ${incidentId} no encontrada.` }, 404);

  const commentId = `COM-${crypto.randomUUID().slice(0, 8)}`;
  const nowUtc = new Date().toISOString();
  const author = (body.author ?? "Operador Demo").trim() || "Operador Demo";
  await c.env.DB.prepare(
    "INSERT INTO incident_comments (comment_id, incident_id, author, body, created_at_utc) VALUES (?, ?, ?, ?, ?)"
  )
    .bind(commentId, incidentId, author, body.body.trim(), nowUtc)
    .run();
  await c.env.DB.prepare("UPDATE incidents SET updated_at_utc = ? WHERE incident_id = ?").bind(nowUtc, incidentId).run();

  return c.json({ comment_id: commentId, incident_id: incidentId, author, body: body.body.trim(), created_at_utc: nowUtc }, 201);
});

app.post("/api/incidents/:incidentId/comms", async (c) => {
  const incidentId = c.req.param("incidentId").trim();
  const parsed = await parseJsonBody<{
    recipient_type?: "cliente" | "mantenimiento";
    recipient_name?: string;
    channel?: string;
    subject?: string;
    body?: string;
  }>(c.req.raw);
  if (!parsed.ok) return c.json({ error: "Cuerpo JSON inválido." }, 400);
  const body = parsed.data;

  const inc = await c.env.DB.prepare("SELECT station_id FROM incidents WHERE incident_id = ?")
    .bind(incidentId)
    .first<{ station_id: string }>();
  if (!inc) return c.json({ error: `Incidencia ${incidentId} no encontrada.` }, 404);

  if (!body.subject?.trim() || !body.body?.trim()) {
    return c.json({ error: "Asunto y mensaje son obligatorios." }, 400);
  }
  const rType = body.recipient_type === "mantenimiento" ? "mantenimiento" : "cliente";
  const commId = `MSG-${crypto.randomUUID().slice(0, 8)}`;
  const nowUtc = new Date().toISOString();

  await c.env.DB.prepare(
    `INSERT INTO simulated_comms (
      comm_id, incident_id, station_id, recipient_type, recipient_name, channel, subject, body, created_at_utc, is_simulated
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)`
  )
    .bind(
      commId,
      incidentId,
      inc.station_id,
      rType,
      (body.recipient_name ?? "Destinatario ficticio").trim(),
      (body.channel ?? "Correo simulado").trim(),
      `[SIMULADO] ${body.subject.trim().replace(/^\[SIMULADO\]\s*/i, "")}`,
      body.body.trim(),
      nowUtc
    )
    .run();

  return c.json(
    {
      comm_id: commId,
      is_simulated: 1,
      notice: "Comunicación registrada únicamente en base de datos local D1. No se ha realizado ningún envío externo.",
      created_at_utc: nowUtc,
    },
    201
  );
});

app.get("/api/reports/station/:stationId", async (c) => {
  const stationId = c.req.param("stationId").trim();
  const days = parseIntClamped(c.req.query("days"), 30, 30, 180);
  const start = windowStartDate(days);

  const station = await c.env.DB.prepare(
    `SELECT s.*, c.name AS customer_name, p.name AS provider_name
     FROM stations s
     JOIN customers c ON c.customer_id = s.customer_id
     JOIN providers p ON p.provider_id = s.provider_id
     WHERE s.station_id = ?`
  )
    .bind(stationId)
    .first();
  if (!station) return c.json({ error: `Estación ${stationId} no encontrada.` }, 404);

  const tanks = await c.env.DB.prepare(
    `SELECT
      t.tank_id, t.product_id, pr.name AS product_name, t.capacity_l,
      SUM(CASE WHEN d.quality_status = 'VALID_INPUT' THEN 1 ELSE 0 END) AS valid_days,
      SUM(CASE WHEN d.quality_status = 'REVIEW_DATA' THEN 1 ELSE 0 END) AS review_days,
      SUM(CASE WHEN d.alert_level = 'ALERT' THEN 1 ELSE 0 END) AS alert_days,
      SUM(CASE WHEN d.quality_status = 'VALID_INPUT' THEN d.sales_l ELSE 0 END) AS total_sales_l,
      SUM(CASE WHEN d.deviation_l IS NOT NULL THEN d.deviation_l ELSE 0 END) AS net_deviation_l,
      SUM(CASE WHEN d.abs_deviation_l IS NOT NULL THEN d.abs_deviation_l ELSE 0 END) AS sum_abs_deviation_l
     FROM tanks t
     JOIN products pr ON pr.product_id = t.product_id
     LEFT JOIN daily_reconciliation d ON d.tank_id = t.tank_id AND d.operational_date BETWEEN ? AND ?
     WHERE t.station_id = ?
     GROUP BY t.tank_id, t.product_id, pr.name, t.capacity_l
     ORDER BY t.tank_id`
  )
    .bind(start, CUTOFF_DATE, stationId)
    .all();

  const exceptions = await c.env.DB.prepare(
    `SELECT operational_date, tank_id, deviation_l, deviation_pct, alert_level, alert_type, quality_reasons, hypothesis
     FROM daily_reconciliation
     WHERE station_id = ? AND operational_date BETWEEN ? AND ? AND alert_level IN ('ALERT', 'REVIEW_DATA')
     ORDER BY operational_date DESC
     LIMIT 30`
  )
    .bind(stationId, start, CUTOFF_DATE)
    .all();

  const incidents = await c.env.DB.prepare("SELECT * FROM incidents WHERE station_id = ? ORDER BY created_at_utc DESC")
    .bind(stationId)
    .all();

  return c.json({
    reportType: "station",
    generatedAtUtc: new Date().toISOString(),
    window: { days, startDateUtc: start, cutoffDateUtc: CUTOFF_DATE },
    disclaimer: "Informe sintético de demostración. Ninguna desviación equivale a fuga confirmada ni certifica cumplimiento MI-IP 04 / EPA.",
    station,
    tanks: tanks.results,
    exceptions: exceptions.results,
    incidents: incidents.results,
  });
});

app.get("/api/reports/consolidated", async (c) => {
  const days = parseIntClamped(c.req.query("days"), 30, 30, 180);
  const start = windowStartDate(days);

  const summary = await c.env.DB.prepare(
    `SELECT
      COUNT(DISTINCT station_id) AS stations_count,
      COUNT(DISTINCT tank_id) AS tanks_count,
      COUNT(*) AS tank_days,
      SUM(CASE WHEN quality_status = 'VALID_INPUT' THEN 1 ELSE 0 END) AS valid_days,
      SUM(CASE WHEN quality_status = 'REVIEW_DATA' THEN 1 ELSE 0 END) AS review_days,
      SUM(CASE WHEN alert_level = 'ALERT' THEN 1 ELSE 0 END) AS alert_days,
      SUM(CASE WHEN quality_status = 'VALID_INPUT' THEN sales_l ELSE 0 END) AS total_sales_l,
      SUM(CASE WHEN deviation_l IS NOT NULL THEN deviation_l ELSE 0 END) AS net_deviation_l,
      SUM(CASE WHEN abs_deviation_l IS NOT NULL THEN abs_deviation_l ELSE 0 END) AS sum_abs_deviation_l
     FROM daily_reconciliation
     WHERE operational_date BETWEEN ? AND ?`
  )
    .bind(start, CUTOFF_DATE)
    .first();

  const byRegion = await c.env.DB.prepare(
    `SELECT
      s.region,
      COUNT(DISTINCT s.station_id) AS stations,
      SUM(CASE WHEN d.alert_level = 'ALERT' THEN 1 ELSE 0 END) AS alert_days,
      SUM(CASE WHEN d.quality_status = 'REVIEW_DATA' THEN 1 ELSE 0 END) AS review_days,
      SUM(CASE WHEN d.deviation_l IS NOT NULL THEN d.deviation_l ELSE 0 END) AS net_deviation_l,
      SUM(CASE WHEN d.abs_deviation_l IS NOT NULL THEN d.abs_deviation_l ELSE 0 END) AS sum_abs_deviation_l
     FROM daily_reconciliation d
     JOIN stations s ON s.station_id = d.station_id
     WHERE d.operational_date BETWEEN ? AND ?
     GROUP BY s.region
     ORDER BY alert_days DESC, sum_abs_deviation_l DESC`
  )
    .bind(start, CUTOFF_DATE)
    .all();

  const byAlertType = await c.env.DB.prepare(
    `SELECT alert_type, COUNT(*) AS count
     FROM daily_reconciliation
     WHERE operational_date BETWEEN ? AND ? AND alert_level IN ('ALERT', 'REVIEW_DATA', 'WATCH')
     GROUP BY alert_type
     ORDER BY count DESC`
  )
    .bind(start, CUTOFF_DATE)
    .all();

  return c.json({
    reportType: "consolidated",
    generatedAtUtc: new Date().toISOString(),
    window: { days, startDateUtc: start, cutoffDateUtc: CUTOFF_DATE },
    disclaimer: "Informe consolidado sintético de portfolio. No regulatorio; ninguna desviación equivale a fuga confirmada.",
    summary,
    byRegion: byRegion.results,
    byAlertType: byAlertType.results,
  });
});

app.get("/api/export/csv", async (c) => {
  const scope = c.req.query("scope") ?? "stations";
  const days = parseIntClamped(c.req.query("days"), 30, 30, 180);
  const start = windowStartDate(days);
  const tankId = (c.req.query("tankId") ?? "").trim();

  let headers: string[] = [];
  let rows: Record<string, unknown>[] = [];
  let filename = `monigas_${scope}_${CUTOFF_DATE}.csv`;

  if (scope === "reconciliation" && tankId) {
    const res = await c.env.DB.prepare(
      `SELECT operational_date, station_id, tank_id, product_id, opening_l, deliveries_l, sales_l, adjustments_l,
              measured_l, theoretical_l, deviation_l, deviation_pct, cum_deviation_l, asof_deviation_l,
              quality_status, alert_level, alert_type
       FROM daily_reconciliation
       WHERE tank_id = ? AND operational_date BETWEEN ? AND ?
       ORDER BY operational_date ASC`
    )
      .bind(tankId, start, CUTOFF_DATE)
      .all<Record<string, unknown>>();
    rows = res.results;
    headers = rows.length ? Object.keys(rows[0]) : ["operational_date", "tank_id"];
    filename = `monigas_${tankId}_${days}d_${CUTOFF_DATE}.csv`;
  } else if (scope === "quality") {
    const res = await c.env.DB.prepare(
      `SELECT operational_date, station_id, tank_id, product_id, opening_count, closing_count,
              sales_count, sales_unique, delivery_count, delivery_unique, date_errors, equipment_status, quality_reasons
       FROM daily_reconciliation
       WHERE quality_status = 'REVIEW_DATA'
       ORDER BY operational_date DESC
       LIMIT 500`
    ).all<Record<string, unknown>>();
    rows = res.results;
    headers = rows.length ? Object.keys(rows[0]) : ["operational_date", "tank_id", "quality_reasons"];
  } else if (scope === "incidents") {
    const res = await c.env.DB.prepare(
      `SELECT incident_id, station_id, tank_id, operational_date, alert_type, deviation_l, priority, status, assignee, created_at_utc
       FROM incidents ORDER BY created_at_utc DESC`
    ).all<Record<string, unknown>>();
    rows = res.results;
    headers = rows.length ? Object.keys(rows[0]) : ["incident_id", "station_id", "status"];
  } else {
    const res = await c.env.DB.prepare(
      `SELECT s.station_id, s.name, s.region, s.station_type,
              SUM(CASE WHEN d.quality_status = 'VALID_INPUT' THEN 1 ELSE 0 END) AS valid_days,
              SUM(CASE WHEN d.quality_status = 'REVIEW_DATA' THEN 1 ELSE 0 END) AS review_days,
              SUM(CASE WHEN d.alert_level = 'ALERT' THEN 1 ELSE 0 END) AS alert_days,
              SUM(CASE WHEN d.deviation_l IS NOT NULL THEN d.deviation_l ELSE 0 END) AS net_deviation_l,
              SUM(CASE WHEN d.abs_deviation_l IS NOT NULL THEN d.abs_deviation_l ELSE 0 END) AS sum_abs_deviation_l
       FROM stations s
       LEFT JOIN daily_reconciliation d ON d.station_id = s.station_id AND d.operational_date BETWEEN ? AND ?
       GROUP BY s.station_id, s.name, s.region, s.station_type
       ORDER BY alert_days DESC, sum_abs_deviation_l DESC`
    )
      .bind(start, CUTOFF_DATE)
      .all<Record<string, unknown>>();
    rows = res.results;
    headers = rows.length ? Object.keys(rows[0]) : ["station_id", "name"];
  }

  const csvLines = [headers.join(",")];
  for (const r of rows) {
    csvLines.push(headers.map((h) => escapeCsvCell(r[h])).join(","));
  }

  return new Response(csvLines.join("\r\n") + "\r\n", {
    status: 200,
    headers: {
      "Content-Type": "text/csv; charset=utf-8",
      "Content-Disposition": `attachment; filename="${filename}"`,
    },
  });
});

// Fallback: serve React SPA static assets from Cloudflare ASSETS binding
app.all("*", (c) => c.env.ASSETS.fetch(c.req.raw));

export default app;
