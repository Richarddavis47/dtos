"""Lean companion run. Reuse the same navigation assertions without retaining page data or request events."""
from probe import gc,unittest,psutil,save,Path,Counter
import sys
from tests.test_customer_experience_journeys import CustomerExperienceJourneyTests

class LeanJourney(CustomerExperienceJourneyTests):
    viewports=({'width':375,'height':667},)
    count=0
    def audit_page(self,page,path,viewport):
        super().audit_page(page,path,viewport)
        self.count+=1

def exercise():
    case=LeanJourney('test_authenticated_product_navigation_and_league_switching')
    result=unittest.TextTestRunner(verbosity=1).run(case)
    assert result.wasSuccessful() and not result.skipped and case.count==72

def mem(key):
    return int(Path('/sys/fs/cgroup/memory.'+key).read_text())

def counts():
    return Counter(type(x).__name__ for x in gc.get_objects())
assert mem('max')==2147483648
proc=psutil.Process()
samples=[]
for n in range(10):
    exercise()
    before=proc.memory_info().rss
    cleared=gc.collect()
    population=counts()
    if not n: initial=population
    samples.append(dict(cycle=n+1,entries=72,after_teardown=before,gc_reclaimed=cleared,after_collection=proc.memory_info().rss,
          blocks=sys.getallocatedblocks(),tracked=sum(population.values()),largest_increases=(population-initial).most_common(12),
          threads=proc.num_threads(),children=len(proc.children(recursive=True)),cgroup_limit=mem('max'),cgroup_peak=mem('peak'),
          cgroup_events=Path('/sys/fs/cgroup/memory.events').read_text()))
    save('lean',samples)
