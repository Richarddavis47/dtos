import sys,types,inspect
from services import recommended_trade_search as r
def set_variant(key):
 original=r.discover
 src=inspect.getsource(original)
 if key=='start':
  src=src.replace("return (sum(w['donor_optimal_starter']", "return (-sum(not w['donor_optimal_starter'] for w in row['weeks']), sum(w['donor_optimal_starter']")
 if key=='seeds':
  src=src.replace("selected_picks = [rows[0]", "selected_picks = [rows[0]")
  src=src.replace("if capital_pairs:", """if capital_pairs and intent=='REBUILD':
            capital_pairs.sort(key=lambda p: sum(1 for f in capital_pairs_copy[:capital_pairs_copy.index(p)] if f['send']['asset_id']==p['send']['asset_id']))
        if capital_pairs:""".replace('capital_pairs.sort','capital_pairs_copy=capital_pairs.copy();capital_pairs.sort'))
 scope=r.__dict__.copy();exec(src,scope)
 r.discover=scope['discover']
 return original
