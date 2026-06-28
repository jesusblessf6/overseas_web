"""可跑自检（plain assert，无框架）：python test_score.py
锁住打分行为 + URL 内页分类，逻辑坏了立刻 fail。"""
from score import opportunity_score, demand_score, competition_score
from enrich import is_inner_page, domain_of

# 有需求的基线（trends 动量 + 社媒命中都正）
HAS_DEMAND = dict(trends_momentum=500, reddit_hn_hits=10)


def test_allintitle_monotonic():
    """需求固定时，allintitle 越低 → 分越高。"""
    low = opportunity_score({**HAS_DEMAND, "allintitle_count": 10, "innerpage_ratio": 0.8})
    high = opportunity_score({**HAS_DEMAND, "allintitle_count": 200000, "innerpage_ratio": 0.8})
    assert low > high, f"低 allintitle 应得高分: {low} vs {high}"


def test_innerpage_helps():
    """需求固定时，内页占比越高 → 分越高。"""
    base = {**HAS_DEMAND, "allintitle_count": 500}
    more = opportunity_score({**base, "innerpage_ratio": 0.9})
    less = opportunity_score({**base, "innerpage_ratio": 0.1})
    assert more > less, f"内页多应得高分: {more} vs {less}"


def test_demand_is_a_gate():
    """核心修复：零需求 + 完美竞争，必须远低于 有需求 + 完美竞争。
    否则零需求的 n-gram 碎片会霸榜（修复前的 bug）。"""
    perfect_comp = dict(allintitle_count=0, innerpage_ratio=1.0)
    no_demand = opportunity_score({**perfect_comp, "trends_momentum": 0, "reddit_hn_hits": 0})
    with_demand = opportunity_score({**perfect_comp, **HAS_DEMAND})
    assert with_demand > no_demand * 3, f"需求应是硬门槛: 有={with_demand} 无={no_demand}"


def test_junk_fragment_craters():
    """你实跑里的真碎片 'router for hybrid'：allintitle=0 内页1.0 但 trends=0、社媒寥寥。
    修复后必须沉到低分区（<25），不再冲榜首。"""
    s = opportunity_score(dict(allintitle_count=0, innerpage_ratio=1.0,
                               trends_momentum=0, reddit_hn_hits=2))
    assert s < 25, f"零需求碎片应沉底，实际={s}"


def test_new_word_with_buzz_survives():
    """'glm 5.2 free api' 这类：allintitle=0（新词）但有 trends 动量 → 应留在高分区。"""
    s = opportunity_score(dict(allintitle_count=0, innerpage_ratio=1.0,
                               trends_momentum=3000, reddit_hn_hits=3))
    assert s > 50, f"有热度的新词应浮上来，实际={s}"


def test_none_allintitle_neutral():
    """allintitle 查询失败(None) 不报错，按中性处理，仍在 0..100。"""
    s = opportunity_score(dict(allintitle_count=None, innerpage_ratio=0.5,
                               trends_momentum=100, reddit_hn_hits=5))
    assert 0 <= s <= 100


def test_inner_page_classification():
    assert is_inner_page("https://example.com/foo/bar") is True
    assert is_inner_page("https://example.com/sizes/youtube") is True
    assert is_inner_page("https://example.com/") is False
    assert is_inner_page("https://example.com") is False


def test_domain_of():
    assert domain_of("https://www.example.com/x") == "example.com"
    assert domain_of("https://sub.example.com/") == "sub.example.com"


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"ok  {name}")
    print("\n全部通过。")
