# 大模型发布和 Bench 跟进：维护说明书

给以后维护这份报告的 Claude 看。先读完这一页再动手。**每日任务从第 14 节开始做。**

## 0. 仓库是唯一正式版本

- 正式版本在 GitHub 仓库 `CharlesLiuyx/Token-Economy-Tracker` 的 `reports/llm-release-bench/`（2026-11-22 从 Info 库 `04 行业与宏观数据/大模型发布跟进和算力/` 迁来）。**只在仓库里改**，改完 commit。
- 备份靠 git 历史，不再存 `backup/`。要看旧版：`git log -- "reports/llm-release-bench/<报告文件名>"`，`git show <commit>:"reports/llm-release-bench/<报告文件名>" > /tmp/old.html`。
- 用户电脑上还有一份只读副本（见第 11 节），不在那里改。
- 本目录的脚本不碰仓库主体（`scripts/`、`data/`、`site/`）。反过来只有两处：`make build` 把报告复制进 `site/`（第 10b 节），`make test` 里的 `tests/test_bench_watch.py` 检查 `watch/` 和分数口径。

## 1. 文件在哪

以本目录 `reports/llm-release-bench/` 为根。所有脚本只用「相对脚本所在目录」的路径，报告文件和构建脚本在同一层。

| 路径 | 是什么 |
|---|---|
| `大模型发布和 Bench 跟进：前沿 Gemini Claude ChatGPT 大厂 Grok Muse 开源 DeepSeek Kimi GLM.html` | 正式报告（单文件，中英双语） |
| `data/models.json` | 模型、Bench 列、分数、价格、许可证、参数、发布日、时间轴节点、表 2-1 列配置、表 2-2、图 3-x 配置、快照日期、大厂与开源来源（`sources_ch3`） |
| `data/bench_info.json` | 表 1-1 每个 Bench 列的表头卡片：官方链接、题数、测什么、高分说明、例题（第 6.1 节） |
| `data/vendors.json` | 厂商表：顺序、颜色、泳道顺序、主分组 `group` 与筛选标签 `tags`（groups：前沿 / 大厂 / 开源；一家可多个标签，Google＝前沿＋大厂，Amazon、Nvidia、Alibaba＝大厂＋开源） |
| `i18n/static.json` | 不属于上面两个文件的全部固定文字：顶栏控件、目录头、各章标题、第 3 章（怎么读）、附录手写来源、图 1-1 图注图例、术语表 TERMS、页面 JS 的界面字 |
| `research/` | 加模型前的调研底稿（每份 JSON 带分数、价格、出处与 caveats）、官方品牌色调研 `2026-11-22-brand-colors.json` 和改章裁定 `decisions-ch3.md`。构建不读它；第 3 章数据由 `qa/oneoff/ch3_import.py` 从这里一次性导入 |
| `bilingual.py` | 两个构建脚本共用：双语输出规则、图 2-1 横轴推导 |
| `build_tables.py` | 读 data/ 和 i18n/，重写报告里 `<!--data:…-->` 标记之间的内容 |
| `compute/` | 算力到卡模型（`model.py` → `model.json` → `build.py`），管 `<!--compute:…-->`。口径说明 `compute/decisions.md` |
| `compute/web/` | Epoch AI 公开数据（两份 CSV）与由它生成的 `findings.json`，见第 1.1 节 |
| `qa/` | 双语检查、中文等价检查、第 2 章一致性检查（合并后只适用于不改数据的改动，见第 3 节）、浏览器检查、换快照日演练、加模型 / 加厂商演练、配色校验 |
| `qa/oneoff/` | 一次性脚本留档（2026-11-22 数据化、双语迁移、第 3 章导入 `ch3_import.py`、改章骨架 `ch34_skeleton.py`），不要再跑 |
| `watch/` | 每日流程用的三个脚本（第 14 节）：`releases.py` 扫官方来源找新模型，`evidence.py` 把文章、截图、PDF 模型卡存下来读，`scores.py` 同步 AA 与 Vals 分数 |
| `data/watch.json` | `watch/` 的配置：每家的官方来源、别名、不收的名字和原因、AA / Vals 名字对应、AA 指数版本 |
| `requirements.txt` | 可选脚本的依赖（构建本身只用标准库） |

### 1.1 不进仓库的东西（公开仓库）

本目录 `.gitignore` 写明了：`compute/local/`（SemiAnalysis 等付费研报的原始摘录 `findings.json` 和截图 `_imgs/`，只留在维护者本机）、所有 `*.png` 截图、`qa/` 下的检查产物、`backup/`。
构建不需要 `compute/local/`：`compute/model.py` 只用它自己里面写的数字（＝`compute/decisions.md` 已裁定的数），`compute/web/` 的 Epoch CSV 只用于自检核对。2026-11-22 已实测：没有 `compute/local/` 时 `model.py` 生成的 `model.json` 去掉英文后与迁移前逐字节一致。

`compute/web/epoch_ai_chip_sales_*.csv` 来自 Epoch AI 的 AI Chip Sales 数据集（<https://epoch.ai/data/ai-chip-sales>，2026-11-19 版），按 **CC BY 4.0** 协议提交，署名 Epoch AI；报告附录来源里也列了它。`compute/web/findings.json` 是 `build_findings.py` 从这两份 CSV 和公开网页整理的，不含付费内容。

## 2. 两套构建，各管各的标记

- `build_tables.py` 只改 `<!--data:NAME:start-->…<!--data:NAME:end-->`（JS 里写成 `/*<!--…-->*/`）：
  - 数据块：`vcss`（新厂商配色）、`c34css`（表 2-1 组标题标签、图 2-1 泳道小字、标签筛选器样式与筛选规则、分组图例、散点）、`topbar`、`h1`、`meta`、
    第 2 章 `t21hints`、`t21`（全部模型）、`f21hl`（图 2-1 的 `<div class="hl">`，带横轴起点和天数）、`f21lanes`（全部厂商泳道）、`f21axis`、`t22hints`、`t22`；
    第 3 章 `f41`…`f45`；附录 `appendix`、`src3`（大厂与开源来源）；
    页面脚本 `c34js`（JS 里写成 `/*<!--data:c34js:…-->*/`：散点标签避让 fitScatter，接在 relayout 后面；标签筛选）。
  - 固定文字块（来自 `i18n/static.json`，名字带 `s-` 前缀）：`s-chrome`（顶栏按钮、语言切换、更多菜单、目录头）、`s-hd-*`（各章标题：h2、h4、h5、h6、h21/h22、h41–h45）、`s-ch5`、`s-src`、`s-f21cap` / `s-f21leg1` / `s-f21leg2`（图 1-1 图注与图例）、`s-css`（随语言变的 CSS 文字）、`s-terms`（TERMS / ALIAS / ALIAS_EN）、`s-ui`（I18N 界面字）。
  - 章节（2026-12-12 起，用户要求去掉「结论」章、首屏直接是表格，可见编号整体前移一位）：1 模型：前沿 · 大厂 · 开源（1.1 表 1-1 全部模型 / 图 1-1 全部厂商泳道 + 算力、1.2 表 1-2、1.3 算力，图 1-2 / 1-3、表 1-3）｜2 全部模型对比（2.1 AA、2.2 Vals、2.3 TB 4.1 Vals（bench key 仍叫 `tb4_vals`）、2.4 价格与得分散点、2.5 厂商自报六项，图 2-1…2-5）｜3 怎么读这些数｜附录 来源。**本文其余处、代码注释、qa 脚本名（`ch2_equiv.py`）里的「第 2 章 / 表 2-1 / 图 3-x」是旧编号**：旧第 2 章＝现第 1 章，旧第 3 章＝现第 2 章，旧第 4 章＝现第 3 章（表、图、小节号同样减一）。
  - 首屏（2026-12-12 起）：正文 `h1` 只给读屏（标题与快照日已在顶栏），首屏只有一行 `meta`＝模型计数，不再有 `meta_prefix`。全局不写重复信息：图注不重复小节标题，表 1-1 模型名后不挂开源 / 闭源标签（「开放权重」列已写明；第 2 章图里仍挂）。
  - **HTML id 沿用旧名**：第 3 章是 `section#s4`（标题 `h4`、`h41`…`h45`，图 `f41`…`f45`），第 4 章是 `section#s5`（`h5`、`s-ch5`）。只改了可见编号（`static.json` 的 `templates.hd-h4/hd-h5` 与 `strings.hd_h4x`），免得 compute 与 qa 的选择器跟着变。
  - 标签筛选器（表 2-1 模型列表头右上角，由 `t21()` 输出）：见第 13.1 节。
