"""用 Serper.dev 富集候选词：allintitle 供应量 + SERP 第一页内页占比。

每个候选烧 2 个 query。失败返回 None 字段，不抛断流程。
"""
import os
import json
from urllib.parse import urlparse

import requests

import config

_DEBUG = bool(os.environ.get("RADAR_DEBUG"))
_dumped = False  # 只 dump 一次原始响应，用来确认字段


def is_inner_page(url):
    """内页判定：path 不是空/根。哥飞：第一页内页越多 = 竞争未饱和。"""
    try:
        path = urlparse(url).path
    except Exception:
        return False
    return path not in ("", "/")


def domain_of(url):
    try:
        return urlparse(url).netloc.lower().lstrip("www.")
    except Exception:
        return ""


def _serper(query):
    if not config.SERPER_API_KEY:
        raise RuntimeError("缺 SERPER_API_KEY，先 export SERPER_API_KEY=...")
    resp = requests.post(
        config.SERPER_ENDPOINT,
        headers={"X-API-KEY": config.SERPER_API_KEY, "Content-Type": "application/json"},
        data=json.dumps({"q": query, "gl": config.SERPER_GL, "hl": config.SERPER_HL}),
        timeout=20,
    )
    resp.raise_for_status()
    return resp.json()


def _parse_total(data):
    """Serper 把总结果数放在 searchInformation.totalResults（字符串，可能带逗号）。
    缺失则降级为返回 organic 数（不精确）。"""
    info = data.get("searchInformation") or {}
    raw = info.get("totalResults")
    if raw is not None:
        try:
            return int(str(raw).replace(",", "")), True
        except ValueError:
            pass
    return len(data.get("organic") or []), False  # 降级：不精确


def enrich_one(keyword):
    """返回 {allintitle_count, allintitle_exact, innerpage_ratio, top3_domains}。
    任一步失败，对应字段为 None。"""
    global _dumped
    out = {"allintitle_count": None, "allintitle_exact": None,
           "innerpage_ratio": None, "top3_domains": []}

    # 1) allintitle 供应量
    try:
        data = _serper(f'allintitle:"{keyword}"')
        if _DEBUG and not _dumped:
            print("[debug] allintitle 原始响应 keys:", list(data.keys()))
            print("[debug] searchInformation:", data.get("searchInformation"))
            _dumped = True
        out["allintitle_count"], out["allintitle_exact"] = _parse_total(data)
    except Exception as e:
        print(f"[warn] allintitle 失败 {keyword!r}: {e}")

    # 2) SERP 第一页：内页占比 + top3 域名
    try:
        data = _serper(keyword)
        organic = (data.get("organic") or [])[:10]
        if organic:
            links = [o.get("link", "") for o in organic]
            out["innerpage_ratio"] = round(sum(is_inner_page(u) for u in links) / len(links), 2)
            seen, top = set(), []
            for u in links:
                d = domain_of(u)
                if d and d not in seen:
                    seen.add(d); top.append(d)
                if len(top) == 3:
                    break
            out["top3_domains"] = top
    except Exception as e:
        print(f"[warn] SERP 失败 {keyword!r}: {e}")

    return out
