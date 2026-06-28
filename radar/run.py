"""机会雷达主流程：采集 → 去重 → 预排序 → 限额富集 → 打分 → 输出机会榜。

用法：
  export SERPER_API_KEY=...
  python run.py            # 正常跑，富集上限取 config.DAILY_ENRICH_CAP
  python run.py --limit 10 # 试跑，只富集前 10 个（省额度）
"""
import os
import csv
import json
import math
import argparse
from datetime import datetime

import config
import sources
from enrich import enrich_one
from score import opportunity_score

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "out")
SEEN_PATH = os.path.join(HERE, "seen.json")

CSV_COLS = ["keyword", "sources", "trends_momentum", "reddit_hn_hits",
            "allintitle_count", "allintitle_exact", "serp_innerpage_ratio",
            "top3_domains", "kgr", "opportunity_score", "window_flag",
            "first_seen", "sample_titles"]


def load_seen():
    if os.path.exists(SEEN_PATH):
        with open(SEEN_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_seen(seen):
    with open(SEEN_PATH, "w", encoding="utf-8") as f:
        json.dump(seen, f, ensure_ascii=False, indent=2)


def demand_proxy(c):
    """富集前用它预排序，把 Serper 额度花在最有需求相的词上。"""
    return math.log10(c["trends_momentum"] + 1) + math.log10(c["reddit_hn_hits"] + 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None, help="本次富集上限（省额度试跑用）")
    args = ap.parse_args()

    today = datetime.now().strftime("%Y-%m-%d")
    seen = load_seen()

    candidates = sources.gather()
    if not candidates:
        print("[stop] 没采到任何候选词，检查网络/数据源。")
        return

    # 标 first_seen / window（今天首见 = 新鲜窗口）
    for c in candidates:
        c["first_seen"] = seen.get(c["keyword"], today)
        c["window_flag"] = "NEW" if c["first_seen"] == today else ""

    # 预排序 → 限额富集
    candidates.sort(key=demand_proxy, reverse=True)
    cap = config.DAILY_ENRICH_CAP if args.limit is None else min(args.limit, config.DAILY_ENRICH_CAP)
    to_enrich = candidates[:cap]
    dropped = len(candidates) - len(to_enrich)
    if dropped > 0:
        print(f"[info] 预算保护：富集前 {len(to_enrich)} 个，{dropped} 个本次未富集（非静默丢弃）。")

    rows = []
    for i, c in enumerate(to_enrich, 1):
        print(f"[{i}/{len(to_enrich)}] 富集 {c['keyword']!r} ...")
        e = enrich_one(c["keyword"])
        sig = {
            "allintitle_count": e["allintitle_count"],
            "innerpage_ratio": e["innerpage_ratio"],
            "trends_momentum": c["trends_momentum"],
            "reddit_hn_hits": c["reddit_hn_hits"],
        }
        rows.append({
            "keyword": c["keyword"],
            "sources": "+".join(c["sources"]),
            "trends_momentum": c["trends_momentum"],
            "reddit_hn_hits": c["reddit_hn_hits"],
            "allintitle_count": e["allintitle_count"],
            "allintitle_exact": e["allintitle_exact"],
            "serp_innerpage_ratio": e["innerpage_ratio"],
            "top3_domains": ", ".join(e["top3_domains"]),
            "kgr": "N/A",  # 无搜索量源，真 KGR 待接入
            "opportunity_score": opportunity_score(sig),
            "window_flag": c["window_flag"],
            "first_seen": c["first_seen"],
            "sample_titles": " | ".join(c["sample_titles"]),
        })
        seen.setdefault(c["keyword"], today)

    rows.sort(key=lambda r: r["opportunity_score"], reverse=True)

    # 输出 CSV + JSON
    os.makedirs(OUT_DIR, exist_ok=True)
    csv_path = os.path.join(OUT_DIR, f"radar_{today}.csv")
    json_path = os.path.join(OUT_DIR, f"radar_{today}.json")
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=CSV_COLS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in CSV_COLS})
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    save_seen(seen)

    # 终端摘要
    print(f"\n=== 机会榜 Top 10 / {today} ===")
    print(f"{'score':>5}  {'allintitle':>10}  {'inner':>5}  win  keyword")
    for r in rows[:10]:
        at = "?" if r["allintitle_count"] is None else r["allintitle_count"]
        ip = "?" if r["serp_innerpage_ratio"] is None else r["serp_innerpage_ratio"]
        print(f"{r['opportunity_score']:>5}  {str(at):>10}  {str(ip):>5}  "
              f"{r['window_flag']:>3}  {r['keyword']}")
    print(f"\n输出：{csv_path}")
    print(f"      {json_path}")


if __name__ == "__main__":
    main()
