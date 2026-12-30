"""Bounded, explicit imports observed outside the scheduled OAuth collectors."""
from datetime import timedelta
import re
from .domain import day, exact, identifier, require, utc
from .evolution import digest
from .sources import number


def load_observed(store, now, reserved_ids=()):
    optional = getattr(store, "read_optional", lambda path, default: default)
    manifest = optional("state/observed-imports.json", {"schema_version": 1, "files": []})
    exact(manifest, {"schema_version", "files"})
    require(manifest["schema_version"] == 1 and isinstance(manifest["files"], list)
            and len(manifest["files"]) + len(reserved_ids) <= 12, "invalid_observed_manifest")
    snapshots, statuses, paths = {}, [], {}
    for entry in manifest["files"]:
        exact(entry, {"path", "sha256"})
        path = entry["path"]
        require(isinstance(path, str) and len(path) <= 200 and re.fullmatch(r"external/observed-[a-z0-9_-]+\.json", path)
                and path not in paths.values(), "invalid_observed_path")
        snapshot = store.read(path)
        require(digest(snapshot) == entry["sha256"], "observed_integrity_failed")
        exact(snapshot, {"schema_version", "source_id", "kind", "collection_mode", "collected_at", "period",
                         "timezone", "rows", "coverage", "limits", "provenance"})
        key = identifier(snapshot["source_id"])
        require(key not in snapshots and key not in reserved_ids, "duplicate_source_id")
        require(snapshot["schema_version"] == 1 and snapshot["kind"] == "search_console"
                and snapshot["collection_mode"] == "observed_import"
                and snapshot["coverage"] == "observed_aggregate", "invalid_observed_snapshot")
        observed = utc(snapshot["collected_at"])
        require(observed <= now + timedelta(minutes=5), "future_observed_import")
        exact(snapshot["period"], {"start", "end"})
        start, end = (day(snapshot["period"][key]) for key in ("start", "end"))
        require(start <= end <= observed.date() and (end - start).days < 180, "invalid_observed_period")
        require(snapshot["timezone"] == "America/Los_Angeles", "invalid_observed_timezone")
        provenance = snapshot["provenance"]
        exact(provenance, {"provider", "tool", "property", "search_type", "data_source", "settled_through"})
        require(provenance["provider"] == "gsc_wizard" and provenance["tool"] == "get_site_summary"
                and provenance["search_type"] == "web" and provenance["data_source"] in {"api", "warehouse"}
                and isinstance(provenance["property"], str) and 1 <= len(provenance["property"]) <= 200,
                "invalid_observed_provenance")
        require(end <= day(provenance["settled_through"]) <= observed.date(), "observed_period_unsettled")
        require(isinstance(snapshot["rows"], list) and len(snapshot["rows"]) == 1, "invalid_observed_rows")
        row = snapshot["rows"][0]
        exact(row, {"clicks", "impressions", "ctr_percent", "avg_position"})
        for metric in row.values():
            require(type(metric) in {int, float}, "invalid_observed_metric")
            number(metric)
        require(type(row["clicks"]) is int and type(row["impressions"]) is int
                and row["clicks"] <= row["impressions"] and row["ctr_percent"] <= 100,
                "invalid_observed_metric")
        expected_ctr = 100 * row["clicks"] / row["impressions"] if row["impressions"] else 0
        require(abs(row["ctr_percent"] - expected_ctr) < 0.000001, "inconsistent_observed_ctr")
        require(isinstance(snapshot["limits"], list) and 1 <= len(snapshot["limits"]) <= 10
                and all(isinstance(v, str) and 1 <= len(v) <= 500 for v in snapshot["limits"]),
                "invalid_observed_limits")
        snapshots[key], paths[key] = snapshot, path
        statuses.append({"id": key, "kind": "search_console", "status": "observed_import" if now - observed <= timedelta(hours=48) else "observed_import_stale",
                         "coverage": snapshot["coverage"], "collected_at": snapshot["collected_at"],
                         "collection_mode": "observed_import", "automatic_refresh": False})
    return snapshots, statuses, paths
