import React, { useEffect, useState } from "react";
import { apiGet, apiSend, fmtNum, fmtSigned } from "../api";
import { DeviationChart, SeriesPoint } from "../components/DeviationChart";
import { AlertTag } from "../components/StatusTag";

interface TankSeriesRow extends SeriesPoint {
  station_id: string;
  tank_id: string;
  opening_l: number | null;
  deliveries_l: number;
  sales_l: number | null;
  adjustments_l: number;
  deviation_pct: number | null;
  late_impact_l: number | null;
  robust_z: number | null;
  cusum_neg: number | null;
  cusum_pos: number | null;
  quality_reasons: string;
  hypothesis: string;
}

interface TankSeriesResp {
  tank: {
    tank_id: string;
    station_id: string;
    station_name: string;
    region: string;
    product_id: string;
    product_name: string;
    capacity_l: number;
    nominal_sales_l_day: number;
  };
  series: TankSeriesRow[];
}

interface MovementRow {
  record_id: string;
  movement_kind: string;
  source_ref: string | null;
  operational_date: string;
  event_at: string;
  received_at: string | null;
  volume_l: number;
  extra_info: string | null;
}

interface Props {
  tankId: string;
  days: number;
  initialDate?: string;
  onOpenIncident: (incidentId: string) => void;
}