- `compute/build.py` 只改 `<!--compute:…-->`：图 2-1 顶部刻度、三条算力泳道、图 2-1 的算力图例和「怎么读」、2.3 节（含图 2-2 / 2-3、表 2-3）、算力来源、算力术语、相关 JS（其中时间轴指示线 / 磁吸和底部快照标签避让 fitSnap 对页面里所有 `.hl` 生效）。
- 标记之外剩下的是页面骨架：`<head>` 里的 CSS 和 `<script>` 主体（目录、提示框、吸顶表头、语言切换等交互代码）。这些是代码不是文字，改它们直接改 HTML，改完同样跑第 3 节。**任何面向读者的文字都不要直接写进 HTML**，写进数据文件，否则下次构建不会出英文。

## 3. 每次改完必须跑的命令

在仓库根目录：

```bash
cd reports/llm-release-bench
R="大模型发布和 Bench 跟进：前沿 Gemini Claude ChatGPT 大厂 Grok Muse 开源 DeepSeek Kimi GLM.html"
git show HEAD:"reports/llm-release-bench/$R" > /tmp/prev.html   # 1 改前版本（备份就是 git）
python3 build_tables.py                                         # 2 数据 → 表 / 图（看「提示：」行）
python3 compute/build.py                                        # 3 算力块（没改算力数据时输出 unchanged）
python3 build_tables.py && python3 compute/build.py             # 4 再跑一遍，两个都必须输出 unchanged（幂等）
python3 qa/i18n_check.py                                        # 5 双语检查（静态，标准库），必须「通过」
python3 qa/diff_check.py /tmp/prev.html "$R"                    # 6 列出这次改动，逐条确认都是你想改的
python3 qa/ch2_equiv.py /tmp/prev.html "$R"                     # 7 只改第 3、4 章或附录的样式 / 文字、没动数据时：第 2 章除章名外必须逐字节一致（颜色值默认忽略，--strict-color 连颜色也比；加 --browser 再比运行后的 DOM 与可见文本）。改了模型数据时第 2 章必然变，跳过这一步
```

然后做浏览器检查（需要 playwright + Chromium；云端容器一般有 `/usr/bin/google-chrome`）：

```bash
python3 qa/i18n_check.py --browser --chrome /usr/bin/google-chrome        # 英文模式全页无汉字、提示框与术语逐个核对
python3 qa/browser_check.py "$R" /tmp/qa-shots /usr/bin/google-chrome     # 3 宽 × 深浅 × 中英，断言 + 截图（含表 2-1 吸顶克隆、图 2-1 节点、图 3-4 散点标签、顶栏筛选只开「开源」）
python3 qa/ch2_equiv.py /tmp/prev.html "$R" --browser --chrome /usr/bin/google-chrome   # 同上第 7 步的条件：第 2 章运行后 DOM 与可见文本（中英 × 1440 / 800）
python3 qa/contrast_check.py "$R" /usr/bin/google-chrome                 # 色条上的文字对比度：深浅 × 中英，所有压在色条上的文字 ≥ 4.5:1
python3 qa/rehearsal.py                                                  # 加 Bench / 加大厂模型 / 加新厂商演练（副本，结果 qa/rehearsal/result.json）
python3 compute/qa_browser.py "$R" /tmp/qa-c /usr/bin/google-chrome --lang zh   # 算力图：布局、磁吸、吸顶、数值
python3 compute/qa_browser.py "$R" /tmp/qa-c /usr/bin/google-chrome --lang en
```

要求：全部「通过 / OK」，并亲眼看 `/tmp/qa-shots` 里中英各一张 `f21`、`t21`、`flt`、`f44` 截图。截图不要提交（`.gitignore` 已排除 png）。
改了厂商颜色时，还要跑 `python3 qa/palette_check.py <Skill dataviz 的 scripts 目录>`，结果写进 `qa/palette_report.txt`（要提交）。配色规则见第 13.5 节（官方品牌色优先）。

`build_tables.py --check` 只校验不写盘；`--data 目录` 可以指向一份副本数据（演练用）。`compute/build.py` 也接受 `--data 目录`（它从 `models.json` 读快照日）。

## 4. 数据字段

所有面向读者的文字都是 `{"zh": "…", "en": "…"}`，两个都要填（第 9 节）。数字、日期、价格、品牌名、模型名是普通值。

### models.json

| 字段 | 说明 |
|---|---|
| `meta.snapshot` | 快照日期 `YYYY-MM-DD`。顶栏、首屏、图 3-x 来源提示、附录「核对方式」、**图 2-1 的整个横轴**（第 7 节）都从这里来 |
| `meta.title` / `appendix_hints` | 报告标题（h1、顶栏、`<title>` 同源）、附录提示（`{snapshot}` 会被替换） |
| `layout.t21` / `layout.t22` | 列宽（em），中英共用一套。t21：`model`、各基本列、`bench`（Bench 列默认宽），也可按 bench key 单独设（现在 `progb`、`swem`）。原值是浏览器实测的；新列沿用同组宽度。脚本按中英两种文字估算放不下时会打印提示，这时调大这里的值或把英文写短 |
| `t21` | 表 2-1（全部模型）的列配置，见第 13.2 节：`toc`、`c0`、`groups[]`（`key`＝basic / indep / general / ext / airnd / cyber / life / safety / lic、`label`、`short`（「怎么读」提示里用）、`tip`、**`cols`**）、`basic`（release / price_in / price_out / license / params 的表头文字与提示，`{max}`＝公开模型最高价）、`hints`（占位 `{n_models}` `{n_bench}` `{n_groups_zh}`（中文「四」/ 英文 four，取自 `ui.groups_zh_digits`）`{group_names}` `{price_in_max}` `{price_out_max}`） |
| `benches[]` | 每个 Bench 一列；表 2-1 的列序由 `t21.groups[].cols` 决定，每个 bench 都必须被某组点名。`key`、`label`、`name`、`unit`（`%`、` 个` / ` hijacks`、空）、`group`、`direction`（`higher` / `lower`）、`bar`（`auto` / `zero` / `minmax`，见 build_tables.py 开头）、`desc`（本列口径：谁测的、收哪个版本 / 子集、能不能横向比、可信度；显示在表头卡片的「本列口径」。名字、单位、测什么由卡片别处写，不要在这里重复） |
| `models[]` | 每个模型一行。`id`、`name`、`short`、`vendor`、`status`（`public` / `restricted` / `internal`）、`tag`（`text`、`tip`）、`release`、`release_star` + `release_tip`、`trained`（`label`、`tip`、`end`）、`price`（`in`、`out`、可选 `in_next` / `out_next`、`tip`）、`scores`、`blank` |
| `models[].scores.<bench>` | `d` 显示文本（照来源写）、`v` 数值、`note`（格子提示里「名次」之后的全部文字：出处＋测试条件＋可信度〔高/中/低〕）、`src`、`cf`（可信度 高 / 中 / 低） |
| `models[].open_weights` | **新模型必须填**（内部代号模型不填）：true＝开源（开放权重），false＝闭源。决定模型名后的「开源 / 闭源」小标签（表 2-1、图 3-1…3-5）、图 3-4 的空心 / 实心说明和悬停文字。缺了构建会提示并按闭源处理，`qa/rehearsal.py` 断言演练模型都填了。时间轴节点（`timeline_events[].open_weights`）和表 2-2 列（`t22.columns[].open_weights`）放不下标签，只在悬停末尾补一句 |
| `models[]` 大厂与开源另有 | `license`（`{d, tip}`，d＝MIT / Modified MIT / 自定义 / 否，tip 写许可证要点；前沿三家不写，表里自动显示「否」，参数显示「—」）、`params`（`{d, tip}`，d＝「总 / 激活」，tip 写出处与可信度）、`row_tip`（模型名悬停：一句简介＋没填进表的分数和原因）、`blank.price_in/price_out`（没有 API 价时的说明） |
| `models[].blank.<bench>` | 没有分数但要写说明的格子：`d`（如「同上」/ ditto、「—」）、`tip` |
| `timeline_events[]` | 图 2-1 模型泳道的节点：`lane`、`date`、可选 `end`、`hollow`、`label`、`tag`、`tip`（脚本自动在前面加「YYYY-MM-DD：」/「YYYY-MM-DD: 」，区间节点不加） |
| `t22` | 表 2-2：`columns[]`、`sections[].rows[]`、`hints`（占位 `{n_rows}` `{n_cmp}` `{n_cmp_scores}`） |
| `figures.f41/f42/f43` | 图 3-1 / 3-2 / 3-3：`bench`、`mark`（bar / dot）、`xcol`（price / cost）、`axis`、`head`、`caption`、`source_tip`（占位 `{snapshot}` `{min}` `{max}`）、`toc` |
| `figures.f44` | 图 3-4 散点：`x`（price_out）、`y`（aa）、`xaxis`（`min` / `max` / `ticks`，对数刻度）、`yaxis`、轴名、图例、`missing`（没有价格未画的图注）、`tip` / `ow_yes` / `ow_no`（悬停文字） |
| `figures.f45` | 图 3-5：`panels[]`（`bench`、`title`、`sub`），轴 0–100 |
| `sources_ch3` | 附录里大厂与开源的来源（键名沿用旧名）：`groups[]`（`group`、`label`、`items[]`：`title`（可为 `{zh,en}`）、`url`、`date`、`accessed`） |
| `ui` | 脚本拼句用的固定字词。`count_groups`（首屏分组计数：带 / 不带「前沿」标签的厂商）、`flt_tip`（筛选器的悬停说明，脚本在后面接上每个标签有哪些厂商）、`license_closed` / `license_closed_tip` / `params_na_tip`（前沿三家的开放权重 / 参数格）。`month`（中文 `{m} 月`，英文 `{mon}`＝Jan…Dec）、`snap_label` / `snap_short` / `snap_short_tip`（图 2-1 底部快照标签：全称 / 放不下时的短称 / 短称时的提示）、`cost_re`（从 note 里抓「每题成本 $X」的正则，中英各一条，抓到的 $X 必须一致） |

