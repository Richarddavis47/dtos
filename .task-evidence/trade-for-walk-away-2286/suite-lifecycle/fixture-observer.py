
# Additional local diagnosis. Keep original observation and application intact.
if os.environ.get("DTOS_ATTRIBUTION_TEST_LOG") and "discover" in sys.argv:
    import gc
    import logging
    import psutil

    _fixture = None
    _sink = open("/output/lifecycle-observations.jsonl", "a", buffering=1)
    _self = psutil.Process()

    def _snapshot(detail=False):
        proc = Path("/proc/self/status").read_text().splitlines()
        sizes = {k: int(v.strip().split()[0]) * 1024
                 for line in proc if (k := line.split(":", 1)[0]) in
                 {"VmRSS", "RssAnon", "RssFile", "RssShmem"}
                 for v in (line.partition(":")[2],)}
        sizes["threads"] = _self.num_threads()
        sizes["gc_counts"] = gc.get_count()
        sizes["charged"] = int(Path("/sys/fs/cgroup/memory.current").read_text())
        if detail:
            processes = []
            for p in _self.children(recursive=True)[:24]:
                try:
                    if p.status() == psutil.STATUS_ZOMBIE:
                        continue
                    cmd = p.cmdline()
                    role = next((x.removeprefix("--type=") for x in cmd if x.startswith("--type=")), None)
                    name = p.name()
                    if name == "chromium":
                        role = role or "browser"
                    elif cmd and "/playwright/driver/node" in cmd[0]:
                        role = "playwright-driver"
                    info = p.memory_full_info()
                    processes.append(dict(pid=p.pid,name=name,role=role,pss=info.pss,uss=info.uss))
                except (psutil.NoSuchProcess,psutil.AccessDenied):
                    pass
            sizes["children"] = processes
        return sizes

    def _emit(event, test, **kw):
        with _lock:
            _sink.write(json.dumps(dict(event=event, test=test,time=time.time(),**kw))+"\n")

    def _is_browser(test):
        return "browser" in test or test.startswith("test_00_trade") or test.startswith("test_contextual_back")

    def _wrap_boundary(method, event):
        original = getattr(unittest.TestResult, method)

        def observed(self, test):
            global _fixture
            name = test.id()
            if event == "fixture_start":
                _fixture = name
            value = original(self,test)
            _emit(event,name,memory=_snapshot(detail=_is_browser(name)))
            if event == "fixture_end":
                _fixture = None
            return value
        return observed

    unittest.TestResult.startTest = _wrap_boundary("startTest","fixture_start")
    unittest.TestResult.stopTest = _wrap_boundary("stopTest","fixture_end")
    _previous_subtest = unittest.TestResult.addSubTest

    def _subtest(self,test,subtest,err):
        if err is not None:
            _emit("subtest_error",test.id(),subtest=subtest.id(),error=err[0].__name__)
        return _previous_subtest(self,test,subtest,err)

    unittest.TestResult.addSubTest = _subtest
    _previous_log = logging.Logger.handle

    def _handle(self,row):
        if self.name == "dtos.trade_resources" and getattr(row,"event",None) == "trade_admission":
            _emit("trade_admission",_fixture,decision=row.diagnostic["observation"],memory=_snapshot(detail=True))
        return _previous_log(self,row)

    logging.Logger.handle = _handle
