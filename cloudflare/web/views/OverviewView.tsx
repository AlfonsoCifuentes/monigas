import React, { useEffect, useState } from "react";
import { apiGet, fmtNum, fmtSigned } from "../api";
import { AlertTag } from "../components/StatusTag";

interface OverviewData {
  window: { days: number; startDateUtc: string; cutoffDateUtc: string };
  kpi: {
    total_tank_days: number;
    valid_tank_days: number;
    review_tank_days: number;
    alert_tank_days: number;
    watch_tank_days: number;
    total_sales_l: number;
    net_deviation_l: number;
    sum_abs_deviation_l: number;
    max_abs_deviation_l: number;
  };
  equipment: { total_equipment: number; online_count: number; offline_count: number; stale_count: number };
  incidents: { total_incidents: number; open_incidents: number; high_priority_open: number };
  topExceptionStations: Array<{
    station_id: string;
    name: string;
    region: string;
    station_type: string;
    alert_days: number;
    review_days: number;
    net_deviation_l: number;
    sum_abs_deviation_l: number;
    max_abs_deviation_l: number;
  }>;
  recentExceptions: Array<{
    operational_date: string;
    first_date: string;
    days_affected: number;
    station_id: string;
    station_name: string;
    tank_id: string;
    product_id: string;
    deviation_l: number | null;
    max_abs_z: number | null;
    alert_level: string;
    alert_type: string;
    hypothesis: string;
  }>;
}

interface Props {
  days: number;
  onOpenStation: (stationId: string) => void;
  onOpenTank: (stationId: string, tankId: string, focusDate?: string) => void;
  onGoTab: (tab: "quality" | "incidents" | "equipment" | "stations") => void;
}

