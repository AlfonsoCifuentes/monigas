import React, { useEffect, useState } from "react";
import { apiGet, fmtNum } from "../api";
import { EquipmentTag } from "../components/StatusTag";

interface EqRow {
  equipment_id: string;
  station_id: string;
  station_name: string;
  region: string;
  provider_name: string;
  tank_id: string | null;
  equipment_type: string;
  latest_date: string;
  latest_status: string;
  latest_latency_ms: number | null;
  latest_battery_pct: number | null;
  offline_days_90d: number;
  stale_days_90d: number;
}

interface WoRow {
  order_id: string;
  equipment_id: string;
  station_id: string;
  station_name: string;
  opened_at: string;
  closed_at: string | null;
  description: string;
  status: string;
}

interface Props {
  onOpenStation: (stationId: string) => void;
}

export const EquipmentView: React.FC<Props> = ({ onOpenStation }) => {
  const [equipment, setEquipment] = useState<EqRow[]>([]);
  const [workOrders, setWorkOrders] = useState<WoRow[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    setLoading(true);
    setError(null);
    const qs = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
    apiGet<{ equipment: EqRow[]; workOrders: WoRow[] }>(`/api/equipment${qs}`)
      .then((res) => {
        setEquipment(res.equipment);
        setWorkOrders(res.workOrders);
      })
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, [statusFilter]);

  if (loading) return <div className="state-box">Cargando estado de equipos y órdenes de mantenimiento...</div>;
  if (error) return <div className="state-box state-error">{error} <button type="button" className="btn" onClick={load}>Reintentar</button></div>;

  return (
    <>
      <div className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Salud de equipos ({fmtNum(equipment.length)} sondas ATG y gateways)</h2>
            <div className="panel-meta">Última observación al corte UTC. Ordenados priorizando equipos degradados o con incidencias de comunicación en los últimos 90 días.</div>
          </div>
          <select className="select" aria-label="Filtrar estado equipo" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">Todos los estados</option>
            <option value="offline">Solo OFFLINE</option>
            <option value="stale">Solo OBSOLETO (stale)</option>
            <option value="online">Solo ONLINE</option>
          </select>
        </div>

        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Equipo</th>
                <th scope="col">Estación</th>
                <th scope="col">Tipo</th>
                <th scope="col">Estado</th>
                <th scope="col" className="num">Latencia (ms)</th>
                <th scope="col" className="num">Batería (%)</th>
                <th scope="col" className="num">Offline 90d</th>
                <th scope="col" className="num">Stale 90d</th>
                <th scope="col">Proveedor mant. ficticio</th>
              </tr>
            </thead>
            <tbody>
              {equipment.slice(0, 80).map((eq) => (
                <tr key={eq.equipment_id}>
                  <td className="mono">{eq.equipment_id}</td>
                  <td>
                    <button type="button" className="btn-link" onClick={() => onOpenStation(eq.station_id)}>
                      <span className="mono">{eq.station_id}</span> — {eq.station_name}
                    </button>
                  </td>
                  <td>{eq.equipment_type}</td>
                  <td><EquipmentTag status={eq.latest_status} /></td>
                  <td className="num">{fmtNum(eq.latest_latency_ms)}</td>
                  <td className="num">{eq.latest_battery_pct !== null ? `${eq.latest_battery_pct} %` : "—"}</td>
                  <td className="num">{fmtNum(eq.offline_days_90d)}</td>
                  <td className="num">{fmtNum(eq.stale_days_90d)}</td>
                  <td>{eq.provider_name}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="panel">
        <h3 className="panel-title" style={{ marginBottom: 8 }}>Órdenes de mantenimiento simuladas ({workOrders.length})</h3>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Orden</th>
                <th scope="col">Estación</th>
                <th scope="col">Equipo</th>
                <th scope="col">Apertura UTC</th>
                <th scope="col">Cierre UTC</th>
                <th scope="col">Estado</th>
                <th scope="col">Descripción</th>
              </tr>
            </thead>
            <tbody>
              {workOrders.map((wo) => (
                <tr key={wo.order_id}>
                  <td className="mono">{wo.order_id}</td>
                  <td>
                    <button type="button" className="btn-link" onClick={() => onOpenStation(wo.station_id)}>
                      {wo.station_id}
                    </button>
                  </td>
                  <td className="mono">{wo.equipment_id}</td>
                  <td className="mono">{wo.opened_at.slice(0, 10)}</td>
                  <td className="mono">{wo.closed_at ? wo.closed_at.slice(0, 10) : "Abierta"}</td>
                  <td><span className={`tag ${wo.status === "closed" ? "tag-neutral" : "tag-warn"}`}>{wo.status}</span></td>
                  <td>{wo.description}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
};