`src` 的取值：`artificial_analysis`、`vals_ai`、`system_card`、`model_card`、`release_table`、`leaderboard`、`vendor_self_report`、`lmarena`、`other`。

### vendors.json

`groups[]`：`key`（frontier / bigtech / open）、`label`、`tip`。顺序＝筛选按钮的顺序＝图 3-x 图例里分组的顺序。
`vendors[]` 顺序＝表 2-1 分组顺序＝图 3-x 组内图例顺序。字段：`key`、`name`、`product`、`group`（主分组，取 `groups[].key`；图例按它分组）、**`tags`**（筛选标签，取 `groups[].key`，必须含 `group`；一家可以有多个，现在 Google＝`["frontier", "bigtech"]`，Amazon、Nvidia、Alibaba（key `amazon` / `nemotron` / `alibaba`）＝`["bigtech", "open"]`）、`css_var`、`light` / `dark`、`legend_tip`、`t22_class`、`builtin_css`（true＝颜色写在报告原 CSS 里，只有 google / anthropic / openai）。
`timeline_lanes[]`：图 2-1 模型泳道顺序（`lane`、`vendor`、可选 `label` 和 `hollow_swatch`）。没有事件的泳道不画，没有模型的厂商不出组标题行。
`reference_colors`：compute 管的三条算力泳道颜色，只用于配色校验。

### i18n/static.json

| 键 | 说明 |
|---|---|
| `strings` | 短文字（菜单、标题、图注、图例）。模板里用 `{{t:键}}` 输出文字，`{{a:属性:键}}` 输出属性 |
| `templates` | 带占位的 HTML 片段（顶栏、各章标题、图 2-1 图注图例）。结构改动改这里；`{{lang}}` 是语言切换按钮，`{{flt}}` 是标签筛选器（由 `vendors.json` 的 groups / tags 生成） |
| `blocks` | 整段 HTML，中英各一份（`ch5` 第 3 章「怎么读」（键名沿用旧名）、`src` 附录手写来源）。两份结构要对应（同样的条目、同样的链接） |
| `terms` | 术语表：`n` 名称、`d` 释义，各 `{zh, en}`。算力相关术语在 `compute/build.py` 的 `C_TERMS` |
| `alias` | 正文里自动加术语下划线的词：`zh` 管中文和两种语言共用的文字，`en` 管英文文字。长词优先、英文按词边界 |
| `js_ui` | 页面 JS 用的界面字（返回按钮等）；标题自动取 `models.json` 的 `meta.title` |

## 5. 加一个新模型

0. 有没有新模型、材料怎么读全，见第 14 节。
1. **先找出处，按优先级**：
   - 发布日、价格：官方发布博客 + 官方 API 定价页，至少两个来源一致才写；受限模型可以单来源，但 `price.tip` 末尾标〔低〕/ [low]。
   - 厂商自报分数：官方发布博客里的分数表、System Card、模型卡。写清是哪一家的表。
   - 独立分数：Artificial Analysis 模型页（取最高推理强度，写版本号）、Vals AI 榜单（写每题成本），都用 `watch/scores.py` 写入（第 14.4 节）。
   - 转录站（BenchLM、explainx、LLM Stats）只能做核对或在一手来源打不开时用，note 里写「经 X 转录」/ "via X's transcription"。
2. **每个分数都要写 note**，中英两份：出处＋测试条件。格子提示＝「{name}：{d}{unit}。本列第 N 名。{note}」，名次由脚本加。Vals 两列的 note 必须中文含「每题成本 $X」、英文含「Cost per task $X」（图 3-2 从这里取，两边的 $X 必须一样）。
3. 在 `models.json → models` 里加一条。`status` 选对；受限模型加 `tag`：`{"text": {"zh": "受限", "en": "Gated"}, "tip": {"zh": "只对通过审核的机构开放，普通开发者不能直接调用。", "en": "Available only to vetted organizations; general developers cannot call it directly."}}`。
4. 在 `timeline_events` 里加节点：先宣布后开放的，加一个 `hollow: true` 的宣布节点和一个开放节点，模型的 `release` 写开放日，`release_star: true`，`release_tip` 写两个日期。同一天同一家发多个模型，合成一个节点（label 用「A · B」）。
5. 有 System Card 专项分数的，在 `t22` 里加列或补格子。
6. 跑第 3 节的命令。看提示行：列宽、轴外扩、节点在横轴外、英文缺失都会提示。
7. **人工判断**：第 3 章「怎么读」（`blocks.ch5`）是否还成立（原第 1 章结论与 `check_ch1()` 已于 2026-12-12 删除）；附录来源（`blocks.src`，中英两份都加新链接；大厂与开源的来源加到 `models.json → sources_ch3`），`data/watch.json` 的 `aa.slugs` / `vals.names`。
8. **大厂与开源的模型**（厂商不带「前沿」标签）另外要写 `license`、`params`、`row_tip`（前沿模型也可以写 `row_tip`）。厂商自报分数只填版本、单位、子集都和那一列一致的；不一致的不填，写进 `row_tip`（「没填进表的：…」）。同一个数各家表里不一样时，先用模型自家的表，再用别家表里口径一致的，note 里写清是谁报的、别家是多少。先整理成 `research/` 下的 JSON（出处、条件、caveats），再进 `models.json`。

## 6. 加一个新 Bench 列

1. 在 `benches` 里按想要的列位置插入一条。`key` 用英文短键；`desc` 中英都写清本列口径：谁测的、收哪个版本 / 子集、能不能横向比，结尾加可信度〔高 / 中 / 低〕/ [high / medium / low]。
2. 在 `t21.groups[].cols` 里点名，位置就是表 2-1 里的列位置（每个 bench 都必须被点名，否则构建断言失败）。新组：在 `t21.groups` 里加 `{key, label, short, tip, cols}`。
3. 越低越好的指标设 `direction: "lower"`。
4. 给已有模型补 `scores.<key>`。没有分数的格子不用写，自动显示「—」。
5. 如果它也该进图 3-5，在 `figures.f45.panels` 加 `{bench, title, sub}`；图 3-5 标题里的「六项」/ "Six" 是写在 `figures.f45.caption` 和 `hd_h45` 里的，要一起改。
6. 在 `data/bench_info.json` 补一条卡片（第 6.1 节）。缺了构建会提示，表头退回 `desc` 纯文字，`make test` 不过。
7. 跑命令。表头太长会提示列宽不够，调 `layout.t21.bench`（Bench 列默认宽），或给这一列单独设 `layout.t21.<key>`。演练：`python3 qa/rehearsal.py`（副本里加虚构的列、大厂模型和新开源厂商，结果在 `qa/rehearsal/`，不进 git）。

### 6.1 表头卡片（2026-12-24 建）

