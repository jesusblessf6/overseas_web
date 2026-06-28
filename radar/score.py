"""机会打分 —— 纯函数，无 IO，可单测。

没有搜索量（Serper 不给），所以这不是真 KGR。结构：
    opportunity = 竞争质量 × 需求强度
  - 竞争质量：低 allintitle ↑ + 高内页占比 ↑
  - 需求强度：Trends 动量 ↑ + Reddit/HN 命中 ↑（乘法门槛）
为什么需求用乘法而不是加分：没搜索量时 allintitle=0 是歧义的——可能蓝海，也可能
「根本没人搜」。把需求做成门槛，零需求的 n-gram 碎片就算无竞争也沉底；而「新词+有热度」
（如 glm 5.2 free api）浮上来。真 KGR 接入搜索量源后在这里替换需求项即可，结构不变。
"""
import math
from config import COMPETITION_WEIGHTS, DEMAND_WEIGHTS, DEMAND_FLOOR

# 归一化常数：把长尾计数压到 0..1。改这里调灵敏度。
_LOG_ALLINTITLE_FULL = 6.0   # allintitle 1e6 → 竞争分 0
_LOG_TRENDS_FULL = 4.0       # 动量 1e4 → 满分
_LOG_SOCIAL_FULL = 1.7       # 命中 ~50 次 → 满分


def _log_norm(x, full):
    """log10(x+1)/full，截到 [0,1]。"""
    return min(math.log10(max(x, 0) + 1) / full, 1.0)


def competition_score(sig):
    """0..1：越高越「无竞争/未饱和」。allintitle 为 None（查询失败）按中性 0.5。"""
    count = sig.get("allintitle_count")
    allintitle_norm = 0.5 if count is None else (1.0 - _log_norm(count, _LOG_ALLINTITLE_FULL))
    inner = sig.get("innerpage_ratio") or 0.0
    return (COMPETITION_WEIGHTS["allintitle"] * allintitle_norm
            + COMPETITION_WEIGHTS["innerpage"] * inner)


def demand_score(sig):
    """0..1：越高越「真有人要」。带地板，避免完全清零。"""
    trends_norm = _log_norm(sig.get("trends_momentum") or 0, _LOG_TRENDS_FULL)
    social_norm = _log_norm(sig.get("reddit_hn_hits") or 0, _LOG_SOCIAL_FULL)
    raw = DEMAND_WEIGHTS["trends"] * trends_norm + DEMAND_WEIGHTS["social"] * social_norm
    return max(raw, DEMAND_FLOOR)


def opportunity_score(sig):
    """sig 含 allintitle_count / innerpage_ratio / trends_momentum / reddit_hn_hits。
    返回 0..100 = 竞争质量 × 需求强度 × 100。"""
    return round(100 * competition_score(sig) * demand_score(sig), 1)
