"""机会雷达配置 —— 全是可调的纯数据，没有逻辑。

改这里就能换方向：种子词、盯哪些社区、打分权重、每天烧多少 Serper 额度。
"""
import os

# --- Serper.dev ---
SERPER_API_KEY = os.environ.get("SERPER_API_KEY", "")  # 空字符串 → enrich 调用时才报错，不影响 import/测试
SERPER_ENDPOINT = "https://google.serper.dev/search"
SERPER_GL = "us"   # 目标国家：美国
SERPER_HL = "en"   # 目标语言：英文

# --- 候选词源 ---
# Google Trends 种子词：拉这些词的 rising related queries。
# 不绑定任何赛道 —— 用「工具形态词 + 宽领域词」扫全网可做的小需求。
# 哥飞的赚钱案例（睡眠/百分比计算器、纸张尺寸、纸牌游戏）没一个是 AI，所以别框死在 AI。
SEED_TERMS = [
    # 工具形态（任何领域的「可做」需求都长这样）
    "calculator", "converter", "generator", "checker", "tracker",
    "template", "editor", "planner", "maker", "online tool",
    # 宽领域 + 信息型需求（计算器/尺寸/假期/词典这类也吃）
    "how to", "free", "game", "download",
]
# Reddit 子版：选「大家主动求工具/分享好用网站」的地方，而不是某个赛道社区。
# r/SomebodyMakeThis、r/AppIdeas 直接是「谁来做个 X」= 纯·可做需求。
SUBREDDITS = [
    "SomebodyMakeThis", "AppIdeas", "InternetIsBeautiful",
    "webdev", "SideProject", "Entrepreneur", "software", "productivity",
]
# Hacker News（Algolia）搜索词：抓工具发布/自制作品，不限赛道。
HN_QUERIES = ["show hn", "i built", "i made", "calculator", "generator", "free tool"]

# --- 预算 ---
# 每个候选词富集要烧 2 个 Serper query（allintitle + SERP）。
# 免费档 ~2500/月，所以每天富集上限别太高。
DAILY_ENRICH_CAP = 40

# --- 打分权重 ---
# 结构：opportunity = 竞争质量 × 需求强度（乘法门槛）。
# 没搜索量时，需求必须是硬门槛——零需求的 n-gram 碎片再「无竞争」也该沉底。
COMPETITION_WEIGHTS = {   # 各自和为 1
    "allintitle": 0.6,    # 供应量越低越好
    "innerpage": 0.4,     # 第一页内页占比越高越好（未饱和）
}
DEMAND_WEIGHTS = {
    "trends": 0.7,        # Google Trends 动量（真实搜索，最硬）
    "social": 0.3,        # Reddit/HN 命中频次（话题热度，较软）
}
# 需求地板：避免有竞争优势的词被零需求完全清零（留一点底，仍大幅惩罚）。
DEMAND_FLOOR = 0.05