悬停表 1-1 的 Bench 列头出一张卡片：题数 / 计分 / 有分模型数，测什么，高分说明（越低越好的列显示「低分说明」），一道例题的输入和输出，本列口径，官方链接。名字、单位、方向、口径取自 `models.json → benches`，其余取自 `data/bench_info.json → benches.<key>`：

| 字段 | 说明 |
|---|---|
| `by` | 出题方，不含汉字 |
| `links[]` | 1–3 条，最权威的放第一。`kind`＝paper / site / github / dataset / post / card（System Card）；`label` 两种语言共用，不含汉字。内部测试没有官网时，链接到定义它的 System Card |
| `n` | 题数：`d`（显示文字，没查到写 null）、`note`（子集、版本、指数由几项组成；`d` 为 null 时必填）、`cf` 可信度 |
| `tests` / `high` | 给什么场景、考哪种能力 / 分数高说明模型实际能做什么，以及封顶、人类基线、乱猜基线等读数要知道的事 |
| `ex` | 例题：`kind`＝`real`（官方公开的真题）/ `typical`（官方只描述了形式，按描述写）/ `none`（没公开，`note` 写明）；`title`、`in`、`out`、`src` 出处 |
| `caveats` | 只给维护者看：查了哪里、哪里没对上 |

规矩：只写在官方来源里亲眼看到的，查不到就写 null 和 `none`，不凭记忆补；例题用自己的话浓缩转述，不抄原文（HLE、GPQA 等作者要求不公开题面的，只写题型）；网络攻防、生物、化学类只写到任务形式和判分方式。不写会过期的「目前最高 X」（发布时的最高分可以写，注明是发布时），不写「左边 / 右边那列」（列序会变，用列名）。中英都填，字数上限在 `qa/bench_info_check.py` 的 `MAX`。

```bash
python3 qa/bench_info_check.py           # 结构检查，make test 也跑
python3 qa/bench_info_check.py --gaps    # 题数或例题还缺的列，附上次查到哪里
python3 qa/bench_info_check.py --links   # 打开全部链接，列出失效的
```

**持续补**：每日流程读到新的发布材料时，顺手看 `--gaps` 里有没有能补上的；测试换版本（题数、题集变了）时，`n`、`ex` 和 `links` 跟着 `name` 一起改。`--links` 每月跑一次。

实现：`build_tables.py` 的 `bench_js()` 输出 `var BENCH={…}`，表头写 `data-b="<key>"`；页面 JS 的 `benchCard()` 画卡片，样式是 `#tip.bk`，界面字在 `i18n/static.json → js_ui` 的 `bk_*`。卡片和格子的对比框一样可以移进去点链接；放不下时在卡片里滚动，不盖住列头。

## 7. 快照日期与图 2-1 横轴

1. 只改 `models.json → meta.snapshot`，然后按第 3 节跑：先 `build_tables.py`（这时会提示「算力泳道的快照竖线…不一致」，正常），再 `compute/build.py`，再各跑一遍确认 unchanged。
2. **横轴全部由快照日推导**（`bilingual.axis`，两个构建脚本共用）：起点＝快照日所在月往前 5 个月的月初，终点＝快照月最后一天（落在 100%）。例：快照 2026-11-19 → 2026-06-01 起 182 天；快照 2026-12-05 → 2026-07-01 起 183 天。快照竖线、月线、顶部和底部刻度、算力泳道的 6 根月柱、泳道标签里的「6–11 月 ≈ …」、2.3 节第一条结论的月份范围、JS 里的快照提示都跟着变，不用改代码。
3. 落在横轴外的点节点不画，区间节点裁到横轴内（构建时打印提示）；算力泳道上的事件节点（`compute/build.py` 的 `PIN_EVENTS`）同理。
4. 算力月柱需要 `compute/model.json` 覆盖横轴的 6 个月（现在到 2027-06）。快照日超过 2027-06 前要先扩 `model.py` 的季度表，否则 `compute/build.py` 会断言失败。
5. 换月前先演练：`python3 qa/rehearse_snapshot.py 2027-01-10 /tmp/rehearse /usr/bin/google-chrome`（在临时副本里改快照日、构建两遍、检查横轴首月 / 末柱 / 竖线位置 / 越界 / 重叠并截图，不碰正式文件）。
6. 2.3 节的结论文字（Rubin 过半的月份等）有断言保护：数据变了会构建失败，届时要人工改结论再改断言。
7. 正文里还有手写的日期（Vals「2026-11-16」、Epoch「2026-11-19 版」等），不是快照日期，不要批量替换。
8. 2026-11-24 起全报告只有一个快照日：原第 3 章的单独快照（`meta.chapters.ch3`）随章节合并删掉了。

## 8. 版本与备份

备份就是 git：每次改完 commit，提交信息写清改了什么。不再维护 `backup/` 目录。线上 html-review 的版本见第 10 节。

## 9. 双语
- 英文字体：英文模式下正文用 Adobe Clean（用户 2026-11-22 指定），写在报告 <style> 静态部分的 `:root[data-lang=en] body{font-family:…}`；页面不内嵌字体文件（Adobe Clean 是 Adobe 授权字体，且页面要离线可开），没装这款字体的机器按后备字体（系统无衬线体）显示。改英文排版时不要删掉这一条。

页面右上角「中文 / EN」切换，选择存在 `localStorage` 的 `mdl-lang`，默认中文；`<html lang>`、`<title>`、`aria-label` 跟着变。

**怎么实现的**：每段面向读者的文字都输出两份——`<span class="lz">中文</span><span class="le" lang="en">English</span>`（大段用同名 `div`），CSS 按 `:root[data-lang]` 只显示一份；属性输出 `data-tip` + `data-tip-en`（`data-tiph`、`data-toc`、`data-short*` 同理，`aria-label` 的英文放 `data-aria-en`），单例提示框按当前语言取。两种语言相同的文字（模型名、数字、日期）只输出一份。术语：TERMS 每条有 `n / d`（中文）和 `ne / de`（英文），英文正文按 `ALIAS_EN` 加下划线。规则写在 `bilingual.py` 开头。

**规矩**：

1. 新增任何面向读者的文字，**zh、en 必须同时填**，en 不能留空、不能有汉字。数据里写 `{"zh": "…", "en": "…"}`；`compute/build.py` 里写 `L('中文', 'English')`；`compute/model.py` 里写 `Z('中文', 'English')`；固定文字写进 `i18n/static.json`。不要把文字直接写进 HTML。
2. en 缺失时构建会退回中文并打印「英文缺失」，`qa/i18n_check.py` 判失败。
3. 英文写法：地道、像英文研究简报，不逐字对译。数字用英文习惯：`$20B`、`4.3M units`、`523K`、`H100-equivalents`（表内简写 `H100e`）、日期 `Nov 17` 或 ISO `2026-11-17`；可信度写 `[high] / [medium] / [low]`；不用全角标点和全角空格（图号后的空隙用 ` `）。固定译法：发布表＝launch table、推理强度＝reasoning effort、档＝setting、防护＝safeguards、受限＝Gated（表内小标）/ restricted（正文）、内部代号＝internal codename、到卡＝arrivals、每题成本＝Cost per task。
4. 英文一般比中文长：表头、小标、图内标签要短（列宽中英共用）。改完看英文截图有没有折行、溢出。
5. 检查：`python3 qa/i18n_check.py`（数据：每个 `{zh,en}` 的 en 非空且无汉字；HTML：每个 `.lz` 后紧跟 `.le`、两种语言共用的文本无汉字、含汉字的属性都有英文版）和 `--browser`（英文模式全页 innerText、所有提示、每种术语无汉字；中文模式 `.lz` 全可见、`.le` 全隐藏）。确实需要在英文模式保留的汉字（模型原名、来源原题）登记在 `qa/i18n_whitelist.json`；语言按钮「中文」用 `data-i18n-skip` 豁免。
6. 想确认中文模式没被改坏：`python3 qa/zh_equiv.py 改前.html 改后.html --allow qa/zh_equiv_allow.txt`（去掉英文节点和标记后逐事件比较中文模式的内容；有意的改动登记在 allow 文件里）。

## 10. 同步到 html-review（线上评审页）

报告的 review id 是 `-ql-69iE_Lz3`（写在报告 `<head>` 的注释和 meta 里，沿用，不新建）。每次 commit 并推送之后同步（本机会话用已登录的 CLI 凭证，云端会话用下面第 2 步的 HTML_REVIEW_TOKEN）：

