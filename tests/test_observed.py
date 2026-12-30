from copy import deepcopy
from datetime import timedelta
import unittest
from unittest.mock import Mock

from collector.domain import InvalidData
from collector.evolution import digest
from collector.pipeline import run
from collector.retrieval import retrieve
from test_analytics import NOW, FakeStore


def imported_store():
    store = FakeStore()
    snapshot = {"schema_version": 1, "source_id": "observed-search", "kind": "search_console",
                "collection_mode": "observed_import", "collected_at": NOW.isoformat(),
                "period": {"start": "2026-12-01", "end": "2026-12-20"},
                "timezone": "America/Los_Angeles", "rows": [
                    {"clicks": 4, "impressions": 20, "ctr_percent": 20.0, "avg_position": 3.5}],
                "coverage": "observed_aggregate", "limits": ["Synthetic fixture; no automatic refresh."],
                "provenance": {"provider": "gsc_wizard", "tool": "get_site_summary", "property": "sc-domain:example.com",
                               "search_type": "web", "data_source": "api", "settled_through": "2026-12-21"}}
    store.files["external/observed-search.json"] = snapshot
    store.files["state/observed-imports.json"] = {"schema_version": 1, "files": [
        {"path": "external/observed-search.json", "sha256": digest(snapshot)}]}
    return store


class ObservedImportTests(unittest.TestCase):
    def test_scheduled_replay_keeps_source_time_and_retrievable_citations_without_network(self):
        store = imported_store()
        original = deepcopy(store.files["external/observed-search.json"])
        http = Mock(side_effect=AssertionError("No provider call authorized"))
        run(store, NOW, http=http, collection_id="first")
        run(store, NOW + timedelta(minutes=30), http=http, collection_id="second")
        self.assertFalse(http.called)
        self.assertEqual(store.files["external/observed-search.json"], original)
        report = store.files["reports/latest.json"]
        self.assertEqual(report["collection_status"], "observed_import")
        self.assertEqual(report["status"], "awaiting_sources")
        self.assertEqual(store.files["state/evolution.json"]["fronts"]["seo"]["coverage"], "observed")
        self.assertFalse(store.files["state/evolution.json"]["new_evidence"])
        response = retrieve("SEO cliques", store.files["knowledge/contexts.json"], "a" * 40,
                            now=NOW, topic="source-observed-search")
        doc = response["contexts"][0]
        self.assertEqual(doc["source_revision"], "a" * 40)
        self.assertEqual(doc["evidence"]["period"], original["period"])
        self.assertFalse(doc["evidence"]["automatic_refresh"])
        for pointer in doc["source"]["pointers"]:
            self.assertIn(pointer[1:], original)

    def test_stale_import_is_not_refreshed_by_scheduler_or_claimed_as_current_coverage(self):
        store = imported_store()
        later = NOW + timedelta(hours=49)
        run(store, later)
        self.assertEqual(store.files["reports/latest.json"]["collection_status"], "observed_import_stale")
        self.assertEqual(store.files["state/evolution.json"]["fronts"]["seo"]["coverage"], "missing_evidence")
        result = retrieve("SEO cliques", store.files["knowledge/contexts.json"], "a" * 40,
                          now=later, topic="source-observed-search")
        self.assertFalse(result["contexts"])

    def test_tampering_or_missing_file_blocks_entire_promotion(self):
        store = imported_store()
        store.files["external/observed-search.json"]["rows"][0]["clicks"] = 999
        with self.assertRaises(InvalidData):
            run(store, NOW)
        self.assertEqual(store.writes, 0)

    def test_invalid_units_future_period_and_colliding_official_id_are_rejected(self):
        for change in ("ctr", "future", "collision", "path"):
            store = imported_store()
            snapshot = store.files["external/observed-search.json"]
            if change == "ctr":
                snapshot["rows"][0]["ctr_percent"] = .2
            elif change == "future":
                snapshot["period"]["end"] = "2027-01-01"
            elif change == "collision":
                store.files["config/sources.json"]["sources"] = [
                    {"id": "observed-search", "kind": "search_console", "enabled": False}]
            else:
                store.files["state/observed-imports.json"]["files"][0]["path"] = "../private.json"
            store.files["state/observed-imports.json"]["files"][0]["sha256"] = digest(snapshot)
            with self.subTest(change=change), self.assertRaises(InvalidData):
                run(store, NOW)
            self.assertEqual(store.writes, 0)
