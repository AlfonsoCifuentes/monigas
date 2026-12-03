import React, { useState } from "react";
import { fmtNum, fmtSigned } from "../api";

export interface SeriesPoint {
  operational_date: string;
  theoretical_l: number | null;
  measured_l: number | null;
  deviation_l: number | null;
  cum_deviation_l: number | null;
  asof_deviation_l: number | null;
  quality_status: string;
  alert_level: string;
  alert_type: string;
  temperature_c: number | null;
}

interface Props {
  tankId: string;
  series: SeriesPoint[];
  onSelectDate?: (opDate: string) => void;
}

export const DeviationChart: React.FC<Props> = ({ tankId, series, onSelectDate }) => {
  const [mode, setMode] = useState<"deviation" | "cumulative" | "levels">("deviation");
  const [hovered, setHovered] = useState<SeriesPoint | null>(null);

  if (!series.length) {
    return <div className="state-box">Sin datos en la ventana seleccionada para {tankId}.</div>;
  }

  const width = 880;
  const height = 240;
  const padL = 62;
  const padR = 46;
  const padT = 16;
  const padB = 34;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;

  const vals: number[] = [];
  for (const p of series) {
    if (mode === "deviation" && p.deviation_l !== null) vals.push(p.deviation_l);
    if (mode === "cumulative" && p.cum_deviation_l !== null) vals.push(p.cum_deviation_l);
    if (mode === "levels") {
      if (p.theoretical_l !== null) vals.push(p.theoretical_l);
      if (p.measured_l !== null) vals.push(p.measured_l);
    }
  }

  let minV = vals.length ? Math.min(...vals) : -100;
  let maxV = vals.length ? Math.max(...vals) : 100;
  if (mode !== "levels") {
    minV = Math.min(minV, -50);
    maxV = Math.max(maxV, 50);
  }
  if (minV === maxV) {
    minV -= 50;
    maxV += 50;
  }
  const span = maxV - minV;
  const yScale = (v: number) => padT + plotH - ((v - minV) / span) * plotH;
  const xScale = (idx: number) => padL + (series.length > 1 ? (idx / (series.length - 1)) * plotW : plotW / 2);

  const ticks = [minV, minV + span * 0.25, minV + span * 0.5, minV + span * 0.75, maxV];
  const zeroY = yScale(0);

  const buildPath = (getter: (p: SeriesPoint) => number | null) => {
    let d = "";
    let penDown = false;
    series.forEach((p, idx) => {
      const v = getter(p);
      if (v === null) {
        penDown = false;
        return;
      }
      const x = xScale(idx).toFixed(1);
      const y = yScale(v).toFixed(1);
      d += penDown ? ` L ${x} ${y}` : ` M ${x} ${y}`;
      penDown = true;
    });
    return d;
  };

  return (
    <div className="chart-box">
      <div className="panel-header" style={{ marginBottom: 8 }}>
        <div>
          <strong>Serie técnica — {tankId}</strong>{" "}
          <span className="panel-meta">
            ({series[0].operational_date} a {series[series.length - 1].operational_date} UTC · Unidades: L)
          </span>
        </div>
        <div className="toolbar" style={{ marginBottom: 0 }}>
          <button type="button" className={`btn ${mode === "deviation" ? "btn-primary" : ""}`} onClick={() => setMode("deviation")}>
            Desviación diaria (L)
          </button>
          <button type="button" className={`btn ${mode === "cumulative" ? "btn-primary" : ""}`} onClick={() => setMode("cumulative")}>
            Acumulado referencia fija (L)
          </button>
          <button type="button" className={`btn ${mode === "levels" ? "btn-primary" : ""}`} onClick={() => setMode("levels")}>
            Teórico vs. Medido (L)
          </button>
        </div>
      </div>

      <svg viewBox={`0 0 ${width} ${height}`} style={{ width: "100%", height: "auto", display: "block" }} role="img" aria-label={`Gráfico técnico de ${tankId}`}>
        {/* Horizontal grid & Y ticks */}
        {ticks.map((t, i) => {
          const y = yScale(t);
          return (
            <g key={i}>
              <line x1={padL} y1={y} x2={width - padR} y2={y} stroke="#e5e7eb" strokeWidth={1} />
              <text x={padL - 6} y={y + 4} textAnchor="end" fontSize="10" fill="#475467" fontFamily="monospace">
                {fmtNum(Math.round(t))}
              </text>
            </g>
          );
        })}

        {/* Zero line for deviation / cumulative */}
        {mode !== "levels" && minV < 0 && maxV > 0 && (
          <line x1={padL} y1={zeroY} x2={width - padR} y2={zeroY} stroke="#64748b" strokeWidth={1.2} strokeDasharray="4 3" />
        )}

        {/* Series geometry */}
        {mode === "deviation" &&
          series.map((p, idx) => {
            const x = xScale(idx);
            if (p.quality_status === "REVIEW_DATA") {
              return (
                <rect
                  key={p.operational_date}
                  x={x - 2.5}
                  y={padT}
                  width={5}
                  height={plotH}
                  fill="#e9d5ff"
                  opacity={0.7}
                  onMouseEnter={() => setHovered(p)}
                  onClick={() => onSelectDate?.(p.operational_date)}
                  style={{ cursor: "pointer" }}
                />
              );
            }
            if (p.deviation_l === null) return null;
            const yVal = yScale(p.deviation_l);
            const barY = Math.min(yVal, zeroY);
            const barH = Math.max(1.5, Math.abs(yVal - zeroY));
            const color = p.alert_level === "ALERT" ? "#b91c1c" : p.alert_level === "WATCH" ? "#b45309" : "#2563eb";
            return (
              <rect
                key={p.operational_date}
                x={x - 2.5}
                y={barY}
                width={5}
                height={barH}
                fill={color}
                onMouseEnter={() => setHovered(p)}
                onClick={() => onSelectDate?.(p.operational_date)}
                style={{ cursor: "pointer" }}
              />
            );
          })}

        {mode === "cumulative" && (
          <path d={buildPath((p) => p.cum_deviation_l)} fill="none" stroke="#1d4ed8" strokeWidth={2} />
        )}

        {mode === "levels" && (
          <>
            <path d={buildPath((p) => p.theoretical_l)} fill="none" stroke="#64748b" strokeWidth={1.8} strokeDasharray="5 3" />
            <path d={buildPath((p) => p.measured_l)} fill="none" stroke="#1d4ed8" strokeWidth={2} />
          </>
        )}

        {/* Interactive points for line modes */}
        {mode !== "deviation" &&
          series.map((p, idx) => {
            const v = mode === "cumulative" ? p.cum_deviation_l : p.measured_l;
            if (v === null) return null;
            return (
              <circle
                key={p.operational_date}
                cx={xScale(idx)}
                cy={yScale(v)}
                r={p.alert_level === "ALERT" ? 3.8 : 2.2}
                fill={p.alert_level === "ALERT" ? "#b91c1c" : "#1d4ed8"}
                onMouseEnter={() => setHovered(p)}
                onClick={() => onSelectDate?.(p.operational_date)}
                style={{ cursor: "pointer" }}
              />
            );
          })}

        {/* X axis labels */}
        {[0, Math.floor(series.length / 2), series.length - 1].map((idx) => (
          <text key={idx} x={xScale(idx)} y={height - 10} textAnchor="middle" fontSize="10" fill="#475467" fontFamily="monospace">
            {series[idx]?.operational_date}
          </text>
        ))}
      </svg>

      <div className="panel-meta" style={{ marginTop: 6, display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
        <div>
          {mode === "levels" ? "Línea azul: Medido (L) · Línea discontinua gris: Teórico (L)" : "Rojo: ALERTA · Ámbar: VIGILAR · Lila: REVISAR DATOS (hueco sin cálculo) · Azul: normal"}
        </div>
        <div className="mono">
          {hovered
            ? `${hovered.operational_date} | Teórico: ${fmtNum(hovered.theoretical_l)} L | Medido: ${fmtNum(hovered.measured_l)} L | Desv: ${fmtSigned(hovered.deviation_l)} | Acum: ${fmtSigned(hovered.cum_deviation_l)} | ${hovered.alert_type}`
            : "Pase el cursor o haga clic en un día para inspeccionar movimientos originales."}
        </div>
      </div>
    </div>
  );
};
