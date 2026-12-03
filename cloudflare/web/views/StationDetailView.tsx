import React, { useEffect, useState } from "react";
import { apiGet, fmtNum, fmtSigned } from "../api";
import { EquipmentTag, PriorityTag } from "../components/StatusTag";

interface StationDetailResp {
  station: {
    station_id: string;
    name: string;
    region: string;
    station_type: string;
    customer_name: string;
    customer_segment: string;
    provider_name: string;
    provider_specialty: string;
  };
  tanks: Array<{
    tank_id: string;
    product_id: string;
    product_name: string;
    capacity_l: number;
    nominal_sales_l_day: number;
    days_count: number;
    review_days: number;
    alert_days: number;
    watch_days: number;
    total_sales_l: number;
    net_deviation_l: number;
    sum_abs_deviation_l: number;
    max_abs_deviation_l: number;
  }>;
  equipment: Array<{
    equipment_id: string;
    tank_id: string | null;
    equipment_type: string;
    latest_status: string;
    latest_latency_ms: number | null;
    latest_battery_pct: number | null;
    offline_days_90d: number;
    stale_days_90d: number;
  }>;
  workOrders: Array<{
    order_id: string;
    equipment_id: string;
    opened_at: string;
    closed_at: string | null;
    description: string;
    status: string;
  }>;
  incidents: Array<{
    incident_id: string;
    tank_id: string;
    operational_date: string;
    alert_type: string;
    deviation_l: number | null;
    priority: string;
    status: string;
    assignee: string;
  }>;
}

interface Props {
  stationId: string;
  days: number;
  onOpenTank: (stationId: string, tankId: string) => void;
  onOpenIncident: (incidentId: string) => void;
  onOpenReport: (stationId: string) => void;
}

export const StationDetailView: React.FC<Props> = ({ stationId, days, onOpenTank, onOpenIncident, onOpenReport }) => {
  const [data, setData] = useState<StationDetailResp | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    setError(null);
    apiGet<StationDetailResp>(`/api/stations/${encodeURIComponent(stationId)}?days=${days}`)
      .then(setData)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, [stationId, days]);

  if (loading) return <div className="state-box">Cargando estación {stationId}...</div>;
  if (error || !data) return <div className="state-box state-error">{error ?? "Estación no encontrada"}</div>;

  const s = data.station;
  return (
    <>
      <div className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title"><span className="mono">{s.station_id}</span> — {s.name}</h2>
            <div className="panel-meta">{s.region} · Tipo: {s.station_type} · Operador: {s.customer_name} ({s.customer_segment}) · Mant.: {s.provider_name}</div>
          </div>
          <button type="button" className="btn btn-primary" onClick={() => onOpenReport(s.station_id)}>Abrir informe de estación</button>
        </div>

        <h3 style={{ fontSize: 13, margin: "10px 0 6px" }}>Depósitos de la estación ({days} días UTC)</h3>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Depósito</th>
                <th scope="col">Producto</th>
                <th scope="col" className="num">Capacidad (L)</th>
                <th scope="col" className="num">Alertas (d)</th>
                <th scope="col" className="num">Calidad (d)</th>
                <th scope="col" className="num">Ventas (L)</th>
                <th scope="col" className="num">Desv. neta (L)</th>
                <th scope="col" className="num">Suma abs. (L)</th>
                <th scope="col" className="num">Máx. diaria (L)</th>
              </tr>
            </thead>
            <tbody>
              {data.tanks.map((t) => (
                <tr key={t.tank_id}>
                  <td>
                    <button type="button" className="btn-link mono" onClick={() => onOpenTank(s.station_id, t.tank_id)}>
                      {t.tank_id}
                    </button>
                  </td>
                  <td>{t.product_name} ({t.product_id})</td>
                  <td className="num">{fmtNum(t.capacity_l)}</td>
                  <td className="num">{fmtNum(t.alert_days)}</td>
                  <td className="num">{fmtNum(t.review_days)}</td>
                  <td className="num">{fmtNum(t.total_sales_l)}</td>
                  <td className="num">{fmtSigned(t.net_deviation_l, "")}</td>
                  <td className="num">{fmtNum(t.sum_abs_deviation_l)}</td>
                  <td className="num">{fmtNum(t.max_abs_deviation_l)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="grid-2">
        <div className="panel">
          <h3 className="panel-title" style={{ marginBottom: 8 }}>Salud de equipos ({data.equipment.length})</h3>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Equipo</th>
                  <th scope="col">Tipo</th>
                  <th scope="col">Estado</th>
                  <th scope="col" className="num">Lat. (ms)</th>
                  <th scope="col" className="num">Off/Stale 90d</th>
                </tr>
              </thead>
              <tbody>
                {data.equipment.map((eq) => (
                  <tr key={eq.equipment_id}>
                    <td className="mono">{eq.equipment_id}</td>
                    <td>{eq.equipment_type}</td>
                    <td><EquipmentTag status={eq.latest_status} /></td>
                    <td className="num">{fmtNum(eq.latest_latency_ms)}</td>
                    <td className="num">{eq.offline_days_90d} / {eq.stale_days_90d}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="panel">
          <h3 className="panel-title" style={{ marginBottom: 8 }}>Incidencias y órdenes de mantenimiento</h3>
          {data.incidents.length === 0 ? (
            <div className="panel-meta" style={{ marginBottom: 10 }}>Sin incidencias registradas para {s.station_id}.</div>
          ) : (
            <div className="table-wrap" style={{ marginBottom: 10 }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th scope="col">ID</th>
                    <th scope="col">Depósito / Fecha</th>
                    <th scope="col">Prioridad</th>
                    <th scope="col">Estado</th>
                  </tr>
                </thead>
                <tbody>
                  {data.incidents.map((inc) => (
                    <tr key={inc.incident_id}>
                      <td>
                        <button type="button" className="btn-link mono" onClick={() => onOpenIncident(inc.incident_id)}>
                          {inc.incident_id}
                        </button>
                      </td>
                      <td className="mono">{inc.tank_id} · {inc.operational_date}</td>
                      <td><PriorityTag priority={inc.priority} /></td>
                      <td>{inc.status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {data.workOrders.length > 0 && (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th scope="col">Orden</th>
                    <th scope="col">Equipo</th>
                    <th scope="col">Apertura UTC</th>
                    <th scope="col">Estado</th>
                  </tr>
                </thead>
                <tbody>
                  {data.workOrders.map((wo) => (
                    <tr key={wo.order_id}>
                      <td className="mono">{wo.order_id}</td>
                      <td className="mono">{wo.equipment_id}</td>
                      <td className="mono">{wo.opened_at.slice(0, 10)}</td>
                      <td>{wo.status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </>
  );
};
