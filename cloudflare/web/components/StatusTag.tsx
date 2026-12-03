import React from "react";

export const AlertTag: React.FC<{ level: string; type?: string }> = ({ level, type }) => {
  if (level === "ALERT") {
    return <span className="tag tag-alert">ALERTA{type && type !== "NONE" ? ` · ${type}` : ""}</span>;
  }
  if (level === "REVIEW_DATA") {
    return <span className="tag tag-review">REVISAR DATOS</span>;
  }
  if (level === "WATCH") {
    return <span className="tag tag-warn">VIGILAR{type && type !== "NONE" ? ` · ${type}` : ""}</span>;
  }
  return <span className="tag tag-ok">SIN ALERTA</span>;
};

export const EquipmentTag: React.FC<{ status: string }> = ({ status }) => {
  if (status === "online") return <span className="tag tag-ok">ONLINE</span>;
  if (status === "stale") return <span className="tag tag-warn">OBSOLETO (STALE)</span>;
  return <span className="tag tag-alert">{status.toUpperCase()}</span>;
};

export const PriorityTag: React.FC<{ priority: string }> = ({ priority }) => {
  if (priority === "Critica" || priority === "Alta") return <span className="tag tag-alert">{priority}</span>;
  if (priority === "Media") return <span className="tag tag-warn">{priority}</span>;
  return <span className="tag tag-neutral">{priority}</span>;
};