1. 安装 CLI（来自私有仓库 `one2x-ai/html-review`，需要用户授权该仓库的访问；已装过就跳过，`command -v html-review`）：
   ```bash
   git clone https://github.com/one2x-ai/html-review ~/.html-review-install && cd ~/.html-review-install/cli && (pnpm install && pnpm build || (npm install && npm run build)) && npm install -g .
   ```
2. 认证：用环境变量 `HTML_REVIEW_TOKEN`（作为会话密钥提供；不要打印、不要写进文件或日志）。过期时请用户更新密钥，不要在无界面环境里交互登录。
3. 上传新版本：
   ```bash
   html-review upload "reports/llm-release-bench/大模型发布和 Bench 跟进：前沿 Gemini Claude ChatGPT 大厂 Grok Muse 开源 DeepSeek Kimi GLM.html" --id -ql-69iE_Lz3
   ```
4. 线上只留最近 10 个版本：运行时先看 `html-review --help`（和各子命令的 `--help`）有没有删除旧版本的命令；有就删到只剩 10 个；没有就在汇报里写「CLI 不支持清理」。

## 10b. 线上地址与入口
- 报告随 Token-Economy-Tracker 的 GitHub Pages 一起发布：`make build` 会把本目录唯一的报告 .html 复制成 `site/llm-release-bench/index.html`（scripts/build.py 的 COMPANION_REPORTS，只搬运不改内容），线上地址 https://charlesliuyx.github.io/Token-Economy-Tracker/llm-release-bench/ 。改了这里的报告、推到 main 后 deploy.yml 会自动重新部署（paths 含 reports/**）。
- 主看板顶栏有入口「模型发布 & Bench →」，链接带 `?lang=zh|en`。本页 head 里的首帧脚本按 URL ?lang= > 本页记忆 mdl-lang > 主看板的 lang > 中文 决定语言。改 head 脚本时保留这个顺序。
- 本目录只能有一个报告 .html（否则复制会被跳过并打印 warn）。
- 顶栏左上角「← TET 主页」：由 build_tables.py 的 topbar() 输出（HOME_URL 为绝对地址，本地打开或 html-review 上也能用），文字在 data/models.json 的 ui.home_label / ui.home_tip；页面 JS 在语言切换时把链接改成 `?lang=zh|en`，主看板按它定语言。

## 11. 本地副本

用户电脑上另有一个定时任务，每天把仓库里的报告 HTML 拉到 Info 库的 `04 行业与宏观数据/大模型发布跟进和算力/`。那份文件只读：**不在本地改**，改了也会被下一次拉取覆盖。本地原来的构建目录 `大模型发布和Bench跟进-构建/` 已停用（顶部写了迁移说明），不要再在那里跑脚本。

## 12. 规则在哪、已知限制

- 前三名、色条、排序、计数、列宽、时间轴位置等全部规则写在 `build_tables.py` 开头的注释里。
- 前三名的样子（2026-12-14 起，用户要求一眼分出 1 2 3 名）：表 1-1 / 1-2 的前三名格在色条位置（内容区、1.45em 高，和普通格色条同一位置，不铺满整格）整条填厂商色的深色版（深色主题下是亮色版）+ 反色字（`--bg`），左端图标：第 1 名金色皇冠，第 2、3 名银牌、铜牌（内嵌 SVG data URI，不联网；用户反馈金牌和铜牌颜色不好分，所以第 1 名换了形状）；这些格不再画色条。底色 `--rk` 由 `build_tables.py` 的 `rank_fill` 按厂商、按主题算出写进 `<style id="data-css">`：每个名次的深浅是固定的——底色与 `--bg` 的对比度 r1＝11、r2＝7、r3＝4.6（全表统一，第 1 名最深、第 3 名最浅，OpenAI 的纯黑也分成三档灰），在「`--bg` ← 厂商色 → `--ink`」这条线上二分求出，色相仍是厂商的；没有厂商色的格用报告 CSS `td.cb.r1` 一段的中性色兜底。图标和排版在报告 CSS 那一段（不在 data 标记里，直接改报告）。用户明确否掉的做法：纯黑底、数字角标（数字不好分）、铺满整格。AECI 列有六位数，加图标后放不下，`layout.t21.aeci` 单独加宽到 6.1em。下文「名次分档 r1 / r2 / r3 的色条透明度」现在只对普通格有意义。
- 图标块（2026-12-14）：前三名的图标垫一块页面底色 `--bg`，和深色色条分开。
- 在榜时间轴（2026-12-14）：表 1-1 前三名格带 `data-rk`（`build_tables.py` 的 `rank_history`）：按进榜日（发布日；内部代号模型用 `trained.end`）回放本列名次，得到它在第 1 / 2 / 3 名各待了哪段时间、被谁超过。**这是按发布日推算的**（假设分数在发布当天就有），悬停框里写明了。页面 JS `CMP` 的 `tl()` 把它画成一条分段轨道 + 逐段的区间与天数；界面字在 `i18n/static.json → js_ui` 的 `tl_*`。
- 发布列（2026-12-14）：不画色条（色条只表示分数 / 价格），改成时间刻度 `td.cb.tm`：文字下方一条细线＝全表发布日范围，小竖标＝这一行的位置。
- 「开放权重」列在表 1-1 的最后一列（2026-12-14，用户要求）：`t21.groups` 末尾单独一组 `lic`（表头「许可」），`cols` 只有 `license`；基本组不再含它。「怎么读」里的分数组计数只数有分数列的组。
- 在榜时间轴里的天数用实心标签突出，合计用描边标签（2026-12-14）。`qa/contrast_check.py` 跳过 `td.cb.tm`（它的渐变是文字下方的刻度，不压字）。
- 开源 / 闭源一律用锁图标（2026-12-14，`build_tables.py` 的 `OW_ICO`，开锁绿色＝开放权重）：第 2 章图里模型名后的标签不再写字，文字只在悬停提示里。悬停对比框里的锁以前靠表 1-1 行里的 `.tag.ow-o` 判断，12-12 去掉该标签后全部显示成闭源；现在行上带 `data-ow="1"`，按它判断。
- 名次是「密集名次」：并列同名次（Terminal-Bench 独立测两个 65.15 都是第 1）。
- 图 3-1（原图 4-1）提示里的价格写法沿用原文：输入「$2 →$4」、输出「$10 → $20」（空格不一致是原文如此）。
- 列宽来自浏览器实测值，中英共用一套，脚本只能估算；加长名字或长表头后，务必看中英两种截图有没有折行。
- 每段文字都存两份，报告从约 0.29 M 字符增到约 0.52 M 字符，属正常。
- `qa/oneoff/` 里的脚本依赖历史版本的 HTML 结构，以后不要再跑。

## 13. 标签与筛选、表 2-1 列配置、散点图、加新厂商（2026-11-22 建，2026-11-24 合章）

