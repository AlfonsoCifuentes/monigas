import React, { useEffect, useState } from "react";
import { apiGet } from "./api";
import { OverviewView } from "./views/OverviewView";
import { StationsView } from "./views/StationsView";
import { StationDetailView } from "./views/StationDetailView";
import { TankDetailView } from "./views/TankDetailView";
import { QualityView } from "./views/QualityView";
import { EquipmentView } from "./views/EquipmentView";
import { IncidentsView } from "./views/IncidentsView";
import { ReportsView } from "./views/ReportsView";

type Tab = "overview" | "stations" | "station_detail" | "tank_detail" | "quality" | "equipment" | "incidents" | "reports";

interface MetaInfo {
  dataset_version?: string;
  cutoff_date_utc?: string;
  timezone?: string;
  runtime?: string;
  notice?: string;
  stations_count?: string;
  tanks_count?: string;
  total_network_tank_days?: string;
}

export const App: React.FC = () => {
  const [tab, setTab] = useState<Tab>("overview");
  const [days, setDays] = useState<number>(30);
  const [stationId, setStationId] = useState<string>("E001");
  const [tankId, setTankId] = useState<string>("E001-T1");
  const [focusDate, setFocusDate] = useState<string | undefined>(undefined);
  const [incidentId, setIncidentId] = useState<string | null>(null);
  const [reportStationId, setReportStationId] = useState<string | undefined>(undefined);
  const [meta, setMeta] = useState<MetaInfo | null>(null);

  useEffect(() => {
    apiGet<MetaInfo>("/api/meta").then(setMeta).catch(() => setMeta(null));
  }, []);

  const openStation = (stId: string) => {
    setStationId(stId);
    setTab("station_detail");
  };

  const openTank = (stId: string, tkId: string, opDate?: string) => {
    setStationId(stId);
    setTankId(tkId);
    setFocusDate(opDate);
    if (opDate && opDate < "2026-11-03" && days < 60) {
      setDays(60);
    }
    setTab("tank_detail");
  };

  const openIncident = (incId: string) => {
    setIncidentId(incId);
    setTab("incidents");
  };

  const openReport = (stId?: string) => {
    setReportStationId(stId);
    setTab("reports");
  };

  return (
    <>
      <a href="#main-content" className="skip-link">Saltar al contenido principal</a>

      <header className="app-header">
        <div className="brand-block">
          <button
            type="button"
            className="brand-logo-btn"
            onClick={() => setTab("overview")}
            aria-label="Monigas — Ir al resumen por excepción"
          >
            <img src="/monigas-logo.png" alt="Monigas" className="brand-logo-img" />
          </button>
          <h1 className="sr-only">Monigas</h1>
          <span className="brand-sub">Monitorización y conciliación de inventarios (L · UTC)</span>
        </div>
        <div className="header-controls">
          <span className="panel-meta mono">Corte: {meta?.cutoff_date_utc ?? "2026-12-02"} UTC</span>
          <label style={{ fontSize: 12, color: "#475467" }}>
            Ventana:{" "}
            <select className="select" aria-label="Ventana temporal" value={days} onChange={(e) => setDays(Number(e.target.value))}>
              <option value={30}>Últimos 30 días</option>
              <option value={60}>Últimos 60 días</option>
              <option value={90}>Últimos 90 días</option>
              <option value={180}>Últimos 180 días</option>
            </select>
          </label>
          <a className="btn" href="/api/openapi.json" target="_blank" rel="noreferrer">OpenAPI 3.1</a>
        </div>
      </header>

      <nav className="main-nav" aria-label="Navegación principal">
        <button type="button" className="nav-btn" aria-current={tab === "overview" ? "page" : undefined} onClick={() => setTab("overview")}>
          Resumen por excepción
        </button>
        <button type="button" className="nav-btn" aria-current={tab === "stations" || tab === "station_detail" || tab === "tank_detail" ? "page" : undefined} onClick={() => setTab("stations")}>
          Estaciones y depósitos
        </button>
        <button type="button" className="nav-btn" aria-current={tab === "quality" ? "page" : undefined} onClick={() => setTab("quality")}>
          Cola de calidad
        </button>
        <button type="button" className="nav-btn" aria-current={tab === "equipment" ? "page" : undefined} onClick={() => setTab("equipment")}>
          Salud de equipos
        </button>
        <button type="button" className="nav-btn" aria-current={tab === "incidents" ? "page" : undefined} onClick={() => setTab("incidents")}>
          Incidencias
        </button>
        <button type="button" className="nav-btn" aria-current={tab === "reports" ? "page" : undefined} onClick={() => openReport(undefined)}>
          Informes
        </button>
      </nav>

      <div className="breadcrumb-bar" aria-label="Ruta operativa">
        <button type="button" className="breadcrumb-btn" onClick={() => setTab("overview")}>
          Red ({meta?.stations_count ?? "120"} est.)
        </button>
        {(tab === "stations" || tab === "station_detail" || tab === "tank_detail") && (
          <>
            <span>›</span>
            <button type="button" className="breadcrumb-btn" onClick={() => setTab("stations")}>Estaciones</button>
          </>
        )}
        {(tab === "station_detail" || tab === "tank_detail") && (
          <>
            <span>›</span>
            <button type="button" className="breadcrumb-btn mono" onClick={() => setTab("station_detail")}>{stationId}</button>
          </>
        )}
        {tab === "tank_detail" && (
          <>
            <span>›</span>
            <span className="mono" style={{ fontWeight: 600 }}>{tankId}</span>
          </>
        )}
        {tab === "incidents" && (
          <>
            <span>›</span>
            <span>Incidencias{incidentId ? ` › ${incidentId}` : ""}</span>
          </>
        )}
        {tab === "reports" && (
          <>
            <span>›</span>
            <span>Informes</span>
          </>
        )}
      </div>

      <main id="main-content" className="app-main">
        {tab === "overview" && (
          <OverviewView
            days={days}
            onOpenStation={openStation}
            onOpenTank={openTank}
            onGoTab={(t) => setTab(t)}
          />
        )}
        {tab === "stations" && <StationsView days={days} onOpenStation={openStation} />}
        {tab === "station_detail" && (
          <StationDetailView
            stationId={stationId}
            days={days}
            onOpenTank={openTank}
            onOpenIncident={openIncident}
            onOpenReport={openReport}
          />
        )}
        {tab === "tank_detail" && (
          <TankDetailView
            tankId={tankId}
            days={days}
            initialDate={focusDate}
            onOpenIncident={openIncident}
          />
        )}
        {tab === "quality" && <QualityView onOpenTank={openTank} />}
        {tab === "equipment" && <EquipmentView onOpenStation={openStation} />}
        {tab === "incidents" && (
          <IncidentsView
            selectedIncidentId={incidentId}
            onSelectIncident={setIncidentId}
            onOpenTank={openTank}
          />
        )}
        {tab === "reports" && <ReportsView days={days} initialStationId={reportStationId} />}
      </main>

      <footer className="app-footer">
        <span>Monigas · Alfonso Cifuentes Alonso</span>
        <span>Dataset sintético ({meta?.cutoff_date_utc ?? "2026-12-02"} UTC) · Uso demostrativo, no regulatorio ni diagnóstico de fuga</span>
      </footer>
    </>
  );
};
