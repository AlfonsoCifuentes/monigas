import React, { useEffect, useState } from "react";
import { apiGet, fmtNum, fmtSigned } from "../api";

interface ConsolidatedResp {
  generatedAtUtc: string;
  window: { days: number; startDateUtc: string; cutoffDateUtc: string };
  disclaimer: string;
  summary: {
    stations_count: number;
    tanks_count: number;
    tank_days: number;
    valid_days: number;
    review_days: number;
    alert_days: number;
    total_sales_l: number;
    net_deviation_l: number;
    sum_abs_deviation_l: number;
  };
  byRegion: Array<{
    region: string;
    stations: number;
    alert_days: number;
    review_days: number;
    net_deviation_l: number;
    sum_abs_deviation_l: number;
  }>;
  byAlertType: Array<{ alert_type: string; count: number }>;
}

interface StationReportResp {
  generatedAtUtc: string;
  window: { days: number; startDateUtc: string; cutoffDateUtc: string };
  disclaimer: string;
  station: { station_id: string; name: string; region: string; station_type: string; customer_name: string; provider_name: string };
  tanks: Array<{
    tank_id: string;
    product_id: string;
    product_name: string;
    capacity_l: number;
    valid_days: number;
    review_days: number;
    alert_days: number;
    total_sales_l: number;
    net_deviation_l: number;
    sum_abs_deviation_l: number;
  }>;
  exceptions: Array<{ operational_date: string; tank_id: string; deviation_l: number | null; alert_level: string; alert_type: string; hypothesis: string }>;
}

interface Props {
  days: number;
  initialStationId?: string;
}