export const OverviewView: React.FC<Props> = ({ days, onOpenStation, onOpenTank, onGoTab }) => {
  const [data, setData] = useState<OverviewData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    setLoading(true);
    setError(null);
    apiGet<OverviewData>(`/api/overview?days=${days}`)
      .then(setData)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, [days]);

  if (loading) return <div className="state-box">Cargando resumen operativo de la red ({days} días UTC)...</div>;
  if (error || !data) {
    return (
      <div className="state-box state-error">
        <strong>Error al cargar el resumen:</strong> {error ?? "Sin respuesta"}{" "}
        <button type="button" className="btn" onClick={load} style={{ marginLeft: 8 }}>Reintentar</button>
      </div>
    );
  }

  return (
    <>
      <section className="portfolio-hero" aria-label="Presentación del proyecto Monigas">
        <div className="hero-content">
          <div className="hero-eyebrow">Portfolio técnico · Alfonso Cifuentes Alonso</div>
          <h2 className="hero-title">
            Conciliación de inventarios y control estadístico para estaciones de servicio
          </h2>
          <p className="hero-lead">
            120 estaciones en 13 comunidades autónomas, 480 depósitos y 5,04&nbsp;M de registros sintéticos (UTC).
            Calidad del dato (<code>REVIEW_DATA</code>), detección robusta MAD/CUSUM evaluada a ciegas y gestión de
            incidencias sobre Cloudflare Workers y D1.
          </p>
          <div className="hero-actions">
            <button type="button" className="btn-hero-primary" onClick={() => onGoTab("stations")}>
              Explorar las 120 estaciones
            </button>
            <button
              type="button"
              className="btn-hero-secondary"
              onClick={() => onOpenTank("E001", "E001-T1", "2026-11-06")}
            >
              Ver caso investigado (E001-T1)
            </button>
            <button type="button" className="btn-hero-secondary" onClick={() => onGoTab("incidents")}>
              Incidencias
            </button>
          </div>
          <div className="hero-proof">
            <span><strong>Excel + VBA</strong></span>
            <span><strong>Python + SQLite (SPC)</strong></span>
            <span><strong>Cloudflare Workers + D1</strong></span>
          </div>
        </div>
      </section>

      <div className="kpi-strip">
        <div className="kpi-cell">
          <div className="kpi-label">Alertas estadísticas</div>
          <div className="kpi-value">{fmtNum(data.kpi.alert_tank_days)}<span className="kpi-unit">dep-días</span></div>
          <div className="kpi-sub">En seguimiento (WATCH): {fmtNum(data.kpi.watch_tank_days)}</div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-label">Cola de calidad</div>
          <div className="kpi-value">{fmtNum(data.kpi.review_tank_days)}<span className="kpi-unit">retenidos</span></div>
          <div className="kpi-sub">
            <button type="button" className="btn-link" onClick={() => onGoTab("quality")}>Abrir cola REVIEW_DATA</button>
          </div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-label">Desviación neta / Suma abs.</div>
          <div className="kpi-value">{fmtSigned(data.kpi.net_deviation_l)}</div>
          <div className="kpi-sub">Suma abs.: {fmtNum(data.kpi.sum_abs_deviation_l)} L · Máx: {fmtNum(data.kpi.max_abs_deviation_l)} L</div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-label">Incidencias abiertas</div>
          <div className="kpi-value">{fmtNum(data.incidents.open_incidents)}<span className="kpi-unit">/ {fmtNum(data.incidents.total_incidents)}</span></div>
          <div className="kpi-sub">
            Prioridad alta: {fmtNum(data.incidents.high_priority_open)} ·{" "}
            <button type="button" className="btn-link" onClick={() => onGoTab("incidents")}>Gestionar</button>
          </div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-label">Equipos ATG / Gateway</div>
          <div className="kpi-value">{fmtNum(data.equipment.online_count)}<span className="kpi-unit">/ {fmtNum(data.equipment.total_equipment)} online</span></div>
          <div className="kpi-sub">
            Offline: {fmtNum(data.equipment.offline_count)} · Stale: {fmtNum(data.equipment.stale_count)} ·{" "}
            <button type="button" className="btn-link" onClick={() => onGoTab("equipment")}>Ver equipos</button>
          </div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-label">Ventas válidas ({days} d)</div>
          <div className="kpi-value">{fmtNum(data.kpi.total_sales_l)}<span className="kpi-unit">L</span></div>
          <div className="kpi-sub">{fmtNum(data.kpi.valid_tank_days)} de {fmtNum(data.kpi.total_tank_days)} dep-días válidos</div>
        </div>
      </div>

      <div className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Estaciones prioritarias por excepción ({data.window.startDateUtc} a {data.window.cutoffDateUtc} UTC)</h2>
            <div className="panel-meta">Ordenadas por días con alerta estadística y magnitud acumulada absoluta (sin compensar signos).</div>
          </div>
          <button type="button" className="btn" onClick={() => onGoTab("stations")}>Ver todas las estaciones</button>
        </div>

        {data.topExceptionStations.length === 0 ? (
          <div className="state-box">No hay estaciones con alertas ni registros retenidos en esta ventana.</div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Estación</th>
                  <th scope="col">Región</th>
                  <th scope="col">Tipo</th>
                  <th scope="col" className="num">Alertas (d)</th>
                  <th scope="col" className="num">Calidad (d)</th>
                  <th scope="col" className="num">Desv. neta (L)</th>
                  <th scope="col" className="num">Suma abs. (L)</th>
                  <th scope="col" className="num">Máx. abs. diaria (L)</th>
                </tr>
              </thead>
              <tbody>
                {data.topExceptionStations.map((st) => (
                  <tr key={st.station_id}>
                    <td>
                      <button type="button" className="btn-link" onClick={() => onOpenStation(st.station_id)}>
                        <span className="mono">{st.station_id}</span> — {st.name}
                      </button>
                    </td>
                    <td>{st.region}</td>
                    <td>{st.station_type}</td>
                    <td className="num">{fmtNum(st.alert_days)}</td>
                    <td className="num">{fmtNum(st.review_days)}</td>
                    <td className="num">{fmtSigned(st.net_deviation_l, "")}</td>
                    <td className="num">{fmtNum(st.sum_abs_deviation_l)}</td>
                    <td className="num">{fmtNum(st.max_abs_deviation_l)}</td>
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
            <h2 className="panel-title">Últimos episodios detectados (agrupados por depósito y señal)</h2>
            <div className="panel-meta">Cada fila resume un episodio sin repetir días consecutivos del mismo depósito. Ninguna alerta diagnostica fuga confirmada.</div>
          </div>
        </div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Últ. fecha UTC</th>
                <th scope="col" className="num">Días</th>
                <th scope="col">Estación / Depósito</th>
                <th scope="col">Prod.</th>
                <th scope="col">Estado</th>
                <th scope="col" className="num">Desv. pico (L)</th>
                <th scope="col" className="num">|z| máx.</th>
                <th scope="col">Hipótesis operativa (no diagnóstica)</th>
              </tr>
            </thead>
            <tbody>
              {data.recentExceptions.map((ex) => (
                <tr key={`${ex.tank_id}-${ex.alert_level}-${ex.alert_type}`}>
                  <td className="mono" title={`Periodo: ${ex.first_date} a ${ex.operational_date}`}>
                    {ex.operational_date}
                  </td>
                  <td className="num">{fmtNum(ex.days_affected)} d</td>
                  <td>
                    <button type="button" className="btn-link" onClick={() => onOpenTank(ex.station_id, ex.tank_id, ex.operational_date)}>
                      <span className="mono">{ex.tank_id}</span> ({ex.station_name})
                    </button>
                  </td>
                  <td className="mono">{ex.product_id}</td>
                  <td><AlertTag level={ex.alert_level} type={ex.alert_type} /></td>
                  <td className="num">{fmtSigned(ex.deviation_l, "")}</td>
                  <td className="num">{ex.max_abs_z !== null ? fmtNum(ex.max_abs_z, 2) : "—"}</td>
                  <td>{ex.hypothesis}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
};
