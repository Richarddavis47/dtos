from collect import *
async def grab():
 async with httpx.AsyncClient(timeout=30) as c:
  for w in range(11,19):
   try:
    raw,n,d=await SleeperProjectionClient().fetch(c,season=2026,week=w)
    save('proj'+str(w),raw);log(w,[len(raw),d,hashlib.sha256(json.dumps(raw).encode()).hexdigest()])
   except Exception as e:log(w,str(e)[:160])
asyncio.run(grab())
