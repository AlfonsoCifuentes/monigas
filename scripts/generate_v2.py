#!/usr/bin/env python3
"""Expanded realistic Spanish fuel network generator (v2.0.0).

Preserves the original starter dataset (database/monigas.sqlite, data/raw/) untouched.
Generates 120 stations, 480 tanks, 730 days (350,400 tank-days, ~5.04M operational rows)
with a realistic non-uniform distribution across 13 Spanish autonomous communities.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import math
import random
import sqlite3
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V2_DIR = ROOT / "data" / "v2"

# Realistic Spanish regional distribution (120 stations total)
REGION_COUNTS: list[tuple[str, int, tuple[str, ...]]] = [
    ("Andalucía", 22, ("carretera", "mixta", "urbana")),
    ("Cataluña", 18, ("urbana", "mixta", "carretera")),
    ("Madrid", 16, ("urbana", "urbana", "mixta")),
    ("Comunitat Valenciana", 14, ("mixta", "carretera", "urbana")),
    ("Castilla y León", 10, ("carretera", "carretera", "mixta")),
    ("Galicia", 8, ("carretera", "mixta", "urbana")),
    ("Castilla-La Mancha", 8, ("carretera", "carretera", "mixta")),
    ("País Vasco", 6, ("urbana", "mixta", "carretera")),
    ("Aragón", 5, ("carretera", "mixta", "urbana")),
    ("Región de Murcia", 5, ("mixta", "carretera", "urbana")),
    ("Extremadura", 3, ("carretera", "mixta")),
    ("Asturias", 3, ("mixta", "urbana", "carretera")),
    ("Navarra", 2, ("carretera", "mixta")),
]

SCHEMA = {
    "customers": "customer_id TEXT PRIMARY KEY,name TEXT,segment TEXT",
    "providers": "provider_id TEXT PRIMARY KEY,name TEXT,specialty TEXT",
    "stations": "station_id TEXT PRIMARY KEY,customer_id TEXT REFERENCES customers,provider_id TEXT REFERENCES providers,name TEXT,region TEXT,station_type TEXT",
    "products": "product_id TEXT PRIMARY KEY,name TEXT",
    "tanks": "tank_id TEXT PRIMARY KEY,station_id TEXT REFERENCES stations,product_id TEXT REFERENCES products,capacity_l INTEGER,nominal_sales_l_day INTEGER",
    "equipment": "equipment_id TEXT PRIMARY KEY,station_id TEXT REFERENCES stations,tank_id TEXT REFERENCES tanks,equipment_type TEXT",
    "sales": "record_id TEXT PRIMARY KEY,source_ref TEXT,tank_id TEXT REFERENCES tanks,operational_date TEXT,event_at TEXT,received_at TEXT,volume_l INTEGER,transaction_count INTEGER",
    "deliveries": "record_id TEXT PRIMARY KEY,source_ref TEXT,tank_id TEXT REFERENCES tanks,operational_date TEXT,event_at TEXT,received_at TEXT,volume_l INTEGER",
    "adjustments": "record_id TEXT PRIMARY KEY,tank_id TEXT REFERENCES tanks,operational_date TEXT,event_at TEXT,volume_l INTEGER,reason TEXT",
    "readings": "record_id TEXT PRIMARY KEY,source_ref TEXT,tank_id TEXT REFERENCES tanks,operational_date TEXT,measured_at TEXT,received_at TEXT,reading_kind TEXT,volume_l INTEGER,temperature_c REAL",
    "equipment_status": "status_id TEXT PRIMARY KEY,equipment_id TEXT REFERENCES equipment,operational_date TEXT,observed_at TEXT,status TEXT,latency_ms INTEGER,battery_pct INTEGER",
    "work_orders": "order_id TEXT PRIMARY KEY,equipment_id TEXT REFERENCES equipment,opened_at TEXT,closed_at TEXT,description TEXT,status TEXT",
}

KINDS = {
    "physical_loss_gradual": 12,
    "physical_loss_step": 1,
    "missing_delivery": 1,
    "duplicate_delivery": 1,
    "wrong_delivery_volume": 1,
    "duplicate_sale": 1,
    "missing_sale": 1,
    "late_sale": 1,
    "wrong_sale_date": 1,
    "missing_close": 3,
    "duplicate_close": 2,
    "frozen_sensor": 5,
    "out_of_range": 1,
    "sensor_bias": 7,
    "temperature_bias": 5,
    "communications_failure": 3,
    "pending_adjustment": 2,
    "intermittent_bias": 8,
}


def iso(d: dt.date, h: str) -> str:
    return f"{d.isoformat()}T{h}:00Z"


def generate_v2(out_dir: Path = V2_DIR, days: int = 730, seed: int = 20261202) -> dict:
    t0 = time.perf_counter()
    gt_dir = out_dir / "ground-truth"
    out_dir.mkdir(parents=True, exist_ok=True)
    gt_dir.mkdir(parents=True, exist_ok=True)
    db_path = out_dir / "monigas_v2.sqlite"
    db_path.unlink(missing_ok=True)

    rng = random.Random(seed)
    start = dt.date(2024, 12, 3)

    db = sqlite3.connect(db_path)
    db.execute("PRAGMA foreign_keys=OFF")
    db.execute("PRAGMA journal_mode=OFF")
    db.execute("PRAGMA synchronous=OFF")
    db.execute("PRAGMA temp_store=MEMORY")
    for name, ddl in SCHEMA.items():
        db.execute(f"CREATE TABLE {name} ({ddl})")

    buffers: dict[str, list[tuple]] = {k: [] for k in SCHEMA}
    counts: Counter[str] = Counter()

    def flush(name: str) -> None:
        b = buffers[name]
        if b:
            db.executemany(f"INSERT INTO {name} VALUES ({','.join('?' for _ in b[0])})", b)
            b.clear()

    def add(name: str, row: tuple) -> None:
        b = buffers[name]
        b.append(row)
        counts[name] += 1
        if len(b) >= 20000:
            flush(name)

    # 20 fictional operators & 12 fictional maintenance providers
    for i in range(1, 21):
        add("customers", (f"C{i:03}", f"Operador ficticio {i:02}", "red nacional" if i <= 6 else ("red regional" if i <= 14 else "independiente")))
    for i in range(1, 13):
        add("providers", (f"M{i:03}", f"Mantenimiento ficticio {i:02}", "instrumentación y telemetría ATG"))
    for p, n in [("G95", "Gasolina 95"), ("G98", "Gasolina 98"), ("DIE", "Gasóleo A")]:
        add("products", (p, n))

    # Build realistic non-uniform region pool (120 stations) and shuffle deterministically
    region_pool: list[tuple[str, str]] = []
    for reg, cnt, types in REGION_COUNTS:
        for k in range(cnt):
            region_pool.append((reg, types[k % len(types)]))
    rng.shuffle(region_pool)
    stations = len(region_pool)

    tanks: list[tuple[str, str, int, int]] = []
    for i, (reg, typ) in enumerate(region_pool, start=1):
        s = f"E{i:03}"
        add("stations", (s, f"C{(i - 1) % 20 + 1:03}", f"M{(i - 1) % 12 + 1:03}", f"Estación ficticia {i:03}", reg, typ))
        add("equipment", (s + "-GW", s, None, "gateway"))
        # Higher volume in urban / highway stations
        vol_mult = 1.25 if typ == "carretera" else (1.10 if typ == "urbana" else 0.95)
        for j, p in enumerate(["G95", "G98", "DIE", "DIE"] if i % 3 == 0 else ["G95", "G98", "DIE", "G95"], 1):
            t = f"{s}-T{j}"
            cap = rng.choice([25000, 30000, 40000, 50000, 60000])
            base = int(rng.uniform(900, 3600) * vol_mult * (0.55 if p == "G98" else 1.0))
            tanks.append((t, s, cap, base))
            add("tanks", (t, s, p, cap, base))
            add("equipment", (t + "-ATG", s, t, "sonda ATG simulada"))

    for n in SCHEMA:
        flush(n)

    event_count = 0
    type_counts: Counter[str] = Counter()
    order_n = 0
    kind_keys = list(KINDS)

    with (gt_dir / "events.csv").open("w", newline="", encoding="utf-8") as ef, (
        gt_dir / "physical_daily.csv"
    ).open("w", newline="", encoding="utf-8") as pf:
        ew = csv.writer(ef)
        pw = csv.writer(pf)
        ew.writerow(["scenario_id", "tank_id", "kind", "start_date", "end_date", "expected_effect"])
        pw.writerow(["tank_id", "operational_date", "opening_l", "delivered_l", "sold_l", "adjustment_l", "loss_l", "closing_l", "scenario_id"])

        for ix, (t, s, cap, base) in enumerate(tanks):
            schedule: dict[int, tuple[str, str]] = {}
            if days >= 60 and ix % 4 != 3:
                for k in range(3):
                    lo = 10 + k * (days - 20) // 3
                    hi = min(days - 14, lo + max(0, (days - 20) // 3 - 14))
                    offset = rng.randint(lo, max(lo, hi))
                    kind = kind_keys[event_count % len(kind_keys)]
                    dur = KINDS[kind]
                    end = min(days - 1, offset + dur - 1)
                    event_count += 1
                    sid = f"X{event_count:05}"
                    type_counts[kind] += 1
                    for day in range(offset, end + 1):
                        schedule[day] = (kind, sid)
                    ew.writerow([
                        sid, t, kind,
                        (start + dt.timedelta(days=offset)).isoformat(),
                        (start + dt.timedelta(days=end)).isoformat(),
                        "physical loss" if kind.startswith("physical_loss") else "observed data or equipment distortion",
                    ])
                    if kind in ("communications_failure", "frozen_sensor", "sensor_bias"):
                        order_n += 1
                        add(
                            "work_orders",
                            (
                                f"WO{order_n:05}",
                                t + "-ATG",
                                iso(start + dt.timedelta(days=offset + 1), "09:00"),
                                iso(start + dt.timedelta(days=end + 1), "16:00") if end + 1 < days else None,
                                "Revisión programada de equipo",
                                "closed" if end + 1 < days else "open",
                            ),
                        )

            stock = int(cap * rng.uniform(0.45, 0.75))
            last_close = stock
            frozen = None
            for di in range(days):
                d = start + dt.timedelta(days=di)
                ds = d.isoformat()
                key = f"{t}-{ds}"
                kind, sid = schedule.get(di, ("", ""))
                opening = stock
                temp = round(17 + 8 * math.sin(2 * math.pi * (d.timetuple().tm_yday - 105) / 365) + rng.gauss(0, 1.3), 1)
                expected = max(60, int(base * (0.88 if d.weekday() >= 5 else 1.05) * (1 + 0.12 * math.sin(2 * math.pi * di / 365)) * rng.uniform(0.8, 1.2)))
                delivered = 0
                sold = 0
                adj = 0
                loss = 0

                def read(tag: str, clock: str, vol: int) -> None:
                    nonlocal last_close, frozen
                    if kind == "communications_failure" or (tag == "close" and kind == "missing_close"):
                        return
                    observed = max(0, min(cap, vol + rng.randint(-8, 8)))
                    if kind == "sensor_bias":
                        observed += 95
                    if kind == "intermittent_bias" and di % 2 == 0:
                        observed += 160
                    if kind == "temperature_bias":
                        observed += int(vol * 0.0012 * (temp - 15))
                    if kind == "frozen_sensor":
                        if frozen is None:
                            frozen = last_close
                        observed = frozen
                    else:
                        frozen = None
                    if tag == "close" and kind == "out_of_range":
                        observed = cap + 500
                    ref = key + "-" + tag
                    row = (ref + "-1", ref, t, ds, iso(d, clock), iso(d, clock), tag, observed, temp)
                    add("readings", row)
                    if tag == "close":
                        last_close = observed
                        if kind == "duplicate_close":
                            add("readings", (ref + "-2", *row[1:]))

                read("open", "00:00", stock)
                for b, (hour, rhour) in enumerate([("02:00", "03:00"), ("06:00", "07:00"), ("10:00", "11:00"), ("14:00", "15:00"), ("18:00", "19:00"), ("22:00", "23:59")]):
                    if b == 2 and (stock < cap * 0.40 or kind in ("missing_delivery", "duplicate_delivery", "wrong_delivery_volume")):
                        delivered = max(0, int(cap * 0.82) - stock)
                        stock += delivered
                        if delivered and kind != "missing_delivery":
                            ref = key + "-D"
                            amount = delivered + 300 if kind == "wrong_delivery_volume" else delivered
                            row = (ref + "-1", ref, t, ds, iso(d, "09:00"), iso(d, "09:00"), amount)
                            add("deliveries", row)
                            if kind == "duplicate_delivery":
                                add("deliveries", (ref + "-2", *row[1:]))
                    if b == 4 and (kind == "pending_adjustment" or rng.random() < 0.008):
                        adj = min(cap - stock, max(-stock, -40 if kind == "pending_adjustment" else rng.choice([-15, 15, 25])))
                        stock += adj
                        if kind != "pending_adjustment":
                            add("adjustments", (key + "-A", t, ds, iso(d, "17:00"), adj, "ajuste físico simulado documentado"))
                    if b == 5 and kind.startswith("physical_loss"):
                        loss = min(stock, 20 if kind == "physical_loss_gradual" else 450)
                        stock -= loss
                    amount = min(stock, max(1, int(expected * [0.08, 0.12, 0.19, 0.23, 0.25, 0.13][b] * rng.uniform(0.9, 1.1))))
                    stock -= amount
                    sold += amount
                    if not (b == 3 and kind == "missing_sale"):
                        ref = key + f"-S{b}"
                        when = iso(d, hour)
                        received = iso(d + dt.timedelta(days=1), hour) if b == 3 and kind == "late_sale" else when
                        od = (d + dt.timedelta(days=1)).isoformat() if b == 3 and kind == "wrong_sale_date" else ds
                        row = (ref + "-1", ref, t, od, when, received, amount, max(1, round(amount / 35)))
                        add("sales", row)
                        if b == 3 and kind == "duplicate_sale":
                            add("sales", (ref + "-2", *row[1:]))
                    read("close" if b == 5 else f"interval_{b + 1}", rhour, stock)

                status = "offline" if kind == "communications_failure" else "stale" if kind == "frozen_sensor" else "online"
                add("equipment_status", (key + "-ATG", t + "-ATG", ds, iso(d, "23:59"), status, None if status == "offline" else rng.randint(25, 240), rng.randint(55, 100)))
                assert 0 <= stock <= cap and stock == opening + delivered - sold + adj - loss
                pw.writerow([t, ds, opening, delivered, sold, adj, loss, stock, sid])

        for i in range(1, stations + 1):
            s = f"E{i:03}"
            for di in range(days):
                d = start + dt.timedelta(days=di)
                status = "offline" if rng.random() < 0.002 else "online"
                add("equipment_status", (s + "-GW-" + d.isoformat(), s + "-GW", d.isoformat(), iso(d, "23:59"), status, None if status == "offline" else rng.randint(15, 170), None))

    for n in SCHEMA:
        flush(n)
    for tbl in ("sales", "deliveries", "adjustments", "readings"):
        db.execute(f"CREATE INDEX idx_{tbl}_tank_date ON {tbl}(tank_id,operational_date)")
    db.execute("CREATE INDEX idx_status_equipment_date ON equipment_status(equipment_id,operational_date)")
    db.commit()
    db.close()

    manifest = {
        "dataset_version": "2.0.0",
        "seed": seed,
        "synthetic": True,
        "timezone": "UTC",
        "start_date": start.isoformat(),
        "end_date": (start + dt.timedelta(days=days - 1)).isoformat(),
        "stations": stations,
        "tanks": len(tanks),
        "days": days,
        "regions_distribution": {reg: cnt for reg, cnt, _ in REGION_COUNTS},
        "operational_rows": sum(counts.values()),
        "rows_by_table": dict(counts),
        "truth_rows": {"events": event_count, "physical_daily": len(tanks) * days},
        "scenarios_by_kind": dict(type_counts),
        "generation_seconds": round(time.perf_counter() - t0, 2),
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    m = generate_v2()
    print(json.dumps(m, indent=2, ensure_ascii=False))
