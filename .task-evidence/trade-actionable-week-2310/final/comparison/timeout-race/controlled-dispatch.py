"""Replay the existing timeout journey with deterministic browser dispatch latency."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, '/app')
from tests import test_trade_response_browser as checks

original = checks.trade_page


def delay_dispatch(*args, **kwargs):
    page, errors = original(*args, **kwargs)
    page.add_init_script("""(() => {
      const fetchActual = window.fetch.bind(window);
      const after = window.setTimeout.bind(window);
      let delayed = false;
      window.fetch = (input, options) => {
        if (!delayed && String(input).endsWith('/api/trades/generate')) {
          delayed = true;
          return new Promise(resolve => after(resolve, 125)).then(() => fetchActual(input, options));
        }
        return fetchActual(input, options);
      };
    })();""")
    return page, errors


checks.trade_page = delay_dispatch
suite = unittest.TestSuite([
    checks.TradeResponseBrowserTests(
        'test_bounded_timeout_late_response_and_explicit_retry_at_four_sizes'),
])
root = Path('/sys/fs/cgroup')
limit = int((root / 'memory.max').read_text())
assert limit == 2147483648
print(json.dumps({'cgroup_limit': limit, 'extra_dispatch_latency_ms': 125,
                  'cgroup_start_events': (root / 'memory.events').read_text()}), flush=True)
result = unittest.TextTestRunner(verbosity=2).run(suite)
print(json.dumps({'cgroup_end_events': (root / 'memory.events').read_text()}), flush=True)
raise SystemExit(0 if result.wasSuccessful() else 1)
