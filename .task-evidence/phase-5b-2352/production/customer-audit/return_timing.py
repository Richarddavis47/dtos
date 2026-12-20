from probe import *
from tests.test_trade_shortlist import TradeShortlistTests
from tests.test_trade_partner_history_browser import TradePartnerHistoryBrowserTests
from playwright.sync_api import Page
observations=[]
goto=Page.goto
until=Page.wait_for_url
def open_page(self,url,*args,**kw):
 response=goto(self,url,*args,**kw)
 if 'shortlist=' in url:
  self.get_by_role('heading',name='Compare with keeping your roster').first.wait_for(timeout=12000)
  observations.append(dict(scope='saved comparison visible',width=self.viewport_size['width'],ms=round(self.evaluate('performance.now()'),1)))
 return response
def arrived(self,url,*args,**kw):
 result=until(self,url,*args,**kw)
 if '/history/team/' in self.url:
  observations.append(dict(scope='partner history load',width=self.viewport_size['width'],ms=round(self.evaluate('performance.now()'),1)))
 return result
with patch.object(Page,'goto',open_page),patch.object(Page,'wait_for_url',arrived):
 for test in [TradeShortlistTests('test_save_reopen_and_remove_across_sessions'),TradePartnerHistoryBrowserTests('test_evaluation_round_trip_retains_custom_draft_and_filters_at_four_sizes')]:
  result=unittest.TextTestRunner(verbosity=2).run(test)
  assert result.wasSuccessful() and not result.skipped
save('return-timings',dict(observations=observations,cgroup=Path('/sys/fs/cgroup/memory.max').read_text().strip(),peak=Path('/sys/fs/cgroup/memory.peak').read_text().strip(),candidate=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()))
