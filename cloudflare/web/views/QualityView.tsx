import React, { useEffect, useState } from "react";
import { apiGet, fmtNum } from "../api";

interface QualityRow {
  operational_date: string;
  station_id: string;
  station_name: string;
  tank_id: string;
  product_id: string;
  opening_count: number;
  closing_count: number;
  sales_count: number;
  sales_unique: number;
  delivery_count: number;
  delivery_unique: number;
  date_errors: number;
  late_sales_count: number;
  equipment_status: string;
  quality_reasons: string;
}

interface QualityResp {
  pagination: { page: number; pageSize: number; total: number; totalPages: number };
  items: QualityRow[];
}

interface Props {
  onOpenTank: (stationId: string, tankId: string, focusDate?: string) => void;
}

export const QualityView: React.FC<Props> = ({ onOpenTank }) => {
  const [data, setData] = useState<QualityResp | null>(null);
  const [stationId, setStationId] = useState("");
  const [appliedStation, setAppliedStation] = useState("");
  const [reason, setReason] = useState("");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    setLoading(true);
    setError(null);
    const qs = new URLSearchParams({ page: String(page), pageSize: "20" });
    if (appliedStation.trim()) qs.set("stationId", appliedStation.trim().toUpperCase());
    if (reason) qs.set("reason", reason);
    apiGet<QualityResp>(`/api/quality?${qs.toString()}`)
      .then(setData)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, [appliedStation, reason, page]);

  return (
    <div className="panel">
      <div className="panel-header">
        <div>
          <h2 className="panel-title">Cola de calidad de datos (REVIEW_DATA)</h2>
          <div className="panel-meta">
            Registros bloqueados por el contrato de calidad (nulos, duplicados por source_ref, lotes de ventas ≠ 6, fechas incoherentes o equipo offline/stale). Ninguno genera desviación.
          </div>
        </div>
        <a className="btn" href="/api/export/csv?scope=quality">Exportar CSV</a>
      </div>

      <div className="toolbar">
        <input
          type="text"
          className="input"
          placeholder="Estación (ej. E004)"
          aria-label="Filtrar por código de estación"
          value={stationId}
          onChange={(e) => setStationId(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") { setPage(1); setAppliedStation(stationId.trim()); } }}
        />
        <button type="button" className="btn" onClick={() => { setPage(1); setAppliedStation(stationId.trim()); }}>Filtrar</button>
        <select className="select" aria-label="Filtrar por motivo de calidad" value={reason} onChange={(e) => { setReason(e.target.value); setPage(1); }}>
          <option value="">Todos los motivos</option>
          <option value="cierre_invalido">Cierre ausente/duplicado</option>
          <option value="lotes_ventas_distinto_6">Lotes ventas ≠ 6</option>
          <option value="ventas_duplicadas">Ventas duplicadas (source_ref)</option>
          <option value="recepciones_duplicadas">Recepciones duplicadas</option>
          <option value="fecha_operativa_incoherente">Fecha operativa incoherente</option>
          <option value="lectura_fuera_de_rango">Lectura fuera de capacidad</option>
          <option value="equipo_">Equipo offline / stale</option>
        </select>
      </div>

      {loading ? (
        <div className="state-box">Cargando cola de calidad...</div>
      ) : error ? (
        <div className="state-box state-error">{error} <button type="button" className="btn" onClick={load}>Reintentar</button></div>
      ) : !data || data.items.length === 0 ? (
        <div className="state-box">
          Sin registros retenidos para los filtros actuales.{" "}
          <button type="button" className="btn-link" onClick={() => { setStationId(""); setAppliedStation(""); setReason(""); setPage(1); }}>
            Restablecer filtros
          </button>
        </div>
      ) : (
        <>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Fecha UTC</th>
                  <th scope="col">Depósito</th>
                  <th scope="col">Motivo contrato calidad</th>
                  <th scope="col" className="num">Ap./Ci.</th>
                  <th scope="col" className="num">Ventas (reg/ún)</th>
                  <th scope="col" className="num">Recep. (reg/ún)</th>
                  <th scope="col" className="num">Err. fecha</th>
                  <th scope="col">Equipo</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((r) => (
                  <tr key={`${r.tank_id}-${r.operational_date}`}>
                    <td className="mono">{r.operational_date}</td>
                    <td>
                      <button type="button" className="btn-link mono" onClick={() => onOpenTank(r.station_id, r.tank_id, r.operational_date)}>
                        {r.tank_id}
                      </button>{" "}
                      <span className="panel-meta">({r.station_name})</span>
                    </td>
                    <td><span className="tag tag-review">{r.quality_reasons}</span></td>
                    <td className="num">{r.opening_count} / {r.closing_count}</td>
                    <td className="num">{r.sales_count} / {r.sales_unique}</td>
                    <td className="num">{r.delivery_count} / {r.delivery_unique}</td>
                    <td className="num">{fmtNum(r.date_errors)}</td>
                    <td className="mono">{r.equipment_status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="pagination">
            <span>Página {data.pagination.page} de {data.pagination.totalPages} ({fmtNum(data.pagination.total)} registros retenidos en 180 d)</span>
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