### 13.1 标签与筛选（2026-11-24：原第 2、3 章合并）
- 原来按分组把模型拆进两章（前沿＝第 2 章，大厂与开源＝第 3 章）。2026-11-24 起合成一章：表 2-1 收全部模型，图 2-1 画全部厂商的泳道（加算力泳道），原表 3-1、图 3-2 删掉；原第 4、5 章改为第 3、4 章。
- 每家厂商有筛选标签 `vendors.json → vendors[].tags`，取 `groups[].key`（frontier / bigtech / open），可以多个：现在 Google＝前沿＋大厂，Amazon、Nvidia、Alibaba（Qwen）＝大厂＋开源（2026-12-05 加入），其余各一个。`group` 是主分组，只决定图例里放在哪一组，必须包含在 `tags` 里。
- 表 2-1 模型列表头右上角「前沿 / 大厂 / 开源」三个开关（`flt_html()`，由 `t21()` 写进 `th.c0`，绝对定位在右上角；2026-11-24 从顶栏移来，吸顶表头克隆里也能点；默认全开，作用于全页）：点一下开 / 关，Shift 点击只看这一个，至少留一个。关掉的标签写进 `<html data-off="…">`，存在 localStorage 的 `mdl-off`。
- 带 `data-tags` 的元素：表 2-1 的模型行和厂商组标题行、图 2-1 的模型泳道（名字和轨道）、图 3-1…3-5 的行、图 3-4 的点、图 3-x 的图例项和图例分组。`flt_css()` 生成的 CSS 隐藏「自己的标签全部被关掉」的元素（标签之间是「或」：只开「大厂」时 Google 仍在）。筛选后调 `relayout()`，时间轴打包、吸顶表头、散点标签都重算。
- 表 2-1 的列也跟着筛选动态算（页面 JS `fitCols`，在 `c34js` 里）：按当前可见的模型行，某列全是 `.na` 格（「—」「否」「同上」等）就整列隐藏——摘掉它的 `<col>`、格子加 `.xc`，分组表头的 colspan 跟着缩、整组没列时隐藏，组内第一个可见列补分组线 `gs`，表宽＝可见列宽之和；吸顶表头克隆同步。全开时与构建出的列一致（构建本来就不出没分数的 bench 列）。
- 模型列宽也跟着算（`fitCols.c0`，每次 relayout 先跑）：取当前语言、当前筛选下可见模型名格（含受限 / 闭源小标签）的最宽内容，和表头需要的宽度（「模型」+ 筛选器 + 间距）取大者（Range 实测，模型名不折行），按语言 + 筛选 + 字号缓存。`layout.t21.model` 只是无 JS 时的初值。
- 不受筛选影响：表 2-2（Mythos 专项）、2.3 节算力、图 2-1 的算力泳道。名次、色条、价格色条的最高价都按全部模型算，不随筛选变（「怎么读」提示里写了）。
- `qa/browser_check.py` 每种组合都 Shift 点「开源」，断言表 2-1、图 2-1、图 3-1 只剩开源厂商，恢复后行数还原，并存 `flt` 截图。图 3-1 只画有 AA 分数的模型，所以图 3-1 只要求「全开时在图里出现的开源厂商」都还在（2026-12-04 起：MiniMax M4 还没有 AA）。
- 首屏计数「前沿 N 个 + 大厂与开源 M 个」：带 / 不带「前沿」标签的厂商（Google 算前沿）。

### 13.2 表 2-1 的列配置怎么写
`models.json → t21.groups[]` 每组一个 `cols` 列表，列名两种：
- 基本列：`release`、`price_in`、`price_out`、`license`、`params`（表头文字与提示在 `t21.basic`）。前沿三家没写 `license` / `params`：闭源显示「否」，参数显示「—」（悬停「参数量没有公开」）。
- Bench 列：`benches[].key`。同一个 key＝同一个测试、同一版本、同一单位和子集；口径不同就新建一个 bench。每个 bench 都必须被某组点名。
- 一个分数都没有的 bench 列自动不出（构建时打印「不出」），以后有了分数自动出现。
- 组：基本｜独立榜单｜厂商自报 · 通用能力｜厂商自报 · 编码与知识（`ext`，大厂和开源常报的 DeepSWE、ProgramBench 等）｜网络安全｜生命科学。
- 图 2-x 和表里一律用完整模型名（`name`），不自造缩写。**行名一律一行**（2026-12-12 起，用户要求）：图 2-1…2-3 的行包在 `.rk` 里、图 2-5 每个 `.panel` 自身做 grid，名字列 `max-content`＋各行 `subgrid`，列宽＝全图（面板）最长名字；图 2-5 面板最小 380px，放不下就一行一个面板；图 1-1 泳道名列 136px；表 1-2 测试名列 `layout.t22.test`、表 1-3 首列 18.5em 都按最长名字定。加了更长的名字要相应调宽。提示行（`.hints`，第 3 章的 `.hints.col` 除外）和图注（`figcaption`）也一行：不折行，放不下横向滚动；英文提示标签要写短（表 1-1 的「OSWorld & Chartography」「Codenames」「Sparse right side」，完整说法在悬停提示里）。`qa/browser_check.py` 断言这些名字、提示行、图注不截断、不折行。表 1-2 的模型列头也一行（「Model 4 内部代号」），每列按自己列头的估算宽（`build_tables.py → t22() 的 hw()`，`layout.t22.model` 只是下限），表宽约 1700px，宽表容器（`.tblwrap.wide`，撑满 `--availW`）放不下就横向滚动、首列吸左。
- 前三名、色条在全部模型里算。

### 13.3 「编码与知识」组各列的含义（`group: ext`）
| 列 | 测什么 | 只收哪种口径 |
|---|---|---|
| DeepSWE | 真实代码仓库里修 bug（Datacurve） | v1.1；v1.0 的不填 |
| ProgB（ProgramBench） | 从零写完整程序 | 「几乎做对」：一题测试通过 ≥95% 才算 1；按测试通过率的部分分不填 |
| Marathon（SWE-Marathon） | 要做几个小时的长程编码 | v1.1；更早或没写版本的不填 |
| HLE | Humanity's Last Exam | 全集、带工具；不带工具、纯文本子集不填 |
| CyberGym | 按描述复现真实漏洞 | 多为关掉防护；单位 % |
全部列的口径见第 14.5 节。

### 13.4 散点图（图 3-4）规则
- 横轴输出价（对数），纵轴 AA 指数（只用现行版本，见第 14.5 节）。只画同时有 AA 和 API 价的模型；有 AA 没价格的进图注（现在是 Muse Wonder Full）。
- 点色＝厂商色；实心＝不开放权重，空心＝开放权重（2026-12-05 起按 `open_weights`，与第 2 章图里模型名后的开源 / 闭源小标签一致；许可证格写「未放出」的 GLM-5.4、MiniMax M4 算闭源、画实心）。完全重合的点左右错开 12px。
- 标签：页面 JS `fitScatter` 按 AA 从高到低依次在 12 个候选位置里找不压点、不压别的标签、不出绘图区的位置；找不到就隐藏标签（悬停仍有完整提示）。`qa/browser_check.py` 断言可见标签互不重叠、不压点，并打印被隐藏的标签。
- 横轴刻度在 `figures.f44.xaxis.ticks`；有模型的输出价超出 `min` / `max` 时构建打印提示，去改范围。

### 13.5 配色规则与以后加新厂商（2026-11-22 第三版：官方品牌色系）
**规则：官方色优先，撞了取官方辅色，最后才派生。**
- 每家只从自己的官方色里选：`research/2026-11-22-brand-colors.json` 里的公司主色、公司辅色、产品主色、产品辅色（每个颜色带出处与可信度）。新厂商先按同样格式把官方色调研进 `research/`，只取官方站点 CSS、品牌手册这类一手来源。
- 固定：Anthropic #D97757；Google #4285F4；OpenAI 浅色主题 #000000、深色主题官方辅色 #FFFFFF（旧 ChatGPT 绿 #10A37F 已不是现行品牌色，不用）。图 2-1 的 TPU 算力泳道跟着 Google 的蓝走（`compute/ramps.json` 的 tpu 色阶是 #4285F4 同色相）。
- 在候选里做组合搜索，让 8 家两两最差的一对尽量大（正常视力 ΔE 与 CVD ΔE，深浅两种主题都算）；平手时公司主色 > 产品主色 > 辅色。深色底上看不清的颜色，取同一家官方色里更亮的；没有更亮的，才在同色相上提亮，记为派生。
- 官方色实在拉不开（只有黑白或和别家同一种蓝）的厂商，用派生色（中性灰等），最多 1–2 家；现在是 xAI（浅灰 / 中灰）和智谱（官方近黑 #141618 提亮的石墨灰）。派生灰要和 OpenAI 黑白、Nvidia 算力灰拉开（正常视力 ΔE ≥10）。
- 仍然撞色的对（现在是 Google↔Meta、Google↔DeepSeek、Amazon↔Thinking Machines（只在色盲模拟下，CVD 5.3），浅色还有 xAI↔DeepSeek）不再靠颜色区分，靠统一的厂商标识：「品牌色小方块 + 名字」——第 3 章每行模型名前（散点图除外：点本身就是品牌色方块，标签只留文字）、表 2-1 的行首、图例（按前沿 / 大厂 / 开源分组）都有。只用色块和文字，不画、不下载、不内嵌任何 Logo 或字标。

**色条上的文字必须可读**：表 2-1 / 2-2 的格内色条是厂商色按透明度叠在底色上，数字照常用正文色。`build_tables.py` 的 `bar_alpha_max` 对每家、每个主题二分求出色条最深允许的透明度（叠上行悬停后与正文色对比度仍 ≥ 6.0），名次分档（r1 / r2 / r3 / 普通＝74 / 48 / 30 / 14%）在这个上限内同比缩小，写进 `<style id="data-css">`。色条格里的角标和小字（†、*、AA、→$4）用正文色。不要用白字硬救（色条只盖住格子一部分）。`qa/contrast_check.py` 逐格核对 ≥ 4.5:1，换颜色、加厂商后必跑。

