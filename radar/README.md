# 机会雷达 radar v0

每天自动产出一张「机会榜」：从 Google Trends + Reddit + HN 找候选词，用 Serper 查竞争度，
打分排序。**人只做最终判断和上线决策。** 三段式流水线（雷达→脚手架→FleeceAI）的第 1 步。

详见上层 `哥飞方法论精华.md`、`需求发现方法论.md`，以及计划文件。

## 跑起来

```bash
pip install -r requirements.txt
export SERPER_API_KEY=你的key        # 注册 https://serper.dev 免费拿，~2500 次/月

python run.py --limit 10             # 试跑：只富集前 10 个，省额度
python run.py                        # 正常：富集上限 = config.DAILY_ENRICH_CAP
python test_score.py                 # 自检
```

输出在 `out/radar_YYYY-MM-DD.csv`（和同名 .json）。终端打印 Top 10。

## 榜单字段

| 列 | 含义 |
|---|---|
| `opportunity_score` | 0-100 综合分（越高越值得看）|
| `allintitle_count` | 竞争供应量，**越低越好**（哥飞「网页供应量」信号）|
| `serp_innerpage_ratio` | 第一页内页占比，**越高越好**（越高=竞争未饱和）|
| `trends_momentum` / `reddit_hn_hits` | 需求/热度代理 |
| `window_flag` | `NEW` = 今天首次出现（新鲜窗口，快人一步）|
| `kgr` | `N/A` —— Serper 不给搜索量，真 KGR 待接入搜索量源 |
| `top3_domains` | 第一页前 3 个域名，扫一眼对手是谁 |

> ⚠️ **这不是真 KGR。** 打分 = **竞争质量 × 需求强度**（乘法门槛）：
> 竞争质量(低 allintitle + 高内页占比) × 需求强度(Trends 动量 + 社媒命中)。
> 需求做成硬门槛，是因为没搜索量时 allintitle=0 歧义——可能蓝海，也可能「根本没人搜」；
> 乘法让零需求的 n-gram 碎片沉底，「新词+有热度」浮上来。
> 接入搜索量源（如 DataForSEO / Keywords Everywhere）后，在 `score.py` 把需求项换成真 KGR，结构不变。

## 调方向

全在 `config.py`：种子词 `SEED_TERMS`、社区 `SUBREDDITS`/`HN_QUERIES`、
打分权重 `WEIGHTS`、每日富集上限 `DAILY_ENRICH_CAP`。

## 每天自动跑（可选，自己装）

```cron
0 9 * * *  cd /Users/wing/mySpace/overseas_web/radar && SERPER_API_KEY=xxx /opt/anaconda3/bin/python run.py >> out/cron.log 2>&1
```

## 已知降级
- **pytrends** 非官方易 429：失败自动跳过，靠 Reddit/HN 仍出榜。
- **Reddit** 未认证限流：每天一跑足够；被限则只用 HN+Trends。
- **Reddit/HN 提词**用朴素 n-gram，较粗，靠 `sources` 列标注 + 人复核。
