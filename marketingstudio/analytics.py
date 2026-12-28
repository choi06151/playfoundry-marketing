"""Metrics, funnel, experiment statistics and budget simulation. No value is ever made up here.

Metric values come from imported CSV files (append only). Sample files are marked as samples and stay separate from
observations.
"""
from __future__ import annotations

import csv
import math
from pathlib import Path
from typing import Any

from .common import StudioError, now
from .registry import connect

FUNNEL = ["impressions", "views", "clicks", "store_visits", "wishlists", "installs", "purchases"]
REQUIRED = ("metric", "value", "source", "observed_at", "platform", "market", "verification_status")


def import_csv(project_id: str, path: Path | str, *, sample: bool = False) -> dict[str, Any]:
    """Append observations. Earlier rows are never changed; a re-import of the same row is skipped."""
    path = Path(path)
    if not path.is_file():
        raise StudioError("FILE_NOT_FOUND", f"no such file: {path}", "not_found")
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    added = skipped = 0
    with connect() as db:
        for n, row in enumerate(rows, 2):
            missing = [k for k in REQUIRED if not (row.get(k) or "").strip()]
            if missing:
                raise StudioError("BAD_METRIC_ROW", f"line {n}: missing {', '.join(missing)}", "validation")
            try:
                value = float(row["value"])
                denominator = float(row["denominator"]) if row.get("denominator") else None
            except ValueError:
                raise StudioError("BAD_METRIC_ROW", f"line {n}: value and denominator are numbers", "validation") from None
            key = (project_id, row.get("campaign_id") or "", row.get("asset_name") or "", row.get("variant") or "", row["metric"], row["observed_at"],
                   row["market"], row["platform"], row["source"], int(sample))
            found = db.execute("SELECT 1 FROM metric_observations WHERE project_id=? AND IFNULL(campaign_id,'')=? AND IFNULL(asset_name,'')=? AND IFNULL(variant,'')=? "
                               "AND metric=? AND observed_at=? AND market=? AND platform=? AND source=? AND is_sample=? AND value=?", (*key, value)).fetchone()
            if found:
                skipped += 1
                continue
            db.execute("INSERT INTO metric_observations(project_id,campaign_id,asset_name,variant,metric,value,denominator,market,platform,source,observed_at,"
                       "collected_at,metric_definition,attribution_window,confidence,verification_status,is_sample) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (project_id, row.get("campaign_id"), row.get("asset_name"), row.get("variant"), row["metric"], value, denominator, row["market"],
                        row["platform"], row["source"], row["observed_at"], now(), row.get("metric_definition"), row.get("attribution_window"),
                        row.get("confidence"), row["verification_status"], int(sample)))
            added += 1
    return {"added": added, "skipped_duplicates": skipped, "sample": sample}


def observations(project_id: str, *, sample: bool = False) -> list[dict]:
    with connect() as db:
        return [dict(r) for r in db.execute("SELECT * FROM metric_observations WHERE project_id=? AND is_sample=? ORDER BY observed_at", (project_id, int(sample)))]


def funnel(project_id: str, *, sample: bool = False) -> dict[str, Any]:
    """Totals per platform and market; a rate exists only where both of its steps were observed for the same group."""
    groups: dict[tuple, dict[str, float]] = {}
    for row in observations(project_id, sample=sample):
        group = groups.setdefault((row["platform"], row["market"]), {})
        group[row["metric"]] = group.get(row["metric"], 0) + row["value"]
    out = []
    for (platform, market), totals in sorted(groups.items()):
        present = [m for m in FUNNEL if m in totals]
        rates = [{"from": a, "to": b, "rate": round(totals[b] / totals[a], 5)} for a, b in zip(present, present[1:]) if totals[a]]
        out.append({"platform": platform, "market": market, "totals": totals, "rates": rates})
    return {"groups": out, "sample": sample, "data_available": bool(out),
            "note": "Platforms define metrics differently; groups are not added together."}


def wilson(successes: float, n: float, z: float = 1.959964) -> tuple[float, float]:
    p = successes / n
    denom = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return mid - half, mid + half


