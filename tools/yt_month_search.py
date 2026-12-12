# YouTube検索（今月公開・再生数順）を取得してチャンネル別に集計する。使い方: python3 -I tools/yt_month_search.py 検索語1 検索語2 ...  （結果は tools/res.json）
import re,json,sys,urllib.request,urllib.parse,collections,time
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120 Safari/537.36"
def fetch(q):
    u="https://www.youtube.com/results?search_query="+urllib.parse.quote(q)+"&sp=CAMSBAgEEAE%253D&hl=ja&gl=JP"
    r=urllib.request.Request(u,headers={"User-Agent":UA,"Accept-Language":"ja-JP"})
    t=urllib.request.urlopen(r,timeout=40).read().decode("utf-8","ignore")
    m=re.search(r"var ytInitialData = (\{.*?\});</script>",t,re.S)
    d=json.loads(m.group(1)); out=[]
    def walk(o):
        if isinstance(o,dict):
            if "videoRenderer" in o:
                v=o["videoRenderer"]
                def txt(x): return x.get("simpleText") or "".join(r.get("text","") for r in x.get("runs",[])) if x else ""
                out.append(dict(id=v.get("videoId"),title=txt(v.get("title")),ch=txt(v.get("ownerText")),
                  views=int(re.sub(r"\D","",txt(v.get("viewCountText")) or "0") or 0),
                  pub=txt(v.get("publishedTimeText")),len=txt(v.get("lengthText"))))
            for x in o.values(): walk(x)
        elif isinstance(o,list):
            for x in o: walk(x)
    walk(d); return out
qs=sys.argv[1:]
allv={}
for q in qs:
    try:
        for v in fetch(q): allv[v["id"]]=v
    except Exception as e: print("ERR",q,e,file=sys.stderr)
    time.sleep(1.5)
json.dump(list(allv.values()),open(sys.argv[0].replace("yt.py","res.json"),"w"),ensure_ascii=False,indent=1)
ch=collections.defaultdict(list)
for v in allv.values(): ch[v["ch"]].append(v)
rank=sorted(ch.items(),key=lambda kv:-sum(x["views"] for x in kv[1]))
for name,vs in rank[:40]:
    vs.sort(key=lambda x:-x["views"])
    print(f"## {name}  合計{sum(x['views'] for x in vs):,} / {len(vs)}本")
    for x in vs[:3]: print(f"   {x['views']:>9,} {x['pub']:<8} {x['len']:<8} {x['title'][:80]}  https://youtu.be/{x['id']}")
