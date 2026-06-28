"""候选词采集：Google Trends + Reddit + Hacker News，合并去重。

每个源 best-effort：失败只 warn 不中断，雷达靠剩下的源照样出榜。
Trends 给的是干净 query；Reddit/HN 给的是标题 → 朴素 n-gram 提词（v0 粗糙，靠人复核）。
"""
import re
import time
from collections import defaultdict

import requests

import config

_TRENDS_SLEEP = 2.0  # 每个种子之间歇一下，降 429 概率（pytrends 易限流，治标）

# 浏览器 UA：reddit 对非浏览器 UA 容易 403（部分 IP 还会整段封，此时自动降级到 HN+Trends）
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

# 停用词：太常见、单独成词没意义，n-gram 时过滤掉边界
_STOP = set("""a an the of for to in on at and or but with without your you my our
this that these those is are was were be been being it its as by from into about
how what why when where which who new free best top vs using use used make made get
i we they he she him her them ai app via just like can will should how-to show hn""".split())

_WORD = re.compile(r"[a-z0-9][a-z0-9'+-]*")


def _ngrams(title, n_range=(2, 3)):
    """从标题抽 2-3 词 n-gram，掐掉以停用词开头/结尾的。返回干净短语列表。"""
    toks = _WORD.findall(title.lower())
    grams = []
    for n in range(n_range[0], n_range[1] + 1):
        for i in range(len(toks) - n + 1):
            g = toks[i:i + n]
            if g[0] in _STOP or g[-1] in _STOP:
                continue
            if all(t in _STOP for t in g):
                continue
            grams.append(" ".join(g))
    return grams


def trends_candidates():
    """Google Trends rising related queries。返回 {keyword: momentum}。"""
    out = {}
    try:
        from pytrends.request import TrendReq
        pt = TrendReq(hl="en-US", tz=0)
        for i, seed in enumerate(config.SEED_TERMS):
            if i:
                time.sleep(_TRENDS_SLEEP)
            for attempt in range(2):  # 429 时退避重试一次
                try:
                    pt.build_payload([seed], timeframe="now 7-d")
                    rq = pt.related_queries().get(seed) or {}
                    rising = rq.get("rising")
                    if rising is not None:
                        for _, row in rising.iterrows():
                            kw = str(row["query"]).strip().lower()
                            val = float(row["value"])  # rising value（Breakout 会是很大的数）
                            out[kw] = max(out.get(kw, 0), val)
                    break
                except Exception as e:
                    if attempt == 0 and "429" in str(e):
                        time.sleep(5); continue
                    print(f"[warn] trends 种子 {seed!r} 失败: {e}")
                    break
    except Exception as e:
        print(f"[warn] trends 整体不可用（pytrends 易坏，已跳过）: {e}")
    return out


def reddit_candidates():
    """各 subreddit 的 hot 帖标题 → n-gram。返回 {keyword: {hits, titles}}。"""
    agg = defaultdict(lambda: {"hits": 0, "titles": []})
    for sub in config.SUBREDDITS:
        try:
            r = requests.get(
                f"https://www.reddit.com/r/{sub}/hot.json?limit=25",
                headers={"User-Agent": UA}, timeout=20,
            )
            r.raise_for_status()
            for child in r.json().get("data", {}).get("children", []):
                title = child.get("data", {}).get("title", "")
                for g in set(_ngrams(title)):
                    agg[g]["hits"] += 1
                    if title not in agg[g]["titles"]:
                        agg[g]["titles"].append(title)
        except Exception as e:
            print(f"[warn] reddit r/{sub} 失败: {e}")
    return agg


def hn_candidates():
    """Hacker News（Algolia，无 key）近 7 天 story 标题 → n-gram。返回 {keyword: {hits, titles}}。"""
    agg = defaultdict(lambda: {"hits": 0, "titles": []})
    for q in config.HN_QUERIES:
        try:
            r = requests.get(
                "http://hn.algolia.com/api/v1/search_by_date",
                params={"query": q, "tags": "story", "hitsPerPage": 30},
                headers={"User-Agent": UA}, timeout=20,
            )
            r.raise_for_status()
            for hit in r.json().get("hits", []):
                title = hit.get("title") or ""
                for g in set(_ngrams(title)):
                    agg[g]["hits"] += 1
                    if title not in agg[g]["titles"]:
                        agg[g]["titles"].append(title)
        except Exception as e:
            print(f"[warn] HN 查询 {q!r} 失败: {e}")
    return agg


def gather():
    """合并三源 → 候选列表。每条：
    {keyword, sources:[...], trends_momentum, reddit_hn_hits, sample_titles:[...]}"""
    trends = trends_candidates()
    reddit = reddit_candidates()
    hn = hn_candidates()

    keys = set(trends) | set(reddit) | set(hn)
    candidates = []
    for kw in keys:
        sources, titles = [], []
        if kw in trends:
            sources.append("trends")
        r_hits = reddit.get(kw, {}).get("hits", 0)
        h_hits = hn.get(kw, {}).get("hits", 0)
        if r_hits:
            sources.append("reddit"); titles += reddit[kw]["titles"]
        if h_hits:
            sources.append("hn"); titles += hn[kw]["titles"]
        candidates.append({
            "keyword": kw,
            "sources": sources,
            "trends_momentum": trends.get(kw, 0),
            "reddit_hn_hits": r_hits + h_hits,
            "sample_titles": titles[:3],
        })
    print(f"[info] 采集到候选 {len(candidates)} 个 "
          f"(trends={len(trends)}, reddit={len(reddit)}, hn={len(hn)})")
    return candidates