def sample_size(baseline: float, relative_lift: float, *, alpha: float = 0.05, power: float = 0.8) -> int:
    """Per variant, two sided two proportion test (normal approximation)."""
    if not 0 < baseline < 1 or relative_lift == 0 or not 0 < baseline * (1 + relative_lift) < 1:
        raise StudioError("BAD_EXPERIMENT", "baseline and baseline*(1+lift) have to lie between 0 and 1", "validation")
    from statistics import NormalDist
    p1, p2 = baseline, baseline * (1 + relative_lift)
    za, zb = NormalDist().inv_cdf(1 - alpha / 2), NormalDist().inv_cdf(power)
    pooled = (p1 + p2) / 2
    n = (za * math.sqrt(2 * pooled * (1 - pooled)) + zb * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2 / (p2 - p1) ** 2
    return math.ceil(n)


def analyze_experiment(variants: list[dict], *, alpha: float = 0.05, planned_n: int | None = None) -> dict[str, Any]:
    """variants[0] is the control; each has name, trials, successes. Holm correction for several treatments."""
    if len(variants) < 2:
        raise StudioError("BAD_EXPERIMENT", "an experiment needs a control and at least one treatment", "validation")
    for v in variants:
        if not (v["trials"] > 0 and 0 <= v["successes"] <= v["trials"]):
            raise StudioError("BAD_EXPERIMENT", f"variant '{v.get('name')}': 0 <= successes <= trials and trials > 0", "validation")
    control = variants[0]
    pc = control["successes"] / control["trials"]
    results = []
    for v in variants[1:]:
        p = v["successes"] / v["trials"]
        pooled = (v["successes"] + control["successes"]) / (v["trials"] + control["trials"])
        se = math.sqrt(pooled * (1 - pooled) * (1 / v["trials"] + 1 / control["trials"]))
        z = (p - pc) / se if se else 0.0
        results.append({"name": v["name"], "rate": round(p, 6), "difference": round(p - pc, 6), "relative_lift": round((p - pc) / pc, 4) if pc else None,
                        "p_value": math.erfc(abs(z) / math.sqrt(2)), "ci95": [round(x, 6) for x in wilson(v["successes"], v["trials"])]})
    ordered = sorted(results, key=lambda r: r["p_value"])
    still = True
    for i, r in enumerate(ordered):                                    # Holm: stop at the first that does not pass
        still = still and r["p_value"] <= alpha / (len(ordered) - i)
        r["significant_after_correction"] = still
        r["p_value"] = round(r["p_value"], 6)
    warnings = []
    if planned_n and any(v["trials"] < planned_n for v in variants):
        warnings.append(f"below the planned {planned_n} trials per variant; stopping early inflates false positives")
    if any(min(v["successes"], v["trials"] - v["successes"]) < 5 for v in variants):
        warnings.append("fewer than 5 successes or failures in a variant; the normal approximation is unreliable")
    winners = [r for r in results if r["significant_after_correction"] and r["difference"] > 0]
    if winners and not warnings:
        verdict = f"'{max(winners, key=lambda r: r['difference'])['name']}' is better than the control at alpha {alpha}"
    else:
        verdict = "no conclusion"
    return {"control": {"name": control["name"], "rate": round(pc, 6), "ci95": [round(x, 6) for x in wilson(control["successes"], control["trials"])]},
            "treatments": results, "warnings": warnings, "verdict": verdict,
            "method": "two proportion z test, Wilson intervals, Holm correction"}


def simulate_budget(inputs: dict[str, Any]) -> dict[str, Any]:
    """Three scenarios from the given assumptions. Every input is an assumption unless the caller says otherwise."""
    needed = ("budget", "cpm", "ctr", "install_rate", "purchase_rate", "average_revenue", "platform_fee")
    missing = [k for k in needed if k not in inputs]
    if missing:
        raise StudioError("MISSING_ASSUMPTION", f"give {', '.join(missing)}; no default is assumed", "validation")
    if inputs["cpm"] <= 0 or inputs["budget"] < 0 or not 0 <= inputs["platform_fee"] < 1:
        raise StudioError("BAD_ASSUMPTION", "cpm > 0, budget >= 0 and 0 <= platform_fee < 1", "validation")
    spread = float(inputs.get("spread", 0.4))
    scenarios = {}
    for name, factor, cost in (("pessimistic", 1 - spread, 1 + spread), ("base", 1.0, 1.0), ("optimistic", 1 + spread, 1 - spread)):
        impressions = inputs["budget"] / (inputs["cpm"] * cost) * 1000
        clicks = impressions * min(1, inputs["ctr"] * factor)
        installs = clicks * min(1, inputs["install_rate"] * factor)
        purchases = installs * min(1, inputs["purchase_rate"] * factor)
        revenue = purchases * inputs["average_revenue"] * factor
        net = revenue * (1 - inputs["platform_fee"])
        scenarios[name] = {"impressions": round(impressions), "clicks": round(clicks), "installs": round(installs, 1),
                           "purchases": round(purchases, 2), "revenue": round(revenue, 2), "net_revenue": round(net, 2),
                           "cpi": round(inputs["budget"] / installs, 2) if installs else None,
                           "roas": round(revenue / inputs["budget"], 3) if inputs["budget"] else None,
                           "profit": round(net - inputs["budget"], 2)}
    per_purchase = inputs["average_revenue"] * (1 - inputs["platform_fee"])
    installs_per_usd = 1000 / inputs["cpm"] * inputs["ctr"] * inputs["install_rate"]
    breakeven = 1 / (installs_per_usd * per_purchase) if installs_per_usd and per_purchase else None
    return {"kind": "SIMULATION — expected values from assumptions, not results",
            "assumptions": inputs, "spread": spread, "scenarios": scenarios,
            "breakeven_purchase_rate": round(breakeven, 5) if breakeven else None,
            "attribution_window": inputs.get("attribution_window", "not specified")}
