import React, { useEffect, useState } from "react";
import { apiGet, apiSend, fmtNum, fmtSigned } from "../api";
import { PriorityTag } from "../components/StatusTag";

interface IncidentSummary {
  incident_id: string;
  station_id: string;
  station_name: string;
  region: string;
  tank_id: string;
  operational_date: string;
  alert_type: string;
  deviation_l: number | null;
  hypothesis: string;
  priority: string;
  status: string;
  assignee: string;
  created_at_utc: string;
  updated_at_utc: string;
  comment_count: number;
  comms_count: number;
}

interface IncidentDetailResp {
  incident: IncidentSummary & { customer_name: string; provider_name: string };
  evidence: {
    opening_l: number | null;
    deliveries_l: number;
    sales_l: number | null;
    adjustments_l: number;
    theoretical_l: number | null;
    measured_l: number | null;
    deviation_l: number | null;
    deviation_pct: number | null;
    cum_deviation_l: number | null;
    robust_z: number | null;
    cusum_neg: number | null;
    quality_status: string;
    quality_reasons: string;
  } | null;
  comments: Array<{ comment_id: string; author: string; body: string; created_at_utc: string }>;
  history: Array<{ history_id: string; field_changed: string; old_value: string | null; new_value: string; changed_by: string; changed_at_utc: string }>;
  simulatedComms: Array<{ comm_id: string; recipient_type: string; recipient_name: string; channel: string; subject: string; body: string; created_at_utc: string }>;
}

interface Props {
  selectedIncidentId: string | null;
  onSelectIncident: (id: string | null) => void;
  onOpenTank: (stationId: string, tankId: string, focusDate?: string) => void;
}

