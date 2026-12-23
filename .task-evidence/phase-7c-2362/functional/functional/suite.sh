set -euo pipefail
cat /sys/fs/cgroup/{memory.max,memory.swap.max,cpu.max}
trap 'cat /sys/fs/cgroup/{memory.peak,memory.events}' EXIT
python /output/probe.py | tee /output/after.log
python -m unittest -v tests.test_trade_discovery_coverage tests.test_trade_exchange_candidates tests.test_trade_discovery_repair tests.test_trade_search_guidance tests.test_trade_efficiency tests.test_trade_construction_performance tests.test_personal_rankings_partial tests.test_personal_rankings_recovery_trade tests.test_personal_rankings tests.test_personal_trade_browser tests.test_personal_trade_workflows tests.test_trade_for_acquisition tests.test_trade_price_contract tests.test_trade_strategy_review tests.test_trade_franchise tests.test_trade_performance tests.test_trade_shortlist tests.test_trade_recorded_context tests.test_custom_market_readiness 2>&1 | tee /output/functional.log
