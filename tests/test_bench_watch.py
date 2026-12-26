"""llm-release-bench 的发布识别与口径守护（reports/llm-release-bench/watch/，只用本地数据，不联网）。"""
import json
import re
import sys
from pathlib import Path

REPORT = Path(__file__).resolve().parent.parent / "reports" / "llm-release-bench"
sys.path.insert(0, str(REPORT / "watch"))
sys.path.insert(0, str(REPORT / "qa"))

import bench_info_check  # noqa: E402
import releases  # noqa: E402
import scores  # noqa: E402

D = json.loads((REPORT / "data" / "models.json").read_text(encoding="utf8"))
CFG = json.loads((REPORT / "data" / "watch.json").read_text(encoding="utf8"))
VENDORS = json.loads((REPORT / "data" / "vendors.json").read_text(encoding="utf8"))["vendors"]


def ignored(slug):
    return slug in CFG["ignore"] or any(re.fullmatch(p, slug) for p in CFG["ignore_patterns"])


def test_every_vendor_is_watched():
    assert {v["key"] for v in VENDORS} == set(CFG["vendors"])
    for k, v in CFG["vendors"].items():
        assert v["official"] or v.get("feeds"), k


def test_names_normalize_to_one_slug():
    assert releases.norm("Claude Opus 5.6") == releases.norm("claude-opus-5.6") == "claude-opus-5-6"
    suf = CFG["variant_suffixes"]
    assert releases.strip_variant("claude-opus-5-6-fast", suf) == "claude-opus-5-6"
    # 版本号不是变体：1.1 不能被当成 1.0
    assert releases.strip_variant("muse-ember-1-1", suf) == "muse-ember-1-1"


def test_official_page_names_are_recognized():
    cases = {
        "anthropic": ("Introducing Claude Opus 5.6 and Claude Sonnet 5.6", {"claude-opus-5-6", "claude-sonnet-5-6"}),
        "openai": ("GPT-6.2 Cyber and GPT-Ada", {"gpt-6-2-cyber", "gpt-ada"}),
        "google": ("Gemini Titanium, then Gemini 5 Quartz", {"gemini-titanium", "gemini-5-quartz"}),
        "moonshot": ("Kimi K3.2 Flash is live", {"kimi-k3-2-flash"}),
        "minimax": ("MiniMax-M3.1-Flash", {"minimax-m3-1-flash"}),
    }
    for vendor, (text, want) in cases.items():
        assert want <= releases.names_in(text, CFG["vendors"][vendor]["name_re"]), vendor


def test_ignore_list_never_hides_a_listed_or_newer_model():
    for m in D["models"]:
        assert not ignored(m["id"]), m["id"]
    for slug in ("claude-opus-5-7", "claude-haiku-5-6", "gemini-3-9-flash", "gpt-6-4", "deepseek-v4-2-flash", "glm-5-5", "minimax-m4-1"):
        assert not ignored(slug), slug


def test_ignore_entries_have_date_and_reason():
    for k, v in CFG["ignore"].items():
        assert re.match(r"\d{4}-\d{2}-\d{2} \S", v), k


def test_independent_columns_only_hold_the_evaluators_own_numbers():
    ver = CFG["aa"]["index_version"]
    for m in D["models"]:
        for key, s in m["scores"].items():
            if key in scores.AA_COLS:
                assert s["src"] == "artificial_analysis", (m["id"], key)
            elif key in scores.VALS:
                assert s["src"] == "vals_ai", (m["id"], key)
            else:
                assert s["src"] not in ("artificial_analysis", "vals_ai"), (m["id"], key)
        if "aa" in m["scores"]:
            assert ver in m["scores"]["aa"]["note"]["zh"], m["id"]


def test_every_independent_column_exists():
    keys = {b["key"] for b in D["benches"]}
    assert set(scores.AA_COLS) | set(scores.VALS) <= keys


def test_vals_table_parsing():
    page = ("<p>Updated 12/21/2026</p><table><tr><td>1</td><td>GPT-6.3 Astra</td><td>71.74%</td><td>$3.05</td></tr>"
            "<tr><td>2</td><td>Claude Opus 5.6</td><td>70.03%</td><td>-</td></tr></table>")
    upd, rows, n = scores.vals_rows(page)
    assert (upd, n) == ("2026-12-21", 2)
    assert rows["GPT-6.3 Astra"] == (1, "71.74", "$3.05")


def test_aa_values():
    assert scores.aa_value({"intelligenceIndex": 64.6}, "aa") == "65"
    assert scores.aa_value({"terminalBench41": 0.7323}, "tb41aa") == "73.2"
    assert scores.aa_value({"omniscience": -6.4}, "aaomni") == "-6.4"
    assert scores.aa_value({"gdpval": {"overall": {"elo": 1480.2}}}, "gdpval") == "1480"
    assert scores.aa_value({}, "aa") is None


def test_every_bench_column_has_a_card():
    """表头悬停卡片：每列都有题数、测什么、高分说明、例题、官方链接，中英齐全。"""
    assert bench_info_check.problems(*bench_info_check.load()) == []


def test_weights_out():
    """表里标着没开放权重、官方组织下已有同名仓库的，要报出来（GLM-5.4 漏过三天）。"""
    ms = [{"id": "glm-5-4", "name": "GLM-5.4", "vendor": "zhipu", "open_weights": False},
          {"id": "glm-5-3", "name": "GLM-5.3", "vendor": "zhipu", "open_weights": True}]
    repos = {"zhipu": ["zai-org/GLM-5.4-BF16", "zai-org/GLM-5.4", "zai-org/GLM-5.3"]}
    assert releases.weights_out(ms, repos) == [("zhipu", "glm-5-4", "zai-org/GLM-5.4")]
    assert releases.weights_out(ms, {}) == []
