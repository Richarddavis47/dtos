from pathlib import Path
p=Path('/workspace/release2352/customer-audit/probe.py')
s=p.read_text()
i=s.index(" with patch.object(BrowserContext")
j=s.index(" save('navigation'",i)
s=s[:i]+''' cycles=[]
 rss=lambda:psutil.Process().memory_info().rss
 memory=lambda:int(Path('/sys/fs/cgroup/memory.current').read_text())
 for n in range(6):
  before=rss()
  i=len(samples)
  with patch.object(BrowserContext,'new_page',new):
   r=unittest.TextTestRunner(verbosity=2).run(Acceptance('test_authenticated_product_navigation_and_league_switching'))
   assert r.wasSuccessful() and not r.skipped
  assert len(samples)-i==72
  after=rss()
  collected=gc.collect()
  cycles.append(dict(cycle=n+1,entries=len(samples)-i,before=before,first=samples[i],last=samples[-1],peak_sample=max(samples[i:]),after_teardown=after,after_collection=rss(),objects_collected=collected,cgroup=memory(),children=len(psutil.Process().children(recursive=True))))
  save('cycles',cycles)
  if n==0: initial=(records.copy(),requests.copy(),samples.copy())
 with patch.object(BrowserContext,'new_page',new):
  r=unittest.TextTestRunner(verbosity=2).run(TradeShortlistTests('test_save_reopen_and_remove_across_sessions'))
  assert r.wasSuccessful() and not r.skipped
 save('all-cycles',dict(process_rss=samples,route_times=[(x['path'],x['dom_ms']) for x in records]))
 records,requests,samples=initial
'''+s[j:]
p.write_text(s)
