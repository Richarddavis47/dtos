"""January is still part of the same league season until an observed renewal."""
from datetime import datetime
from unittest import TestCase
from unittest.mock import patch

from services import history
from src.core.history_context.store import CanonicalHistoryStore


class ProgressSeasonTests(TestCase):
    def test_open_season_is_stable_across_midnight_and_changes_on_renewal(self):
        store = CanonicalHistoryStore()
        current = {"league": {"league_id": "a", "season": "2026", "status": "post_season"}}
        store.update_current("a", current)
        store.update_current("b", {"league": {"league_id": "b", "season": 2027}})
        with patch.multiple(history, historical_store=store, canonical_history_store=store), \
                patch.object(store, "_cache_index", return_value={yr: "cached" for yr in range(2021, 2026)}), \
                patch.object(store, "season_chain", return_value=None), patch.object(history, "datetime") as clock:
            clock.now.return_value = datetime(2026, 12, 31, 23, 59, 59)
            before = history.canonical_history_progress("a")
            clock.now.return_value = datetime(2027, 1, 1, 0, 0, 1)
            after = history.canonical_history_progress("a")
            self.assertEqual(before, after)
            self.assertEqual((after["completed_steps"], after["total_steps"]), (5, 6))
            self.assertEqual(after["pending_seasons"], [2026])
            self.assertEqual(after["missing_seasons"], [])
            self.assertEqual(after["status"], "completed_with_pending")
            self.assertEqual(history.canonical_history_progress("b")["missing_seasons"], [2026])
            self.assertEqual(history.canonical_history_progress("a", current_year=2027)["pending_seasons"], [2027])
            store.update_current("a", {"league": {"league_id": "a", "season": "2027"}})
            store.release_current("a", current)
            self.assertEqual(history.canonical_history_progress("a")["pending_seasons"], [2027])

    def test_foreign_and_malformed_seasons_cannot_determine_scope(self):
        store = CanonicalHistoryStore()
        for league, season in (("other", 2025), ("a", "20x7"), ("a", 2027.0), ("a", None), ("a", "9999")):
            store.update_current("a", {"league": {"league_id": league, "season": season}})
            self.assertIsNone(store.active_league_season("a"))