export const ReportsView: React.FC<Props> = ({ days, initialStationId }) => {
  const [mode, setMode] = useState<"consolidated" | "station">(initialStationId ? "station" : "consolidated");
  const [stationId, setStationId] = useState(initialStationId ?? "E001");
  const [consolidated, setConsolidated] = useState<ConsolidatedResp | null>(null);
  const [stationRep, setStationRep] = useState<StationReportResp | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    setError(null);
    if (mode === "consolidated") {
      apiGet<ConsolidatedResp>(`/api/reports/consolidated?days=${days}`)
        .then(setConsolidated)
        .catch((e: Error) => setError(e.message))
        .finally(() => setLoading(false));
    } else {
      apiGet<StationReportResp>(`/api/reports/station/${encodeURIComponent(stationId)}?days=${days}`)
        .then(setStationRep)
        .catch((e: Error) => setError(e.message))
        .finally(() => setLoading(false));
    }
  }, [mode, stationId, days]);

  const [stationOptions, setStationOptions] = useState<string[]>(() =>
    Array.from({ length: 120 }, (_, i) => `E${String(i + 1).padStart(3, "0")}`)
  );

  useEffect(() => {
    apiGet<{ stations_count?: string }>("/api/meta")
      .then((m) => {
        const count = Number.parseInt(m.stations_count ?? "120", 10) || 120;
        setStationOptions(Array.from({ length: count }, (_, i) => `E${String(i + 1).padStart(3, "0")}`));
      })
      .catch(() => {});
  }, []);

  return (
    <div className="panel">
      <div className="report-brand-bar">
        <img src="/monigas-logo.png" alt="Monigas" className="report-logo-img" />
        <span className="panel-meta">Informe operativo sintético · UTC · Litros nominales</span>
      </div>
      <div className="panel-header">
        <div>
          <h2 className="panel-title">Informes operativos (consolidado de red y por estación)</h2>
          <div className="panel-meta">Exportables a CSV desde API y preparados para impresión directa a PDF (A4).</div>
        </div>
        <div className="toolbar no-print" style={{ marginBottom: 0 }}>
          <button type="button" className={`btn ${mode === "consolidated" ? "btn-primary" : ""}`} onClick={() => setMode("consolidated")}>
            Consolidado de red
          </button>
          <button type="button" className={`btn ${mode === "station" ? "btn-primary" : ""}`} onClick={() => setMode("station")}>
            Por estación
          </button>
          {mode === "station" && (
            <select className="select" aria-label="Seleccionar estación para informe" value={stationId} onChange={(e) => setStationId(e.target.value)}>
              {stationOptions.map((id) => <option key={id} value={id}>{id}</option>)}
            </select>
          )}
          <a className="btn" href={`/api/export/csv?scope=stations&days=${days}`}>Exportar CSV</a>
          <button type="button" className="btn btn-primary" onClick={() => window.print()}>Imprimir / Guardar PDF</button>
        </div>
      </div>

      {loading ? (
        <div className="state-box">Generando informe...</div>
      ) : error ? (
        <div className="state-box state-error">{error}</div>
      ) : mode === "consolidated" && consolidated ? (
        <>
          <div className="disclaimer-box">
            {consolidated.disclaimer} · Ventana: {consolidated.window.startDateUtc} a {consolidated.window.cutoffDateUtc} UTC · Generado: <span className="mono">{consolidated.generatedAtUtc.slice(0, 19)}Z</span>
          </div>
          <dl className="detail-list" style={{ marginBottom: 14 }}>
            <div><dt>Estaciones / Depósitos</dt><dd>{consolidated.summary.stations_count} / {consolidated.summary.tanks_count}</dd></div>
            <div><dt>Depósito-días válidos / calidad</dt><dd>{fmtNum(consolidated.summary.valid_days)} / {fmtNum(consolidated.summary.review_days)}</dd></div>
            <div><dt>Alertas estadísticas</dt><dd>{fmtNum(consolidated.summary.alert_days)}</dd></div>
            <div><dt>Ventas totales</dt><dd>{fmtNum(consolidated.summary.total_sales_l)} L</dd></div>
            <div><dt>Desv. neta / Suma abs.</dt><dd>{fmtSigned(consolidated.summary.net_deviation_l)} / {fmtNum(consolidated.summary.sum_abs_deviation_l)} L</dd></div>
          </dl>

          <h3 style={{ fontSize: 13, margin: "12px 0 6px" }}>Desglose por región nominal</h3>
          <div className="table-wrap" style={{ marginBottom: 14 }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Región</th>
                  <th scope="col" className="num">Estaciones</th>
                  <th scope="col" className="num">Alertas (d)</th>
                  <th scope="col" className="num">Calidad (d)</th>
                  <th scope="col" className="num">Desv. neta (L)</th>
                  <th scope="col" className="num">Suma abs. (L)</th>
                </tr>
              </thead>
              <tbody>
                {consolidated.byRegion.map((r) => (
                  <tr key={r.region}>
                    <td>{r.region}</td>
                    <td className="num">{r.stations}</td>
                    <td className="num">{fmtNum(r.alert_days)}</td>
                    <td className="num">{fmtNum(r.review_days)}</td>
                    <td className="num">{fmtSigned(r.net_deviation_l, "")}</td>
                    <td className="num">{fmtNum(r.sum_abs_deviation_l)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <h3 style={{ fontSize: 13, margin: "12px 0 6px" }}>Distribución de señales estadísticas y calidad</h3>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Tipo de señal</th>
                  <th scope="col" className="num">Recuento (depósito-días)</th>
                </tr>
              </thead>
              <tbody>
                {consolidated.byAlertType.map((a) => (
                  <tr key={a.alert_type}>
                    <td className="mono">{a.alert_type}</td>
                    <td className="num">{fmtNum(a.count)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : mode === "station" && stationRep ? (
        <>
          <div className="disclaimer-box">
            {stationRep.disclaimer} · Ventana: {stationRep.window.startDateUtc} a {stationRep.window.cutoffDateUtc} UTC
          </div>
          <h3 style={{ margin: "0 0 8px", fontSize: 14 }}>
            <span className="mono">{stationRep.station.station_id}</span> — {stationRep.station.name} ({stationRep.station.region})
          </h3>
          <div className="panel-meta" style={{ marginBottom: 10 }}>
            Operador ficticio: {stationRep.station.customer_name} · Mantenimiento ficticio: {stationRep.station.provider_name}
          </div>

          <div className="table-wrap" style={{ marginBottom: 14 }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Depósito</th>
                  <th scope="col">Producto</th>
                  <th scope="col" className="num">Válidos</th>
                  <th scope="col" className="num">Calidad</th>
                  <th scope="col" className="num">Alertas</th>
                  <th scope="col" className="num">Ventas (L)</th>
                  <th scope="col" className="num">Desv. neta (L)</th>
                  <th scope="col" className="num">Suma abs. (L)</th>
                </tr>
              </thead>
              <tbody>
                {stationRep.tanks.map((t) => (
                  <tr key={t.tank_id}>
                    <td className="mono">{t.tank_id}</td>
                    <td>{t.product_name}</td>
                    <td className="num">{fmtNum(t.valid_days)}</td>
                    <td className="num">{fmtNum(t.review_days)}</td>
                    <td className="num">{fmtNum(t.alert_days)}</td>
                    <td className="num">{fmtNum(t.total_sales_l)}</td>
                    <td className="num">{fmtSigned(t.net_deviation_l, "")}</td>
                    <td className="num">{fmtNum(t.sum_abs_deviation_l)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <h4 style={{ fontSize: 13, margin: "0 0 6px" }}>Excepciones recientes ({stationRep.exceptions.length})</h4>
          {stationRep.exceptions.length === 0 ? (
            <div className="panel-meta">Sin alertas ni registros retenidos por calidad en esta ventana.</div>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th scope="col">Fecha UTC</th>
                    <th scope="col">Depósito</th>
                    <th scope="col">Tipo</th>
                    <th scope="col" className="num">Desv. (L)</th>
                    <th scope="col">Hipótesis operativa</th>
                  </tr>
                </thead>
                <tbody>
                  {stationRep.exceptions.map((ex, i) => (
                    <tr key={`${ex.tank_id}-${ex.operational_date}-${i}`}>
                      <td className="mono">{ex.operational_date}</td>
                      <td className="mono">{ex.tank_id}</td>
                      <td className="mono">{ex.alert_type}</td>
                      <td className="num">{fmtSigned(ex.deviation_l, "")}</td>
                      <td>{ex.hypothesis}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      ) : null}
    </div>
  );
};