export const TankDetailView: React.FC<Props> = ({ tankId, days, initialDate, onOpenIncident }) => {
  const [data, setData] = useState<TankSeriesResp | null>(null);
  const [movements, setMovements] = useState<MovementRow[]>([]);
  const [selectedDate, setSelectedDate] = useState<string>(initialDate ?? "");
  const [onlyFlagged, setOnlyFlagged] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);

  useEffect(() => {
    setSelectedDate(initialDate ?? "");
  }, [tankId, initialDate]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    apiGet<TankSeriesResp>(`/api/tanks/${encodeURIComponent(tankId)}/series?days=${days}`)
      .then((res) => {
        if (!active) return;
        setData(res);
        if (!initialDate && res.series.length) {
          const flagged = [...res.series].reverse().find((r) => r.alert_level !== "NONE");
          setSelectedDate(flagged?.operational_date ?? res.series[res.series.length - 1].operational_date);
        }
      })
      .catch((e: Error) => { if (active) setError(e.message); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [tankId, days, initialDate]);

  useEffect(() => {
    if (!tankId) return;
    const qs = selectedDate ? `?date=${encodeURIComponent(selectedDate)}` : "";
    apiGet<{ items: MovementRow[] }>(`/api/tanks/${encodeURIComponent(tankId)}/movements${qs}`)
      .then((res) => setMovements(res.items))
      .catch(() => setMovements([]));
  }, [tankId, selectedDate]);

  const handleCreateIncident = async (row: TankSeriesRow) => {
    setActionMsg(null);
    try {
      const resp = await apiSend<{ created: boolean; incident: { incident_id: string } }>("/api/incidents", "POST", {
        station_id: row.station_id,
        tank_id: row.tank_id,
        operational_date: row.operational_date,
        alert_type: row.alert_type,
        deviation_l: row.deviation_l,
        hypothesis: row.hypothesis,
        priority: row.deviation_l !== null && Math.abs(row.deviation_l) >= 500 ? "Alta" : "Media",
      });
      setActionMsg(
        resp.created
          ? `Incidencia ${resp.incident.incident_id} creada en D1.`
          : `Incidencia ya existente (${resp.incident.incident_id}, alta idempotente).`
      );
      onOpenIncident(resp.incident.incident_id);
    } catch (e) {
      setActionMsg(`Error: ${(e as Error).message}`);
    }
  };

  if (loading) return <div className="state-box">Cargando serie temporal de {tankId}...</div>;
  if (error || !data) return <div className="state-box state-error">{error ?? "Depósito no encontrado"}</div>;

  const visibleSeries = onlyFlagged
    ? [...data.series].reverse().filter((r) => r.alert_level !== "NONE")
    : [...data.series].reverse();

  return (
    <>
      <div className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">
              <span className="mono">{data.tank.tank_id}</span> — {data.tank.product_name} ({data.tank.station_name})
            </h2>
            <div className="panel-meta">
              Capacidad: {fmtNum(data.tank.capacity_l)} L · Venta nominal base: {fmtNum(data.tank.nominal_sales_l_day)} L/día · Región: {data.tank.region}
            </div>
          </div>
          <a className="btn" href={`/api/export/csv?scope=reconciliation&tankId=${encodeURIComponent(tankId)}&days=${days}`}>
            Exportar serie CSV
          </a>
        </div>

        <DeviationChart tankId={tankId} series={data.series} onSelectDate={(d) => setSelectedDate(d)} />
      </div>

      <div className="panel">
        <div className="panel-header">
          <div>
            <h3 className="panel-title">Movimientos y lecturas originales (trazabilidad source_ref)</h3>
            <div className="panel-meta">
              Fecha seleccionada: <span className="mono">{selectedDate || "Últimos registros"}</span>{" "}
              {selectedDate && (
                <button type="button" className="btn-link" onClick={() => setSelectedDate("")} style={{ marginLeft: 8 }}>
                  Ver todos los recientes
                </button>
              )}
            </div>
          </div>
        </div>
        {movements.length === 0 ? (
          <div className="state-box">No hay movimientos de descarga, ajuste o lectura de muestra almacenados para esta fecha (solo se almacenan los últimos 30 días y días con alerta/calidad en D1).</div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Record ID</th>
                  <th scope="col">Tipo</th>
                  <th scope="col">source_ref</th>
                  <th scope="col">Fecha op. UTC</th>
                  <th scope="col">Evento UTC</th>
                  <th scope="col">Recepción UTC</th>
                  <th scope="col" className="num">Volumen (L)</th>
                  <th scope="col">Detalle</th>
                </tr>
              </thead>
              <tbody>
                {movements.map((m) => (
                  <tr key={m.record_id}>
                    <td className="mono">{m.record_id}</td>
                    <td>{m.movement_kind}</td>
                    <td className="mono">{m.source_ref ?? "—"}</td>
                    <td className="mono">{m.operational_date}</td>
                    <td className="mono">{m.event_at}</td>
                    <td className="mono">{m.received_at ?? "—"}</td>
                    <td className="num">{fmtNum(m.volume_l)}</td>
                    <td>{m.extra_info ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="panel">
        <div className="panel-header">
          <div>
            <h3 className="panel-title">Conciliación diaria y señales estadísticas ({visibleSeries.length} filas)</h3>
            <div className="panel-meta">Teórico = Apertura + Recepciones − Ventas + Ajustes. Nulos preservados (nunca convertidos a 0).</div>
          </div>
          <label style={{ display: "inline-flex", alignItems: "center", gap: 6, fontSize: 13 }}>
            <input type="checkbox" checked={onlyFlagged} onChange={(e) => setOnlyFlagged(e.target.checked)} />
            Solo días con alerta, vigilancia o calidad
          </label>
        </div>

        {actionMsg && <div className="disclaimer-box">{actionMsg}</div>}

        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Fecha UTC</th>
                <th scope="col">Estado</th>
                <th scope="col" className="num">Apertura</th>
                <th scope="col" className="num">Recep.</th>
                <th scope="col" className="num">Ventas</th>
                <th scope="col" className="num">Ajuste</th>
                <th scope="col" className="num">Teórico</th>
                <th scope="col" className="num">Medido</th>
                <th scope="col" className="num">Desv. (L)</th>
                <th scope="col" className="num">Desv. (%)</th>
                <th scope="col" className="num">Acum. (L)</th>
                <th scope="col" className="num">z / CUSUM-</th>
                <th scope="col">Acción</th>
              </tr>
            </thead>
            <tbody>
              {visibleSeries.slice(0, 90).map((r) => (
                <tr key={r.operational_date} style={r.operational_date === selectedDate ? { background: "#eff4ff" } : undefined}>
                  <td>
                    <button type="button" className="btn-link mono" onClick={() => setSelectedDate(r.operational_date)}>
                      {r.operational_date}
                    </button>
                  </td>
                  <td><AlertTag level={r.alert_level} type={r.alert_type} /></td>
                  <td className="num">{fmtNum(r.opening_l)}</td>
                  <td className="num">{fmtNum(r.deliveries_l)}</td>
                  <td className="num">{fmtNum(r.sales_l)}</td>
                  <td className="num">{fmtNum(r.adjustments_l)}</td>
                  <td className="num">{fmtNum(r.theoretical_l)}</td>
                  <td className="num">{fmtNum(r.measured_l)}</td>
                  <td className="num">{fmtSigned(r.deviation_l, "")}</td>
                  <td className="num">{r.deviation_pct !== null ? `${fmtNum(r.deviation_pct, 2)} %` : "—"}</td>
                  <td className="num">{fmtSigned(r.cum_deviation_l, "")}</td>
                  <td className="num">{r.robust_z !== null ? `${fmtNum(r.robust_z, 1)} / ${fmtNum(r.cusum_neg, 1)}` : "—"}</td>
                  <td>
                    {r.alert_level !== "NONE" && (
                      <button type="button" className="btn" onClick={() => handleCreateIncident(r)}>
                        Abrir incidencia
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
};
