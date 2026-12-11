#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
YouTube Data API v3 クライアント（歴史チャンネル調査用）

使い方:
  # 鍵の渡し方（どれか1つ）
  #   1) 環境変数:  export YT_API_KEY=AIza...
  #   2) ファイル:  tools/.yt_api_key に鍵だけを書く（.gitignore 済み）
  #   3) 引数:      --key AIza...

  # 今月公開・再生数順でテーマ検索（channel単位で集計）
  python3 -I tools/yt_api.py search "歴史 解説" "日本史" "焼き鳥 歴史" --days 30 --order viewCount --pages 2

  # チャンネルの最近の動画と統計
  python3 -I tools/yt_api.py channel UCxxxx --max 20

  # 動画IDの詳細（再生数・高評価・長さ）
  python3 -I tools/yt_api.py videos VIDEOID1 VIDEOID2

鍵が無い/使えないときは tools/yt_month_search.py（スクレイピング版）を使う。
API は search.list が1回100ユニット消費するので、--pages を上げすぎないこと（1日1万ユニットが無料枠）。
"""
import sys, os, json, time, argparse, urllib.request, urllib.parse, datetime, collections

API = "https://youtube.googleapis.com/youtube/v3"

def load_key(args_key):
    if args_key:
        return args_key.strip()
    k = os.environ.get("YT_API_KEY", "").strip()
    if k:
        return k
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".yt_api_key")
    if os.path.exists(p):
        return open(p, encoding="utf-8").read().strip()
    return ""

def call(key, path, **params):
    headers = {"Accept": "application/json"}
    if key:
        # ローカルに鍵がある場合はクエリに載せる
        params["key"] = key
    else:
        # 鍵が無い場合は www.googleapis.com 宛てにヘッダーを付け、
        # 環境プロキシが x-goog-api-key を差し込むのに任せる
        headers["x-goog-api-key"] = "proxy-injected"
    url = f"{API}/{path}?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "ignore")
        sys.stderr.write(f"HTTP {e.code} on {path}: {body[:400]}\n")
        raise

def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")

def chunk(lst, n):
    for i in range(0, len(lst), n):
        yield lst[i:i+n]

def hydrate(key, ids):
    """videoId のリスト → 再生数・長さ入りの dict リスト"""
    out = []
    for group in chunk(ids, 50):
        d = call(key, "videos", part="snippet,statistics,contentDetails", id=",".join(group), maxResults=50)
        for v in d.get("items", []):
            st = v.get("statistics", {})
            out.append(dict(
                id=v["id"],
                title=v["snippet"]["title"],
                ch=v["snippet"]["channelTitle"],
                chId=v["snippet"]["channelId"],
                pub=v["snippet"]["publishedAt"][:10],
                views=int(st.get("viewCount", 0) or 0),
                likes=int(st.get("likeCount", 0) or 0),
                comments=int(st.get("commentCount", 0) or 0),
                dur=v.get("contentDetails", {}).get("duration", ""),
            ))
    return out

def cmd_search(key, args):
    after = iso(datetime.datetime.utcnow() - datetime.timedelta(days=args.days))
    seen = {}
    for q in args.queries:
        token = None
        for _ in range(args.pages):
            p = dict(part="snippet", q=q, type="video", order=args.order,
                     maxResults=50, publishedAfter=after,
                     regionCode=args.region, relevanceLanguage=args.lang)
            if token:
                p["pageToken"] = token
            d = call(key, "search", **p)
            for it in d.get("items", []):
                seen[it["id"]["videoId"]] = True
            token = d.get("nextPageToken")
            if not token:
                break
            time.sleep(0.2)
    vids = hydrate(key, list(seen.keys()))
    # 出力
    json.dump(vids, open(args.out, "w"), ensure_ascii=False, indent=1)
    byCh = collections.defaultdict(list)
    for v in vids:
        byCh[(v["ch"], v["chId"])].append(v)
    rank = sorted(byCh.items(), key=lambda kv: -sum(x["views"] for x in kv[1]))
    for (name, chId), vs in rank[:args.top]:
        vs.sort(key=lambda x: -x["views"])
        tot = sum(x["views"] for x in vs)
        print(f"## {name}  今月{len(vs)}本 計{tot:,}回  ({chId})")
        for x in vs[:3]:
            print(f"   {x['views']:>10,}  {x['pub']}  {x['dur']:<9} {x['title'][:70]}  https://youtu.be/{x['id']}")
    print(f"\n生データ: {args.out}  （{len(vids)}本）", file=sys.stderr)

def cmd_channel(key, args):
    d = call(key, "channels", part="snippet,statistics,contentDetails", id=args.channelId)
    if not d.get("items"):
        print("チャンネルが見つかりません", file=sys.stderr); return
    ch = d["items"][0]
    st = ch["statistics"]
    up = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    print(f"# {ch['snippet']['title']}  登録 {int(st.get('subscriberCount',0)):,} / 総再生 {int(st.get('viewCount',0)):,} / 動画 {st.get('videoCount')}")
    ids, token = [], None
    while len(ids) < args.max:
        p = dict(part="contentDetails", playlistId=up, maxResults=50)
        if token: p["pageToken"] = token
        pl = call(key, "playlistItems", **p)
        ids += [i["contentDetails"]["videoId"] for i in pl.get("items", [])]
        token = pl.get("nextPageToken")
        if not token: break
    vids = hydrate(key, ids[:args.max])
    vids.sort(key=lambda x: -x["views"])
    for x in vids:
        print(f"   {x['views']:>10,}  {x['pub']}  {x['dur']:<9} {x['title'][:70]}  https://youtu.be/{x['id']}")

def cmd_videos(key, args):
    for x in hydrate(key, args.ids):
        print(f"{x['views']:>10,}  いいね{x['likes']:>8,}  コメ{x['comments']:>6,}  {x['dur']:<9} {x['ch']} | {x['title']}")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--key")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("search"); s.add_argument("queries", nargs="+")
    s.add_argument("--days", type=int, default=30); s.add_argument("--order", default="viewCount")
    s.add_argument("--pages", type=int, default=1); s.add_argument("--top", type=int, default=15)
    s.add_argument("--region", default="JP"); s.add_argument("--lang", default="ja")
    s.add_argument("--out", default="tools/yt_api_result.json")

    c = sub.add_parser("channel"); c.add_argument("channelId"); c.add_argument("--max", type=int, default=20)
    v = sub.add_parser("videos"); v.add_argument("ids", nargs="+")

    args = ap.parse_args()
    key = load_key(args.key)
    if not key:
        sys.stderr.write("ローカルの鍵なし → youtube.googleapis.com のプロキシ注入(x-goog-api-key)で実行します。\n")
    {"search": cmd_search, "channel": cmd_channel, "videos": cmd_videos}[args.cmd](key, args)

if __name__ == "__main__":
    main()
