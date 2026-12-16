"""Probe the ordinary authenticated roster route with all slot matching fenced."""
from unittest.mock import patch
from tests.test_offer_comparison_browser import OfferComparisonBrowserTests
from pathlib import Path
import json, sys

label = sys.argv[1]
assert label in {"initial", "corrected"}
test = OfferComparisonBrowserTests()
try:
    _, _, f = test.fixture(superflex=True)
    with patch("src.core.intelligence.upcoming_byes._fit", side_effect=AssertionError("ordinary route requested slot matching")) as solver:
        result = None
        try:
            result = f.editor.client.get("/teams/1")
        except AssertionError as error:
            assert str(error) == "ordinary route requested slot matching", str(error)
        calls = solver.call_count
    if label == "initial":
        assert calls > 0 and result is None
    else:
        assert calls == 0, calls
        assert result.status_code == 200
        assert "Three-season outlook" in result.text
    output = {"revision": label, "route": "/teams/1", "solver_calls": calls,
              "http": None if result is None else result.status_code,
              "scope": "Prepared authenticated disposable roster read; no trade generation."}
    Path(__file__).with_name(f"my-team-ordinary-read-{label}.json").write_text(json.dumps(output,indent=2)+"\n")
    print(json.dumps(output))
finally:
    test.doCleanups()
