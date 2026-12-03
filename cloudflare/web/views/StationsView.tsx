import React, { useEffect, useState } from "react";
import { apiGet, fmtNum, fmtSigned } from "../api";

interface StationRow {
  station_id: string;
  name: string;
  region: string;
  station_type: string;
  customer_name: string;
  provider_name: string;
  valid_days: number;
  review_days: number;
  alert_days: number;
  watch_days: number;
  total_sales_l: number;
  net_deviation_l: number;
  sum_abs_deviation_l: number;
  max_abs_deviation_l: number;
  open_incidents: number;
  degraded_equipment: number;
}

interface StationsResp {
  pagination: { page: number; pageSize: number; total: number; totalPages: number };
  regions: string[];
  items: StationRow[];
}

interface Props {
  days: number;
  onOpenStation: (stationId: string) => void;
}

export const StationsView: React.FC<Props> = ({ days, onOpenStation }) => {
  const [data, setData] = useState<StationsResp | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [region, setRegion] = useState("");
  const [search, setSearch] = useState("");
  const [appliedSearch, setAppliedSearch] = useState("");
  const [onlyExceptions, setOnlyExceptions] = useState(false);
  const [sort, setSort] = useState("alerts_desc");
  const [page, setPage] = useState(1);

  const load = () => {
    setLoading(true);
    setError(null);
    const qs = new URLSearchParams({
      days: String(days),
      page: String(page),
      pageSize: "16",
      sort,
      onlyExceptions: String(onlyExceptions),
    });
    if (region) qs.set("region", region);
    if (appliedSearch.trim()) qs.set("search", appliedSearch.trim());
    apiGet<StationsResp>(`/api/stations?${qs.toString()}`)
      .then(setData)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, [days, region, appliedSearch, onlyExceptions, sort, page]);

  return (
    <div className="panel">
      <div className="panel-header">
        <div>
          <h2 className="panel-title">Red de estaciones ({data ? fmtNum(data.pagination.total) : "120"} estaciones)</h2>
          <div className="panel-meta">Ventana {days} días UTC. Filtre por región, texto o solo estaciones con excepciones.</div>
        </div>
        <a className="btn" href={`/api/export/csv?scope=stations&days=${days}`}>Exportar CSV</a>
      </div>

      <div className="toolbar">
        <input
          type="search"
          className="input"
          placeholder="Buscar ID, estación u operador..."
          aria-label="Buscar estación"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              setPage(1);
              setAppliedSearch(search.trim());
            }
          }}
        />
        <button type="button" className="btn" onClick={() => { setPage(1); setAppliedSearch(search.trim()); }}>Buscar</button>
        <select className="select" aria-label="Filtrar por región" value={region} onChange={(e) => { setRegion(e.target.value); setPage(1); }}>
          <option value="">Todas las regiones</option>
          {(data?.regions ?? []).map((r) => <option key={r} value={r}>{r}</option>)}
        </select>
        <select className="select" aria-label="Ordenar por" value={sort} onChange={(e) => { setSort(e.target.value); setPage(1); }}>
          <option value="alerts_desc">Orden: Alertas y calidad</option>
          <option value="abs_desc">Orden: Mayor suma absoluta (L)</option>
          <option value="net_asc">Orden: Mayor déficit neto (L)</option>
          <option value="sales_desc">Orden: Mayor volumen de ventas (L)</option>
          <option value="station_asc">Orden: Código estación (A-Z)</option>
        </select>
        <label style={{ display: "inline-flex", alignItems: "center", gap: 5, fontSize: 13 }}>
          <input type="checkbox" checked={onlyExceptions} onChange={(e) => { setOnlyExceptions(e.target.checked); setPage(1); }} />
          Solo con excepciones
        </label>
      </div>

      {loading ? (
        <div className="state-box">Cargando tabla de estaciones...</div>
      ) : error ? (
        <div className="state-box state-error">
          {error} <button type="button" className="btn" onClick={load}>Reintentar</button>
        </div>
      ) : !data || data.items.length === 0 ? (
        <div className="state-box">
          Ninguna estación coincide con los filtros aplicados.{" "}
          <button type="button" className="btn-link" onClick={() => { setRegion(""); setSearch(""); setAppliedSearch(""); setOnlyExceptions(false); setPage(1); }}>
            Restablecer filtros
          </button>
        </div>
      ) : (
        <>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Estación</th>
                  <th scope="col">Región</th>
                  <th scope="col">Operador ficticio</th>
                  <th scope="col" className="num">Alertas</th>
                  <th scope="col" className="num">Calidad</th>
                  <th scope="col" className="num">Inc. ab.</th>
                  <th scope="col" className="num">Eq. degr.</th>
                  <th scope="col" className="num">Ventas (L)</th>
                  <th scope="col" className="num">Desv. neta (L)</th>
                  <th scope="col" className="num">Suma abs. (L)</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((st) => (
                  <tr key={st.station_id}>
                    <td>
                      <button type="button" className="btn-link" onClick={() => onOpenStation(st.station_id)}>
                        <span className="mono">{st.station_id}</span> — {st.name}
                      </button>
                    </td>
                    <td>{st.region}</td>
                    <td>{st.customer_name}</td>
                    <td className="num">{fmtNum(st.alert_days)}</td>
                    <td className="num">{fmtNum(st.review_days)}</td>
                    <td className="num">{fmtNum(st.open_incidents)}</td>
                    <td className="num">{fmtNum(st.degraded_equipment)}</td>
                    <td className="num">{fmtNum(st.total_sales_l)}</td>
                    <td className="num">{fmtSigned(st.net_deviation_l, "")}</td>
                    <td className="num">{fmtNum(st.sum_abs_deviation_l)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="pagination">
            <span>Página {data.pagination.page} de {data.pagination.totalPages} ({data.pagination.total} estaciones)</span>
            <div className="toolbar" style={{ marginBottom: 0 }}>
              <button type="button" className="btn" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Anterior</button>
              <button type="button" className="btn" disabled={page >= data.pagination.totalPages} onClick={() => setPage((p) => p + 1)}>Siguiente</button>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