**加新厂商的步骤**
1. `vendors.json → vendors[]` 加一条。**`key` 不能用 `nvidia` / `other`**（算力泳道的聚光键和色块类 `.k-nvidia` / `.k-other`，重名会把算力泳道染成厂商色；构建有断言），所以 Nvidia 的模型厂商 key 是 `nemotron`，显示名仍是 Nvidia。`group` 选 `frontier` / `bigtech` / `open`（图例分组）；`tags` 写它属于哪些标签（至少含 `group`，顶栏筛选用）；`css_var` 取一个没用过的（如 `--tv`）；`light` / `dark` 按上面的规则从官方色里选；`color_src`（浅 / 深各一句中英出处说明，派生要写原因）；`derived`（是否派生）；`legend_tip`；`t22_class`；`builtin_css: false`。位置决定它在表格分组和图例里的顺序。全部厂商的颜色都由构建写进 `<style id="data-css">`；前沿三家还写在报告原 CSS 开头的 `:root` 里，构建时会核对两处一致。
2. `timeline_lanes[]` 加一条泳道（`lane`、`vendor`），时间轴节点写进 `models.json → timeline_events`。
3. 颜色报告：`python3 qa/palette_check.py <dataviz 的 scripts 目录>`。它列出最终颜色与出处、8 家（或更多）两两全部的正常视力 / CVD ΔE、撞色的对（正常 <12 或 CVD <6）、与算力泳道三色的距离，并附 dataviz 校验器原样输出（官方色多为黑白蓝，校验器的亮度带 / 彩度下限 FAIL 是预期的，只作参考）。结果写进 `qa/palette_report.txt` 一起提交。
4. 跑第 3 节全部命令，外加 `python3 qa/rehearsal.py`（演练里就有一个虚构的新开源厂商 TestLab）。


### 13.6 表 2-1 单元格悬停：整列对比图（2026-12-06 建）
- 代码在页面骨架 JS 的 `CMP` 模块（单例提示框代码前面），样式是 `#tip.cmp`；界面字在 `i18n/static.json → js_ui.cmp_*`。
- 表 2-1 里有数值的格子（`td.cb`，不含 `.na`）悬停时，提示框＝格子原提示（note）＋整列排序图：本列所有有值的模型按方向排（Bench 列按 `r1` 格判断越高 / 越低越好，价格列从低到高），当前模型高亮。条长用格子自己的 `--w`（和表里色条同一刻度），条色＝厂商色。
- 发布列（日期格）不画条，画时间轴：按月刻度，每个模型一个厂商色方块，从新到旧排，当前模型放大。年份取图 2-1 的 `.hl[data-t0]`。
- 提示框里一行标签切换对比范围：全部 / 前沿 / 大厂 / 开源（＝筛选器的三个标签）/ 开放权重 / 闭源 / 同厂商，数字是该范围里有值的模型数；选择存 `localStorage` 的 `mdl-cmp`。当前模型不在所选范围时仍列出（斜体，标「不在此组」），名次按「放进去会排第几」算。列表区按「全部」的行数预留高度，切换标签时提示框不跳。
- 提示框可交互：鼠标移进提示框不消失，移出才消失。从格子走向提示框途中会经过别的格子：指针在「离开格子的点 → 提示框近边」的三角走廊内时不切换（每次移动重新计时 400ms，停住才切换）。放不下上下时放在格子左右侧。
- 滑动时不响应悬停（2027-01-01，用户要求）：页面或表格一滑动，所有表格（`.tblwrap`）就加 `.mute`，`tbody::after` 这层透明罩接住鼠标，提示框、对比图、行高亮都不出现；滚动停 150ms 且鼠标真的动了才恢复（触屏停下就恢复）。代码是骨架 JS 的 `muteArm` / `unmute`，`qa/browser_check.py` 的 `scroll_hover` 会查。
- 格子里自带 `data-tip` 的子元素（如价格格的 →$4）仍走普通提示。
- 每行在名次前有两个标记：开发公司所在国小标签（美 / 中；按厂商键 `k-*` 在 `CMP` 的 `CN` 表里查，不在表里的算美国，新加中国厂商要补进去）和开源 / 闭源锁图标（开锁绿色＝开放权重，取行里的 `.tag.ow-o`）。对比范围标签里也有「美国 / 中国」。
- 提示框里的行用 `.cq` 类，不要改回 `.cr`：`.cr` 是图 3-5 的全局行样式（24px 高、20px 行高），会把提示框的行撑歪。

## 14. 每天的更新流程：先确定有没有新模型，再填 Benchmark（2026-12-22 建）

起因：12-21 的 Claude Opus 5.6 / Sonnet 5.6、GPT-6.2 Cyber / GPT-Ada，12-22 的 Kimi K3.2 Flash，以及 12-16 的 Gemini Titanium 都漏了。当时主要靠搜索引擎找新模型，搜索结果滞后；没有逐家核对官方来源，查不到也不报。以后**不拿搜索结果判断「没有新模型」**。

两条每日任务都照本节做：本机任务（`docs/daily-routine.md` 第 3 步，约 11:44）先做，云端任务（13:30）复核。动手前 `git pull`，推送前再 `git pull --rebase`；对方已经填好的不重做，只补漏。

### 14.1 第一步：扫官方来源，确定有没有新模型

```bash
cd reports/llm-release-bench
python3 watch/releases.py
```

范围＝`data/vendors.json` 里已有的厂商。脚本按 `data/watch.json` 逐家扫官方新闻页 / 更新日志 / System Card 列表，加 OpenRouter、Vercel 上架和 Hugging Face 官方组织的新仓库，列出本表没见过的名字。

| 退出码 | 意思 | 怎么办 |
|---|---|---|
| 0 | 没有候选，来源全部抓到 | 今天没有新模型。继续 14.4 |
| 10 | 有候选，或有「权重已放出」 | 候选逐个打开官方页判断，按下面三选一处理；「权重已放出」就改那一行的 `open_weights`、许可证、参数量，加时间轴节点 |
| 2 | 有来源抓取失败，或厂商清单对不上 | **不能写「没有新模型」**。用浏览器打开失败的来源人工看；改版了就改 `watch.json`。看不成的，在汇报和 worklog 里点名是哪一家没核对 |

每个候选只有三种去向：
1. **是新模型** → 14.2。正式发布、受限发布（只给审核过的机构）都算；预览版、只宣布没开放的，只加时间轴空心节点。
2. **是已有模型的别名** → 加进 `watch.json` 的 `aliases`。
3. **不收** → `python3 watch/releases.py --ignore 名字 "原因"`。不收的只有：图像 / 语音 / 视频 / 实时模型、只换速度或量化的变体、基座权重、早于 2026 年 7 月的旧模型。拿不准就收。

脚本之外，每家再搜一次「厂商名＋new model＋当天日期」作补充：搜到的要核实并补进表；**没搜到不能当成没有**。

加新厂商时，`vendors.json` 和 `watch.json` 要一起加，否则脚本退出码是 2，`tests/test_bench_watch.py` 也会失败。

### 14.2 第二步：把官方材料读全

每个新模型都要拿到下面几样，缺哪样在 `research/` 底稿的 `caveats` 里写明：

| 材料 | 怎么读 |
|---|---|
| 官方发布文章 | `python3 -I watch/evidence.py 网址 新目录`：存正文和正文里的图 |
| **文章里的截图和图表** | **逐张打开看**。很多分数只在图里（Kimi K3.2 Flash、Gemini Titanium 的分数全在图里），只读文字会漏。图太大先裁成几块。没标数字的柱子不要目测，不填 |
| **模型卡 / System Card，一般是 PDF** | 同一个脚本，网址换成 PDF：下载、抽全文、列出带图的页；再用 `--pages 页码` 把图表页存成图片看。表格抽出来的文字常串列，填表前对着页图核一遍 |
| 开源模型的 Hugging Face 模型卡 | 用 `https://huggingface.co/组织/仓库/raw/main/README.md` |
| 官方定价页 | 价格、缓存价、长上下文加价、许可证 |
| Artificial Analysis、Vals AI | 不手抄，见 14.4 |

官方材料的入口：Anthropic `anthropic.com/system-cards`，OpenAI `deploymentsafety.openai.com`，Google `deepmind.google/models/model-cards` 和安全报告 PDF。

### 14.3 第三步：填 Benchmark