export const IncidentsView: React.FC<Props> = ({ selectedIncidentId, onSelectIncident, onOpenTank }) => {
  const [items, setItems] = useState<IncidentSummary[]>([]);
  const [detail, setDetail] = useState<IncidentDetailResp | null>(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Edit state
  const [editStatus, setEditStatus] = useState("");
  const [editPriority, setEditPriority] = useState("");
  const [editAssignee, setEditAssignee] = useState("");
  const [commentBody, setCommentBody] = useState("");
  const [commType, setCommType] = useState<"cliente" | "mantenimiento">("mantenimiento");
  const [commSubject, setCommSubject] = useState("");
  const [commBody, setCommBody] = useState("");
  const [feedback, setFeedback] = useState<string | null>(null);

  const loadList = () => {
    setLoading(true);
    setError(null);
    const qs = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
    apiGet<{ items: IncidentSummary[] }>(`/api/incidents${qs}`)
      .then((res) => {
        setItems(res.items);
        if (res.items.length === 0) {
          onSelectIncident(null);
          setDetail(null);
        } else if (!selectedIncidentId || !res.items.some((x) => x.incident_id === selectedIncidentId)) {
          onSelectIncident(res.items[0].incident_id);
        }
      })
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  };

  const loadDetail = (id: string) => {
    apiGet<IncidentDetailResp>(`/api/incidents/${encodeURIComponent(id)}`)
      .then((res) => {
        setDetail(res);
        setEditStatus(res.incident.status);
        setEditPriority(res.incident.priority);
        setEditAssignee(res.incident.assignee);
        setCommSubject(`Verificación operativa en ${res.incident.station_id} / ${res.incident.tank_id} (${res.incident.operational_date})`);
        setCommBody(
          `Comunicación simulada (sin envío real). Solicitamos revisar registros y sonda de ${res.incident.tank_id} en fecha ${res.incident.operational_date} por alerta ${res.incident.alert_type}. No equivale a diagnóstico de fuga.`
        );
      })
      .catch(() => setDetail(null));
  };

  useEffect(loadList, [statusFilter]);
  useEffect(() => {
    if (selectedIncidentId) loadDetail(selectedIncidentId);
  }, [selectedIncidentId]);

  const saveWorkflow = async () => {
    if (!detail) return;
    setFeedback(null);
    try {
      await apiSend(`/api/incidents/${encodeURIComponent(detail.incident.incident_id)}`, "PATCH", {
        status: editStatus,
        priority: editPriority,
        assignee: editAssignee,
        changedBy: "Alfonso Cifuentes (Operaciones)",
      });
      setFeedback("Cambios guardados en Cloudflare D1 y registrados en el historial.");
      loadList();
      loadDetail(detail.incident.incident_id);
    } catch (e) {
      setFeedback(`Error: ${(e as Error).message}`);
    }
  };

  const addComment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!detail || !commentBody.trim()) return;
    setFeedback(null);
    try {
      await apiSend(`/api/incidents/${encodeURIComponent(detail.incident.incident_id)}/comments`, "POST", {
        author: "Alfonso Cifuentes (Operaciones)",
        body: commentBody.trim(),
      });
      setCommentBody("");
      setFeedback("Comentario añadido en D1.");
      loadDetail(detail.incident.incident_id);
    } catch (err) {
      setFeedback(`Error: ${(err as Error).message}`);
    }
  };

  const sendSimulatedComm = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!detail || !commSubject.trim() || !commBody.trim()) return;
    setFeedback(null);
    try {
      const recipientName = commType === "mantenimiento" ? detail.incident.provider_name : detail.incident.customer_name;
      await apiSend(`/api/incidents/${encodeURIComponent(detail.incident.incident_id)}/comms`, "POST", {
        recipient_type: commType,
        recipient_name: recipientName,
        channel: "Correo simulado",
        subject: commSubject.trim(),
        body: commBody.trim(),
      });
      setFeedback("Comunicación SIMULADA registrada en D1. No se ha enviado ningún correo real.");
      loadDetail(detail.incident.incident_id);
    } catch (err) {
      setFeedback(`Error: ${(err as Error).message}`);
    }
  };

  return (
    <>
      <div className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Gestión de incidencias operativas (persistencia D1)</h2>
            <div className="panel-meta">Seguimiento por prioridad, estado, asignación, comentarios, historial de cambios y comunicaciones simuladas.</div>
          </div>
          <div className="toolbar" style={{ marginBottom: 0 }}>
            <select className="select" aria-label="Filtrar estado incidencia" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="">Todos los estados</option>
              <option value="Abierta">Abierta</option>
              <option value="En investigacion">En investigación</option>
              <option value="En seguimiento">En seguimiento</option>
              <option value="Resuelta">Resuelta</option>
              <option value="Cerrada">Cerrada</option>
            </select>
            <a className="btn" href="/api/export/csv?scope=incidents">Exportar CSV</a>
          </div>
        </div>

        {loading ? (
          <div className="state-box">Cargando incidencias...</div>
        ) : error ? (
          <div className="state-box state-error">{error}</div>
        ) : items.length === 0 ? (
          <div className="state-box">Sin incidencias para el filtro seleccionado.</div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">ID</th>
                  <th scope="col">Fecha UTC</th>
                  <th scope="col">Estación / Depósito</th>
                  <th scope="col">Tipo alerta</th>
                  <th scope="col" className="num">Desv. (L)</th>
                  <th scope="col">Prioridad</th>
                  <th scope="col">Estado</th>
                  <th scope="col">Asignado a</th>
                </tr>
              </thead>
              <tbody>
                {items.map((inc) => (
                  <tr
                    key={inc.incident_id}
                    style={inc.incident_id === selectedIncidentId ? { background: "#eff4ff" } : undefined}
                  >
                    <td>
                      <button type="button" className="btn-link mono" onClick={() => onSelectIncident(inc.incident_id)}>
                        {inc.incident_id}
                      </button>
                    </td>
                    <td className="mono">{inc.operational_date}</td>
                    <td><span className="mono">{inc.tank_id}</span> ({inc.station_name})</td>
                    <td className="mono">{inc.alert_type}</td>
                    <td className="num">{fmtSigned(inc.deviation_l, "")}</td>
                    <td><PriorityTag priority={inc.priority} /></td>
                    <td>{inc.status === "En investigacion" ? "En investigación" : inc.status}</td>
                    <td>{inc.assignee}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {detail && (
        <div className="panel">
          <div className="panel-header">
            <div>
              <h3 className="panel-title">
                Expediente <span className="mono">{detail.incident.incident_id}</span> — {detail.incident.tank_id} ({detail.incident.operational_date} UTC)
              </h3>
              <div className="panel-meta">
                {detail.incident.station_name} · Operador ficticio: {detail.incident.customer_name} · Mant. ficticio: {detail.incident.provider_name}
              </div>
            </div>
            <button
              type="button"
              className="btn"
              onClick={() => onOpenTank(detail.incident.station_id, detail.incident.tank_id, detail.incident.operational_date)}
            >
              Ver serie temporal y movimientos
            </button>
          </div>

          <div className="disclaimer-box">
            <strong>Hipótesis inicial (no diagnóstica):</strong> {detail.incident.hypothesis}
          </div>

          {feedback && <div className="disclaimer-box" style={{ borderLeftColor: "#1d4ed8", background: "#eff4ff" }}>{feedback}</div>}

          {detail.evidence && (
            <dl className="detail-list" style={{ marginBottom: 14 }}>
              <div><dt>Apertura / Medido</dt><dd>{fmtNum(detail.evidence.opening_l)} L / {fmtNum(detail.evidence.measured_l)} L</dd></div>
              <div><dt>Recep. / Ventas / Ajuste</dt><dd>{fmtNum(detail.evidence.deliveries_l)} / {fmtNum(detail.evidence.sales_l)} / {fmtSigned(detail.evidence.adjustments_l)}</dd></div>
              <div><dt>Teórico / Desviación</dt><dd>{fmtNum(detail.evidence.theoretical_l)} L / {fmtSigned(detail.evidence.deviation_l)}</dd></div>
              <div><dt>Acumulado / z robusta</dt><dd>{fmtSigned(detail.evidence.cum_deviation_l)} / {detail.evidence.robust_z !== null ? fmtNum(detail.evidence.robust_z, 2) : "—"}</dd></div>
            </dl>
          )}

          <div className="toolbar" style={{ padding: "10px 0", borderTop: "1px solid #e6ebf1", borderBottom: "1px solid #e6ebf1" }}>
            <label>
              Estado:{" "}
              <select className="select" value={editStatus} onChange={(e) => setEditStatus(e.target.value)}>
                <option value="Abierta">Abierta</option>
                <option value="En investigacion">En investigación</option>
                <option value="En seguimiento">En seguimiento</option>
                <option value="Resuelta">Resuelta</option>
                <option value="Cerrada">Cerrada</option>
              </select>
            </label>
            <label>
              Prioridad:{" "}
              <select className="select" value={editPriority} onChange={(e) => setEditPriority(e.target.value)}>
                <option value="Baja">Baja</option>
                <option value="Media">Media</option>
                <option value="Alta">Alta</option>
                <option value="Critica">Crítica</option>
              </select>
            </label>
            <label>
              Asignado a:{" "}
              <input className="input" value={editAssignee} onChange={(e) => setEditAssignee(e.target.value)} />
            </label>
            <button type="button" className="btn btn-primary" onClick={saveWorkflow}>Guardar cambios</button>
          </div>

          <div className="grid-2" style={{ marginTop: 14 }}>
            <div>
              <h4 style={{ margin: "0 0 8px", fontSize: 13 }}>Comentarios e historial de cambios</h4>
              <form onSubmit={addComment} style={{ display: "flex", gap: 6, marginBottom: 10 }}>
                <input
                  className="input"
                  style={{ flex: 1 }}
                  placeholder="Añadir nota técnica de investigación..."
                  value={commentBody}
                  onChange={(e) => setCommentBody(e.target.value)}
                />
                <button type="submit" className="btn">Añadir</button>
              </form>
              {detail.comments.map((c) => (
                <div key={c.comment_id} style={{ border: "1px solid #e6ebf1", borderRadius: 4, padding: 8, marginBottom: 6 }}>
                  <div className="panel-meta"><strong>{c.author}</strong> · <span className="mono">{c.created_at_utc.slice(0, 19)}Z</span></div>
                  <div>{c.body}</div>
                </div>
              ))}
              <h5 style={{ margin: "12px 0 6px", fontSize: 12, color: "#475467" }}>Historial de auditoría</h5>
              <ul style={{ margin: 0, paddingLeft: 18, fontSize: 12, color: "#475467" }}>
                {detail.history.map((h) => (
                  <li key={h.history_id}>
                    <span className="mono">{h.changed_at_utc.slice(0, 19)}Z</span> — <strong>{h.field_changed}</strong>: {h.old_value ?? "—"} → <strong>{h.new_value}</strong> ({h.changed_by})
                  </li>
                ))}
              </ul>
            </div>

            <div>
              <h4 style={{ margin: "0 0 8px", fontSize: 13 }}>Comunicación SIMULADA con cliente o mantenimiento</h4>
              <div className="disclaimer-box" style={{ marginBottom: 8 }}>
                <strong>Aviso:</strong> Ninguna acción envía correos, SMS ni avisos reales. Todo queda registrado en D1 marcado como <code>[SIMULADO]</code>.
              </div>
              <form onSubmit={sendSimulatedComm} style={{ display: "flex", flexDirection: "column", gap: 6, marginBottom: 10 }}>
                <select className="select" value={commType} onChange={(e) => setCommType(e.target.value as "cliente" | "mantenimiento")}>
                  <option value="mantenimiento">Mantenimiento ficticio ({detail.incident.provider_name})</option>
                  <option value="cliente">Cliente / operador ficticio ({detail.incident.customer_name})</option>
                </select>
                <input className="input" value={commSubject} onChange={(e) => setCommSubject(e.target.value)} placeholder="Asunto" />
                <textarea className="textarea" rows={3} value={commBody} onChange={(e) => setCommBody(e.target.value)} />
                <button type="submit" className="btn btn-primary">Registrar comunicación simulada</button>
              </form>
              {detail.simulatedComms.map((m) => (
                <div key={m.comm_id} style={{ border: "1px solid #fcd34d", background: "#fffbeb", borderRadius: 4, padding: 8, marginBottom: 6, fontSize: 12 }}>
                  <div><strong>{m.subject}</strong></div>
                  <div className="panel-meta">{m.recipient_type.toUpperCase()}: {m.recipient_name} · {m.channel} · <span className="mono">{m.created_at_utc.slice(0, 19)}Z</span></div>
                  <div style={{ marginTop: 4 }}>{m.body}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </>
  );
};
