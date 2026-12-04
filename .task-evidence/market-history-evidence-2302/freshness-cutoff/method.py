"""Deterministic production restoration boundary using the existing fixture."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
import hashlib
import json
import os
import subprocess

from services import league_preparation as preparation
from src.core.league_runtime import LeagueRuntime
from src.platform import cache_budget
from tests.test_league_entry_coordination import CachedPublicationTests
from tools.validation.restoration_unused_memory import refresh_fixture_cache_timestamp

CLOCK = datetime(2026, 12, 3, 20, 0, tzinfo=timezone.utc)
BUDGET = 30 * 86400


class FrozenDateTime(datetime):
    @classmethod
    def now(cls, tz=None):
        return CLOCK.replace(tzinfo=None) if tz is None else CLOCK.astimezone(tz)


assert cache_budget.JSON_BUDGET.maximum_age_seconds == BUDGET
fixture = CachedPublicationTests()
fixture.setUp()
results = []
byte_check = None
try:
    for component in ("envelope", "file"):
        for offset in (-1, 0, 1):
            age = BUDGET + offset
            sync = CLOCK - timedelta(seconds=age) if component == "envelope" else CLOCK
            mtime = CLOCK - timedelta(seconds=age) if component == "file" else CLOCK
            fixture.path.write_text(json.dumps({"data": fixture.data, "last_sync": sync.isoformat()}))
            os.utime(fixture.path, (mtime.timestamp(), mtime.timestamp()))
            checksum = hashlib.sha256(fixture.path.read_bytes()).hexdigest()
            runtime = LeagueRuntime("200")
            publish = Mock()
            clock = SimpleNamespace(time=CLOCK.timestamp)
            with patch.object(preparation, "datetime", FrozenDateTime), patch.object(preparation, "time", clock), patch.object(cache_budget, "time", clock):
                restored = preparation.restore_cached_runtime(runtime, publish, expected_season=2026)
            assert restored is (offset <= 0), (component, offset, runtime.lifecycle)
            assert hashlib.sha256(fixture.path.read_bytes()).hexdigest() == checksum
            if restored:
                publish.assert_called_once_with(runtime)
                assert runtime.state["data"] == fixture.data
            else:
                publish.assert_not_called()
                assert not runtime.state["data"]
                assert runtime.lifecycle["cache_restore"] == ("incompatible" if component == "envelope" else "not_reusable")
            results.append({"component": component, "age_seconds": age,
                            "restored": restored, "publication_calls": publish.call_count,
                            "lifecycle": runtime.lifecycle["cache_restore"], "original_bytes_preserved": True})
    old_timestamp = (CLOCK - timedelta(days=31)).isoformat(timespec="microseconds")
    test_timestamp = CLOCK.isoformat(timespec="microseconds")
    fixture.path.write_text(json.dumps({"data": fixture.data, "last_sync": old_timestamp}))
    old_bytes = fixture.path.read_bytes()
    assert refresh_fixture_cache_timestamp(fixture.path, test_timestamp) == old_timestamp
    new_bytes = fixture.path.read_bytes()
    assert len(old_bytes) == len(new_bytes)
    assert new_bytes.replace(test_timestamp.encode(), old_timestamp.encode(), 1) == old_bytes
    byte_check = {"only_timestamp_changed": True, "offset_days": 31,
                  "identical_size": len(old_bytes)}
finally:
    fixture.doCleanups()

head, tree = subprocess.check_output(["git", "rev-parse", "HEAD", "HEAD^{tree}"], text=True).splitlines()
print(json.dumps({"head": head, "tree": tree, "limit_seconds": BUDGET, "fixed_clock_utc": CLOCK.isoformat(),
                  "cases": results, "disposable_copy_selection": byte_check, "passed": True}, indent=2))