1. 先写 `research/日期-模型.json`：来源、每张表的原始数字、测试条件、没填的和原因。
2. 按第 5 节加模型。**材料里出现的每一项测试都要有去向**：口径对得上的进列；两个以上模型有分、表里没有的加新列（第 6 节）；其余写进 `row_tip` 的「没填进表的」。
3. 发布表里给**别家模型和旧模型**的分数也要填：先用模型自家报的，自家没有才用别家报的，note 写清是谁报的。
4. 新卡把旧模型重跑过的（Anthropic 常这么做），同一列的旧模型一起换成新卡的值，保证同一批可比。

### 14.4 第四步：同步独立榜单（没有新模型的日子也做）

```bash
python3 watch/scores.py           # 只比对
python3 watch/scores.py --apply   # 写进 models.json
```

一次更新全部独立列的分数、名次、每题成本。新模型先在 `watch.json` 的 `aa.slugs` / `vals.names` 里加对应名字。AA 指数换版本时，先改 `aa.index_version`、`benches` 里 `aa` 的说明和第 3 章，再整列一起换，不留两个版本。退出码 2＝有页面没抓到，这一天的独立列不算核对过。某模型的 AA 模型页没抓到时，它缺的列保留旧值，不会移进 `blank`（只有页面读到了、确实没有这一项，才当作 AA 撤下）。

然后跑第 3 节全部命令和仓库根目录的 `make test`，提交、推送、确认部署。

### 14.5 每列的口径

一列只收一种口径：同一测试、同一版本、同一单位、同一题集、同一计分法、同一类测试方。**正式定义是 `benches[].desc`（页面表头卡片的「本列口径」）**，改口径就改那里；下表是容易填错的地方。对不上的一律不填，写进 `row_tip`。

| 列（key） | 谁测 | 只收 | 不收 |
|---|---|---|---|
| `aa` | AA | 指数 v5.1.1，最高推理档 | v5.0.x 及更早（移到 `blank.aa`） |
| `vals` `tb4_vals` | Vals | Index v2.3；TB 4.1，统一用 mini-SWE-agent | 厂商转引的 Vals 分数 |
| `tb41aa` `tbsciaa` `fc2aa` `autoaa` `gdppdf` `gdpval` `aabrief` `hled` `mlcr` `aaomni` `hbpro` `vialsaa` `inbox` `frphys` `atlasf` `labaa` `critpt` `deeprsi` `tinker` `calb` | AA | AA 模型页现值，最高推理档。`vialsaa` 是 v2 的 pass^3，`labaa` 是 LAB-AA v1.1，`critpt` 是 v2 难题子集，`deeprsi` 是 v1.1 的 Elo，`calb` 是 pass^5。`autoaa` 是部分分，`hled` 不带工具，`gdpval` / `aabrief` 是 Elo | 厂商自测的同名测试；厂商转引的旧读数（Elo 会漂） |
| `fc2` | Cognition | 2026 年 11 月重新判分之后的 FrontierCode 2.0 | 重判前的分；AA 测的（进 `fc2aa`） |
| `tb4_vendor` / `tb41v` | 厂商 | 分别是 TB 4.0 / 4.1，各家自己的工具 | 两个版本互填；没写版本的 |
| `ale` / `aleb` | 厂商 | `ale`＝Google、OpenAI 发布表口径；`aleb`＝官方榜 Overall、全部题 | 两列互填（同一模型差 30 分）；CLI 子集、Linux 子集、没写版本的 |
| `tbsci` | 厂商 | TB-Science 0.1 | AA 测的 |
| `osw` / `osws` | 厂商 | OSWorld 2.1 离线子集：部分分 / 整题全对。没写子集的要有旁证，note 标明 | 108 题全集（Meta 的表用这个）、Verified、2.0；两列互填 |
| `vmme2` | 厂商 | group score（同一视频的一组题一起计分） | 逐题正确率，会高很多（Meta 的表用这个） |
| `chart` / `chartpy` | 厂商 | 不带工具 / 带 Python | 两列互填；提高图片分辨率的 |
| `auto` / `auto15` | 厂商 / Zapier | v1.0.6（600 道公开题）/ v1.5 的 Pass^5 | AA 的部分分和严格计分版 |
| `deepswe` | 厂商 | v1.1 | v1.0、没写版本的 |
| `progb` / `progs` | 厂商 | 「几乎做对」（一题 ≥95% 测试通过才算）/ 测试通过率（Anthropic 报的是这种） | 两列互填；没写算法又没旁证的 |
| `gdpxall` / `gdpx` | SemiAnalysis | 官方榜总分（11 个领域等权）/ 芯片设计分榜，各取最高档 | 两列互填 |
| `dayjob` `deepfin` `frsi` `deepcve` | 出题方官方榜（Surge AI、Julius Research、Abundant AI、General Analysis） | 官方榜现值；`frsi` 只收 v1.2（满分 150） | FrontierRSI 11 月第一版；没写是哪一版的 DeepSeek V4.1 Flash、V4 Pro |
| `cursor` | Cursor | CodeBench 4.1（就是原来的 CursorBench 4.1，2026-12 底改名），官方榜最高档 | 4.0 及更早 |
| `apexa` / `apexp` | Mercor | 官方榜：一次通过率 / Pro 的公开集。官方榜没有的才用厂商发布表 | 两列互填；Pro 的全部题或私有集 |
| `teslab` `latch` `benchp` | SpaceXSI | 只有 Grok 5 发布表的数 | `latch` 不收 benchmarks.bio 官方总榜（对不上） |
| `swem` / `swem12` | 厂商 | SWE-Marathon v1.1 / v1.2 | 没写版本的 |
| `swesw` | 厂商 | mini-SWE-agent 口径 | 用 Claude Code 等自家工具测的 |
| `hle` / `hledt` | 厂商 | HLE 全集带工具 / HLE-Diamond 带工具 | 不带工具、纯文本子集 |
| `cad` / `cadt`、`zero` / `zeropy`、`axm` / `axmt` | 厂商 | 前者不带工具，后者带工具；ZeroBench 是 avg@5；ArXivMath 是 2026-11 题集 | pass@5（写进 note）；别的月份 |
| `arc3` | ARC Prize | Standard 测法，max 档 | Provider Adapter、xhigh（写进 note） |
| `wandr` `robod` | Anthropic | Anthropic 用自己的测法统一测的 | 主办方公布的分数 |
| `cve` | Anthropic | 2026-11 漏洞集（2,198 条），防护关 | 旧集。换新集时整列一起换 |
| `exgym` | 厂商 | 解出比例 %；note 写限时和防护开关 | 只给「超过 X」的 |
| `cysb` | Anthropic、Irregular | 平均成功率；两家题集不同，note 写明 | — |
| `exbench` / `explus` | 厂商 | V8 题集按能力计分 / Chrome 任意代码执行比例 | 两列互填 |
| AI 研发组 | OpenAI、Epoch AI | GPT-Ada System Card 表 5 的算法；`nano` 只收 GPT-Ada 卡里的算法 | NanoGPT v5、72 小时预算的（GPT-6.2 Cyber 卡）；`epeci`、`oaeci`、`aeci` 三种指数互填 |
| `ipi2` | Gray Swan | 每个场景试 15 次的得手率，越低越好 | 试 1 次、10 次的（写进 note） |
| `omnip` / `healthb` | Anthropic 自测 / AA 测，经 System Card | AA-Omniscience 公开子集净得分 / HealthBench 原始分 | AA 完整版（进 `aaomni`）/ 按长度调整的分（写进 note）、专业版（进 `hbpro`） |
| 安全与对齐组（`safety`） | Anthropic | 同一张 System Card 里各代 Claude 一起测的值；`linuxa`、`shade` 越低越好 | 拒答率、模型福利等没有列的，只留在 `research/` |
| 生命科学组 | Anthropic | 防护关；同一张卡同批重跑的值 | 防护开；旧卡的值（写进 note） |
| `vct` | Anthropic、OpenAI | 0–1 分；Anthropic 用 v2（279 题），OpenAI 用原版（322 题），note 写明 | — |

其余列只有一种口径，按表头悬停的说明填。`tests/test_bench_watch.py` 会拦住三种错：独立列里混进厂商数字、厂商列里混进 AA / Vals 数字、AA 指数混版本。

### 14.6 每天都要留一句结论

有没有更新都写进 `docs/worklog.md` 和汇报：扫了几家、几个来源；新模型是哪几个（或「没有」）；哪些来源没核对成。**没有新模型、分数也没变时，也要写这一句**，这样漏跑和没有新模型能分得开。
