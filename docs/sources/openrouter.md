# 源：openrouter

> TL;DR：非官方 frontend API，三个 rankings 端点；「日频」靠我们每日快照滚动 7 天数据累积。
> 何时读我：改 scripts/fetch/openrouter.py、面板 2a–2d 口径、或端点疑似改版时。
> 最后核对日期：2026-12-19（端点结构未变；重点模型名单 DeepSeek 换代为 1214 版，见「重点模型名单」）

## Endpoint（无公开承诺，UA 需带浏览器标识）

Base：`https://openrouter.ai/api/frontend/v1/rankings/`

- `model-rankings-chart` → `{data:{data:[{x:"周一日期", ys:{slug: tokens, Others}}]}}`，
  52 周历史，每周 top9 + Others（面板 2c 全网总量、长期趋势）。
- `models` → 每模型**滚动 7 天**合计（约 400+ 行）：`date`（该模型最近活跃日）、
  `model_permaslug / variant / total_prompt_tokens / total_completion_tokens / count / change`
  （面板 2b/2d；`change` 是周环比）。
- `apps` → `{data:{day:[...], week:[...]}}` Top Apps 按 tokens（附赠面板素材）。

发现过程：页面 RSC 无数据 → 从 `_next/static/chunks/*.js` grep `api/frontend` 得到端点族。
其余可用：`benchmarks / context-length / modality-chart / natural-language /
performance / programming-language / task-spend`（未入库，需要时再加）。

## 口径（页面 Methodology 必须写明）

- OpenRouter 只是聚合路由平台的**切片**，不含各 lab 直连 API 流量。
- **没有公开的每模型日频端点**。面板 2a 的「日频」曲线 = 我们每日快照 `models`
  的滚动 7 天值连成的序列（本质是 7 日滚动和，天然平滑）；历史从首次快照日累积。
- `models` 的 date 字段是「该模型最近活跃日」，同一响应里日期不齐——按 permaslug 用，
  别按 date 聚合全网总量（会漏）。全网总量用 weekly_chart 的 ys 求和。

## 重点模型名单（面板 2b，`sources.yml` → `openrouter.models_tracked`）

- 名单是 permaslug 白名单；每日快照本就含全部模型，换 slug 后曲线自动从该模型上线日
  回溯，不需要回补。颜色跟厂商走（build.py `VENDORS`），同厂商多条线靠线型区分；名单前 5 个
  进入「变化雷达」。图用对数轴（T 级与百 B 级模型同图）。
- 换代判据：同厂商出了新旗舰且旧款滚动 7 天用量已被反超并持续下滑；平台用量第一的
  模型即使非「frontier lab」也收（读者看图第一反应是「榜一在哪」）。
- 维护记录：2026-07-12 初版 7 个；2026-09-05 换代为 9 个（fable-5.1 / opus-5 / sonnet-5 /
  gpt-5.6-luna / gemini-3.7-flash / deepseek-v4-flash-0731 / grok-4.6 / kimi-k3 /
  glm-5.3-flash）；2026-11-22 换代为 10 个（opus-5.5 / gpt-6-luna / sonnet-5.5 / fable-5.2 /
  gemini-4-carbon / gpt-6.1-sol / deepseek-v4.1-flash-1017 / grok-4.7 / kimi-k3.1-pro /
  glm-5.3-flash），旧名单见 git 历史；2026-12-01 加入 gemini-4-neon（11-28 起反超持续下滑的 gemini-4-carbon，12-01 为其 3.6 倍），
  carbon 暂留以观察 12-01 涨价后的走势，确认不再回升后移除。2026-12-07：gpt-6.1-sol 换为 gpt-6.2-sol
  （12-05 反超，12-07 为 2.49T vs 1.91T，旧款连续两天下滑）；移除 gemini-4-carbon（12-01 起 0.97T→0.71T 未回升）。2026-12-19：deepseek-v4.1-flash-1017
  换为 1214（12-19 反超，85.2T vs 66.7T，旧款连降四天）。

## 坑

- 端点随时可能改结构/加反爬（kind: unofficial-api）。validate 卡：≥40 周、
  models ≥100 行、周总量 >0。失败时坏数据不入库。
- `:free` 变体是独立行；对比面板按 permaslug 前缀聚合时注意去重 variant。
- 若 404/结构变化：重走发现流程（下载 rankings 页 chunks grep 端点），改版记 ADR。

## 样本

`docs/sources/samples/openrouter.payload.json`。
