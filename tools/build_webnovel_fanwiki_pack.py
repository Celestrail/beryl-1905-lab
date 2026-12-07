from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Iterable

try:
    from pypdf import PdfReader
except Exception:  # pragma: no cover
    PdfReader = None


ROOT_DEFAULT = Path(r"C:\Users\__USER__\Documents\Web Novel Resources")
OUT_DIR_NAME = "__FANWIKI_CANON_SORTING__"


TERM_CATEGORIES: dict[str, list[str]] = {
    "world_scope": [
        "地球",
        "世界",
        "宇宙",
        "星球",
        "星系",
        "银河",
        "位面",
        "诸天",
        "多元",
        "天界",
        "阴世",
        "外域",
        "深渊",
    ],
    "polity_faction": [
        "联邦",
        "帝国",
        "王国",
        "天庭",
        "宗门",
        "学院",
        "公司",
        "商会",
        "军",
        "联盟",
        "神殿",
        "教会",
        "阴司",
        "城隍",
    ],
    "power_system": [
        "修炼",
        "境界",
        "等级",
        "修为",
        "功法",
        "武者",
        "修真",
        "灵气",
        "法力",
        "神力",
        "气运",
        "血脉",
        "巫师",
        "神祇",
        "奥术",
        "克苏鲁",
    ],
    "tech_system": [
        "科技",
        "网络",
        "飞船",
        "战舰",
        "机甲",
        "光脑",
        "数据",
        "基因",
        "实验",
        "维度",
        "系统",
        "游戏",
        "蒸汽",
        "机械",
    ],
    "species_ecology": [
        "人类",
        "妖",
        "魔",
        "鬼",
        "神",
        "龙",
        "虫族",
        "怪物",
        "异兽",
        "灵魂",
        "亡灵",
        "邪神",
    ],
    "story_structure": [
        "主角",
        "穿越",
        "重生",
        "末世",
        "入侵",
        "战争",
        "文明",
        "纪元",
        "传承",
        "副本",
        "抽卡",
        "角色扮演",
    ],
}


WIKI_SHORTCUTS: dict[str, list[dict[str, str]]] = {
    "吞噬星空": [
        {
            "label": "Swallowed Star Wiki - Fandom",
            "url": "https://swallowed-star.fandom.com/wiki/Swallowed_Star_Wiki",
            "note": "fan-maintained franchise wiki; use as shortcut/reference, local PDFs remain primary canon",
        },
        {
            "label": "Luo Feng - Swallowed Star Wiki",
            "url": "https://swallowed-star.fandom.com/wiki/Luo_Feng",
            "note": "character page shortcut",
        },
    ],
    "吞噬星空2起源大陆": [
        {
            "label": "Swallowed Star Wiki - Fandom",
            "url": "https://swallowed-star.fandom.com/wiki/Swallowed_Star_Wiki",
            "note": "same franchise wiki; includes Swallowed Star 2 references",
        },
        {
            "label": "Luo Feng - Swallowed Star Wiki",
            "url": "https://swallowed-star.fandom.com/wiki/Luo_Feng",
            "note": "protagonist page for franchise continuity",
        },
    ],
    "修真四万年": [
        {
            "label": "Forty Millenniums of Cultivation Wiki - Fandom",
            "url": "https://forty-millenniums-of-cultivation.fandom.com/wiki/Forty_Millenniums_of_Cultivation_Wiki",
            "note": "fan wiki home; useful for terminology/rank shortcuts",
        },
        {
            "label": "Cultivation - Forty Millenniums Wiki",
            "url": "https://forty-millenniums-of-cultivation.fandom.com/wiki/Cultivation",
            "note": "fan wiki cultivation/rank shortcut",
        },
        {
            "label": "Timeline - Forty Millenniums Wiki",
            "url": "https://forty-millenniums-of-cultivation.fandom.com/wiki/Timeline",
            "note": "fan wiki timeline shortcut",
        },
        {
            "label": "Li Yao/Cultivation - Forty Millenniums Wiki",
            "url": "https://forty-millenniums-of-cultivation.fandom.com/wiki/Li_Yao/Cultivation",
            "note": "protagonist progression shortcut",
        },
        {
            "label": "Li Yao - Forty Millenniums Wiki",
            "url": "https://forty-millenniums-of-cultivation.fandom.com/wiki/Li_Yao",
            "note": "protagonist page shortcut",
        },
    ],
    "不科学御兽": [
        {
            "label": "Unscientific Beast Taming Wiki - Fandom",
            "url": "https://unscientific-beast-taming.fandom.com/wiki/Unscientific_Beast_Taming_Wiki",
            "note": "fan wiki home; verify against local PDFs before promotion",
        },
        {
            "label": "Shi Yu - Unscientific Beast Taming Wiki",
            "url": "https://unscientific-beast-taming.fandom.com/wiki/Shi_Yu",
            "note": "protagonist page shortcut",
        },
        {
            "label": "Cultivation - Unscientific Beast Taming Wiki",
            "url": "https://unscientific-beast-taming.fandom.com/wiki/Cultivation",
            "note": "rank/system shortcut",
        },
        {
            "label": "Shi Yu/Tamed Beasts - Unscientific Beast Taming Wiki",
            "url": "https://unscientific-beast-taming.fandom.com/wiki/Shi_Yu/Tamed_Beasts",
            "note": "major companion/beast list shortcut",
        },
    ],
    "地球人实在太凶猛了": [
        {
            "label": "Meng Chao - The People on Earth Are Too Ferocious Wiki",
            "url": "https://the-people-on-earth-are-too-ferocious.fandom.com/wiki/Meng_Chao",
            "note": "protagonist page shortcut",
        },
        {
            "label": "Meng Chao/Cultivation - The People on Earth Are Too Ferocious Wiki",
            "url": "https://the-people-on-earth-are-too-ferocious.fandom.com/wiki/Meng_Chao/Cultivation",
            "note": "protagonist progression shortcut",
        },
    ],
    "奥术神座": [
        {
            "label": "Throne of Magical Arcana Wiki - Fandom",
            "url": "https://throne-of-magical-arcana.fandom.com/wiki/Throne_of_Magical_Arcana_Wiki",
            "note": "fan wiki home; good for magic/arcana terminology shortcuts",
        },
        {
            "label": "Lucien Evans - Throne of Magical Arcana Wiki",
            "url": "https://throne-of-magical-arcana.fandom.com/wiki/Lucien_Evans",
            "note": "protagonist page shortcut",
        },
        {
            "label": "Arcana - Throne of Magical Arcana Wiki",
            "url": "https://throne-of-magical-arcana.fandom.com/wiki/Arcana",
            "note": "power/knowledge-system shortcut",
        },
        {
            "label": "Lucien Evans/Sorcery - Throne of Magical Arcana Wiki",
            "url": "https://throne-of-magical-arcana.fandom.com/wiki/Lucien_Evans/Sorcery",
            "note": "protagonist magic progression shortcut",
        },
    ],
    "遮天": [
        {
            "label": "Shrouding the Heavens Wiki - Fandom",
            "url": "https://shrouding-the-heavens.fandom.com/wiki/Shrouding_the_Heavens_Wiki",
            "note": "fan wiki home",
        },
        {
            "label": "Ye Fan - Shrouding the Heavens Wiki",
            "url": "https://shrouding-the-heavens.fandom.com/wiki/Ye_Fan",
            "note": "protagonist page shortcut",
        },
        {
            "label": "遮天 - 萌娘百科",
            "url": "https://zh.moegirl.org.cn/%E9%81%AE%E5%A4%A9",
            "note": "fan/community encyclopedia shortcut, not primary canon",
        },
    ],
    "完美世界": [
        {
            "label": "Wanmei Shijie Wiki - Fandom",
            "url": "https://wanmei-shijie.fandom.com/wiki/Wanmei_Shijie_Wiki",
            "note": "fan wiki home",
        },
        {
            "label": "Perfect World - Wanmei Shijie Wiki",
            "url": "https://wanmei-shijie.fandom.com/wiki/Perfect_World",
            "note": "work page shortcut",
        },
        {
            "label": "Shi Hao - Wanmei Shijie Wiki",
            "url": "https://wanmei-shijie.fandom.com/wiki/Shi_Hao",
            "note": "protagonist page shortcut",
        },
        {
            "label": "Perfect World Novel Wiki - Fandom",
            "url": "https://perfect-world-novel.fandom.com/wiki/Perfect_World_Novel_Wiki",
            "note": "alternate fan wiki shortcut",
        },
    ],
    "圣墟": [
        {
            "label": "The Sacred Ruins Wiki - Fandom",
            "url": "https://the-sacred-ruins.fandom.com/wiki/The_Sacred_Ruins",
            "note": "fan wiki work page",
        },
        {
            "label": "Chu Feng - The Sacred Ruins Wiki",
            "url": "https://the-sacred-ruins.fandom.com/wiki/Chu_Feng",
            "note": "protagonist page shortcut",
        },
    ],
    "一世之尊": [
        {
            "label": "The Sage Who Transcended Samsara Wiki - Fandom",
            "url": "https://the-sage-who-transcended-samsara.fandom.com/wiki/The_Sage_Who_Transcended_Samsara_Wiki",
            "note": "fan wiki home",
        },
        {
            "label": "Meng Qi - The Sage Who Transcended Samsara Wiki",
            "url": "https://the-sage-who-transcended-samsara.fandom.com/wiki/Meng_Qi",
            "note": "protagonist page shortcut",
        },
        {
            "label": "The Sage Who Transcended Samsara - VS Battles Wiki",
            "url": "https://vsbattles.fandom.com/wiki/The_Sage_Who_Transcended_Samsara",
            "note": "power-scaling shortcut only; verify against local canon",
        },
    ],
    "莽荒纪": [
        {
            "label": "Desolate Era Wiki - Fandom",
            "url": "https://desolate-era.fandom.com/wiki/Desolate_Era_Wiki",
            "note": "fan wiki home",
        },
        {
            "label": "Desolate Era - Fandom",
            "url": "https://desolate-era.fandom.com/wiki/Desolate_Era",
            "note": "work page shortcut",
        },
        {
            "label": "Ji Ning - Desolate Era Wiki",
            "url": "https://desolate-era.fandom.com/wiki/Ji_Ning",
            "note": "protagonist page shortcut",
        },
    ],
}


PROJECT_DETAIL_LINKS: dict[str, list[str]] = {
    "光脑武尊": [
        r"__NOVEL_DIR__\箱庭_Project_Source\CANON_FACTS_光脑武尊_FANWIKI_LEVEL.md",
        r"__NOVEL_DIR__\箱庭_Project_Source\CANON_FACTS_光脑武尊.md",
        r"__NOVEL_DIR__\箱庭_Project_Source\STORY_USE_光脑武尊.md",
    ],
    "破庙有神仙": [
        r"__NOVEL_DIR__\箱庭_Project_Source\CANON_FACTS_破庙有神仙.md",
        r"__NOVEL_DIR__\箱庭_Project_Source\STORY_USE_破庙有神仙.md",
    ],
    "星河大帝": [
        r"__NOVEL_DIR__\吞噬星空_星河大帝_Project_Source\CANON_FACT_SORTING.md",
    ],
    "吞噬星空": [
        r"__NOVEL_DIR__\吞噬星空_星河大帝_Project_Source\CANON_FACT_SORTING.md",
    ],
    "龙蛇演义": [
        r"__NOVEL_DIR__\吞噬星空_星河大帝_Project_Source\CANON_FACT_SORTING.md",
    ],
    "九鼎记": [
        r"__NOVEL_DIR__\吞噬星空_星河大帝_Project_Source\CANON_FACT_SORTING.md",
    ],
    "高天之上": [
        r"__NOVEL_DIR__\高天之上_Project_Source\STORY_BIBLE.md",
        r"__NOVEL_DIR__\高天之上_Project_Source\CANON_SOURCE_SORTING.md",
    ],
}


@dataclass
class SourceFile:
    path: Path
    rel: str
    title: str
    ext: str
    size: int
    hash12: str
    page_count: int | None = None
    sample_chars: int = 0
    sample_text: str = ""
    read_status: str = "PENDING"


@dataclass
class TitleGroup:
    title: str
    files: list[SourceFile] = field(default_factory=list)
    sample_text: str = ""
    term_counts: dict[str, dict[str, int]] = field(default_factory=dict)
    chapter_markers: list[str] = field(default_factory=list)
    wiki_links: list[dict[str, str]] = field(default_factory=list)
    project_links: list[str] = field(default_factory=list)


def sha256_first12(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().upper()[:12]


def normalize_title(path: Path, root: Path) -> str:
    name = path.stem
    name = re.sub(r"\s*\(\d+\)$", "", name)
    name = re.sub(r"\s*\[\S*校对\S*\]\s*", "", name)
    name = re.sub(r"_CIZIWU\.COM.*$", "", name, flags=re.I)
    name = re.sub(r"^提取自", "", name)
    name = re.sub(r"作者[:：].*$", "", name)
    name = name.strip()
    if name.startswith("《") and "》" in name:
        name = name[1 : name.index("》")]
    name = name.strip(" 《》[]【】")
    if name == "遮天（精校版）":
        name = "遮天"
    if name == "story_bible":
        return "_support_story_bible"
    return name or path.parent.name


def read_text_file(path: Path, max_chars: int = 300_000) -> tuple[str, str]:
    data = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "gb18030", "big5"):
        try:
            text = data.decode(enc)
            if len(text) > max_chars:
                head = text[: max_chars // 2]
                tail = text[-max_chars // 2 :]
                text = head + "\n\n[...middle omitted in automatic sample...]\n\n" + tail
            return text, f"TEXT_OK_{enc}"
        except UnicodeDecodeError:
            continue
    return data[:max_chars].decode("utf-8", errors="replace"), "TEXT_REPLACEMENT_DECODE"


def sample_pdf(path: Path, pages_each: int = 2, max_chars: int = 80_000) -> tuple[str, str, int | None]:
    if PdfReader is None:
        return "", "PDF_SKIPPED_NO_PYPDF", None
    try:
        reader = PdfReader(str(path))
        n = len(reader.pages)
        indices = set(range(min(pages_each, n)))
        mid = n // 2
        mid_radius = max(1, pages_each // 2)
        indices.update(range(max(0, mid - mid_radius), min(n, mid + mid_radius + 1)))
        indices.update(range(max(0, n - pages_each), n))
        chunks: list[str] = []
        for idx in sorted(indices):
            try:
                txt = reader.pages[idx].extract_text() or ""
            except Exception as exc:  # pragma: no cover
                txt = f"\n[PAGE {idx + 1} EXTRACT_ERROR: {exc}]\n"
            if txt.strip():
                chunks.append(f"\n\n--- PDF_SAMPLE_PAGE {idx + 1}/{n} ---\n{txt}")
            if sum(len(c) for c in chunks) >= max_chars:
                break
        text = "\n".join(chunks)
        return text[:max_chars], f"PDF_SAMPLE_OK_{len(chunks)}_EXTRACTED_OF_{len(indices)}_SELECTED_PAGES", n
    except Exception as exc:
        return "", f"PDF_SAMPLE_ERROR_{type(exc).__name__}: {exc}", None


def chapter_markers(text: str, limit: int = 16) -> list[str]:
    patterns = [
        r"第\s*[0-9一二三四五六七八九十百千万零〇两]+\s*[章节卷部集]",
        r"Chapter\s+\d+",
        r"Book\s+\d+",
    ]
    found: list[str] = []
    for pat in patterns:
        for m in re.finditer(pat, text, flags=re.I):
            v = re.sub(r"\s+", " ", m.group(0)).strip()
            if v not in found:
                found.append(v)
            if len(found) >= limit:
                return found
    return found


def count_terms(text: str) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for category, terms in TERM_CATEGORIES.items():
        counts = {term: text.count(term) for term in terms}
        counts = {k: v for k, v in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])) if v}
        out[category] = counts
    return out


def title_slug(title: str) -> str:
    slug = re.sub(r"[\\/:*?\"<>|\s]+", "_", title).strip("_")
    return slug or "untitled"


def md_escape(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def top_terms(term_counts: dict[str, dict[str, int]], n: int = 8) -> list[tuple[str, int, str]]:
    rows: list[tuple[str, int, str]] = []
    for category, counts in term_counts.items():
        for term, count in counts.items():
            rows.append((term, count, category))
    rows.sort(key=lambda row: (-row[1], row[0]))
    return rows[:n]


def infer_lanes(term_counts: dict[str, dict[str, int]]) -> list[str]:
    score = {category: sum(counts.values()) for category, counts in term_counts.items()}
    lanes: list[str] = []
    if score.get("tech_system", 0) >= 15 and score.get("world_scope", 0) >= 15:
        lanes.append("science/technology + large-world setting")
    if score.get("power_system", 0) >= 20:
        lanes.append("explicit cultivation/power-system source")
    if score.get("polity_faction", 0) >= 15:
        lanes.append("institution/faction/polity-heavy source")
    if score.get("species_ecology", 0) >= 12:
        lanes.append("nonhuman/supernatural ecology source")
    if score.get("story_structure", 0) >= 12:
        lanes.append("timeline/event/plot-structure-heavy source")
    if not lanes:
        lanes.append("needs deeper manual extraction for lane assignment")
    return lanes


def write_dossier(out_dir: Path, group: TitleGroup) -> Path:
    slug = title_slug(group.title)
    path = out_dir / "dossiers" / f"{slug}.md"
    rows = top_terms(group.term_counts)
    lanes = infer_lanes(group.term_counts)
    wiki_status = "INTERNET_WIKI_FOUND" if group.wiki_links else "NO_FAN_WIKI_LINK_FOUND_IN_FIRST_PASS"
    project_status = "PROJECT_DETAIL_LINKED" if group.project_links else "NO_EXISTING_PROJECT_DETAIL_LINKED"
    detail_status = "AUTO_FANWIKI_STARTER"
    if group.title in {"光脑武尊", "破庙有神仙"}:
        detail_status = "HAS_PROJECT_FANWIKI_DETAIL"
    elif group.wiki_links:
        detail_status = "LOCAL_STARTER_PLUS_INTERNET_WIKI_SHORTCUT"

    content: list[str] = []
    content.append(f"# {group.title} Fan-Wiki-Level Canon Sorting")
    content.append("")
    content.append(f"Status: `{detail_status}`")
    content.append("")
    content.append(f"Internet wiki status: `{wiki_status}`")
    content.append("")
    content.append(f"Existing project detail status: `{project_status}`")
    content.append("")
    content.append("Authority rule: local PDFs/TXT are primary canon; internet fan wikis are shortcuts/reference only.")
    content.append("")
    content.append("## 1) Source Files")
    content.append("")
    content.append("| File | Type | Bytes | SHA-256 first 12 | Pages/status |")
    content.append("|---|---:|---:|---|---|")
    for sf in sorted(group.files, key=lambda f: f.rel):
        pages = f"{sf.page_count} pages; {sf.read_status}" if sf.page_count is not None else sf.read_status
        content.append(f"| `{md_escape(sf.rel)}` | `{sf.ext}` | {sf.size:,} | `{sf.hash12}` | {md_escape(pages)} |")
    content.append("")

    content.append("## 2) Internet Fan-Wiki Shortcuts")
    content.append("")
    if group.wiki_links:
        for link in group.wiki_links:
            content.append(f"- [{link['label']}]({link['url']}) - {link['note']}")
    else:
        content.append("- No fandom/fan-wiki shortcut confirmed in first pass. Keep local source as the only authority until a later search finds one.")
    content.append("")

    content.append("## 3) Existing Project Detail Links")
    content.append("")
    if group.project_links:
        for link in group.project_links:
            content.append(f"- `{link}`")
    else:
        content.append("- None linked in first pass.")
    content.append("")

    content.append("## 4) Auto-Detected Setting Lanes")
    content.append("")
    for lane in lanes:
        content.append(f"- {lane}")
    content.append("")
    content.append("Top signal terms from sampled local text:")
    content.append("")
    content.append("| Term | Count in sample | Category |")
    content.append("|---|---:|---|")
    for term, count, category in rows:
        content.append(f"| `{term}` | {count} | `{category}` |")
    if not rows:
        content.append("| _none_ | 0 | `sample too sparse` |")
    content.append("")

    content.append("## 5) Timeline / Arc Sorting")
    content.append("")
    content.append("First-pass rule:")
    content.append("")
    content.append("- Treat continuation PDFs marked `(1)`, `(2)`, etc. as later source segments unless project files prove they are duplicates.")
    content.append("- Do not import endgame facts into early arcs without a chapter/index gate.")
    content.append("- If this title already has project-specific canon files, those files outrank this automatic starter.")
    content.append("")
    if group.chapter_markers:
        content.append("Sampled chapter markers:")
        content.append("")
        for marker in group.chapter_markers[:16]:
            content.append(f"- `{marker}`")
    else:
        content.append("No reliable chapter markers found in the automatic sample.")
    content.append("")

    content.append("## 6) Power / Tech / Combat Level Sorting")
    content.append("")
    content.append("Use the term signals above to route the source before deep manual extraction:")
    content.append("")
    content.append("- High `power_system` signals mean extract rank ladders, breakthrough rules, cultivation resources, and protagonist exceptions first.")
    content.append("- High `tech_system` signals mean extract infrastructure, weapons, networks, vehicles, AI/data systems, and science limits first.")
    content.append("- High `polity_faction` signals mean extract states, factions, armies, companies, religions, sects, and governance rules first.")
    content.append("- High `species_ecology` signals mean extract races, monsters, ghosts, gods, soul-life ecology, and nonhuman social structures first.")
    content.append("- High `world_scope` signals mean extract cosmology, planets/worlds, planes/dimensions, and travel constraints first.")
    content.append("")

    content.append("## 7) Factions / Allies / Enemies")
    content.append("")
    content.append("First-pass extraction needed:")
    content.append("")
    content.append("- protagonist-side institutions and allies")
    content.append("- hostile factions and old enemies")
    content.append("- neutral institutions, trade networks, exam systems, or cosmic authorities")
    content.append("- source-local terms that should not be collapsed into another project's equivalent")
    content.append("")

    content.append("## 8) Fan-Wiki Detail TODO")
    content.append("")
    content.append("For a full manual/fan-wiki article, deepen these pages in order:")
    content.append("")
    content.append("1. `World And Cosmology`")
    content.append("2. `Power System And Rank Ladder`")
    content.append("3. `Technology / Infrastructure / Artifacts`")
    content.append("4. `Major Factions`")
    content.append("5. `Characters And Protagonist Exception Rules`")
    content.append("6. `Timeline And Arcs`")
    content.append("7. `Canon Conflicts / Do-Not-Miswrite`")
    content.append("")

    content.append("## 9) Anti-Retcon Guard")
    content.append("")
    content.append("- Do not treat internet wiki pages as primary canon.")
    content.append("- Do not merge similar terms across titles without a project gate.")
    content.append("- Do not assume root-folder PDFs with `(1)`, `(2)` are duplicates; many are continuations.")
    content.append("- Do not convert ranks into Little Garden `位数`, Stellaris tiers, or another source's ladder without a separate calibration.")
    content.append("- Do not silently promote this source into any project timeline; this pack is a library sorting layer.")
    content.append("")
    path.write_text("\n".join(content), encoding="utf-8")
    return path


def build(root: Path) -> dict[str, object]:
    out_dir = root / OUT_DIR_NAME
    (out_dir / "dossiers").mkdir(parents=True, exist_ok=True)
    (out_dir / "tools").mkdir(parents=True, exist_ok=True)

    files = [
        p
        for p in root.rglob("*")
        if p.is_file()
        and p.suffix.lower() in {".pdf", ".txt"}
        and OUT_DIR_NAME not in p.parts
    ]
    source_files: list[SourceFile] = []
    groups: dict[str, TitleGroup] = {}

    total_files = len(files)
    for index, path in enumerate(sorted(files, key=lambda p: str(p).lower()), start=1):
        rel = str(path.relative_to(root))
        print(f"[{index}/{total_files}] {rel}", flush=True)
        title = normalize_title(path, root)
        sf = SourceFile(
            path=path,
            rel=rel,
            title=title,
            ext=path.suffix.lower().lstrip("."),
            size=path.stat().st_size,
            hash12=sha256_first12(path),
        )
        if title == "_support_story_bible":
            sf.read_status = "SUPPORT_FILE_NOT_CANON_SOURCE"
        elif sf.ext == "txt":
            text, status = read_text_file(path)
            sf.sample_text = text
            sf.sample_chars = len(text)
            sf.read_status = status
        elif sf.ext == "pdf":
            text, status, page_count = sample_pdf(path)
            sf.sample_text = text
            sf.sample_chars = len(text)
            sf.read_status = status
            sf.page_count = page_count
        print(
            f"    status={sf.read_status}; title={sf.title}; pages={sf.page_count or '-'}; sample_chars={sf.sample_chars}",
            flush=True,
        )
        source_files.append(sf)
        groups.setdefault(title, TitleGroup(title=title)).files.append(sf)

    for title, group in groups.items():
        sample_text = "\n".join(sf.sample_text for sf in group.files if sf.sample_text)
        group.sample_text = sample_text
        group.term_counts = count_terms(sample_text)
        group.chapter_markers = chapter_markers(sample_text)
        group.wiki_links = WIKI_SHORTCUTS.get(title, [])
        group.project_links = PROJECT_DETAIL_LINKS.get(title, [])
        write_dossier(out_dir, group)

    write_readme(out_dir, root, groups, source_files)
    write_inventory(out_dir, root, source_files)
    write_ledger(out_dir, groups)
    write_wiki_shortcuts(out_dir, groups)
    write_status(out_dir, groups, source_files)

    summary = {
        "root": str(root),
        "out_dir": str(out_dir),
        "file_count": len(source_files),
        "pdf_count": sum(1 for f in source_files if f.ext == "pdf"),
        "txt_count": sum(1 for f in source_files if f.ext == "txt"),
        "title_count": len(groups),
        "wiki_found_titles": sorted(k for k, g in groups.items() if g.wiki_links),
    }
    (out_dir / "build_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def write_readme(out_dir: Path, root: Path, groups: dict[str, TitleGroup], source_files: list[SourceFile]) -> None:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    content = f"""# Web Novel Resource Fan-Wiki Canon Sorting

Generated: {now}

Source root: `{root}`

This is the library-wide sorting layer for every `.pdf` / `.txt` currently found under `Web Novel Resources`.

## Authority

- Local PDFs/TXT are primary canon.
- Internet fan wikis are shortcut/reference links only.
- Baike/Wikipedia-style pages are not treated as fan-wiki-level detail unless separately approved.
- This pack does not automatically import any source into an active project timeline.

## Coverage

- Source files inventoried: {len(source_files)}
- PDFs: {sum(1 for f in source_files if f.ext == "pdf")}
- TXTs: {sum(1 for f in source_files if f.ext == "txt")}
- Title groups: {len(groups)}

## Files

- `SOURCE_INVENTORY.md` - every PDF/TXT file, grouped by normalized title, with hash.
- `TITLE_LEDGER.md` - title-level routing and dossier links.
- `INTERNET_WIKI_SHORTCUTS.md` - fan-wiki shortcut links found in first web pass.
- `dossiers/` - per-title fan-wiki starter dossiers.
- `CURRENT_STATUS.md` - coverage and next-pass notes.

## Use Rule

For story writing or project promotion:

1. Open `TITLE_LEDGER.md`.
2. Open the title's dossier under `dossiers/`.
3. If the dossier links an existing project detail file, open that next.
4. Use the local source files as authority before importing facts into prose.
"""
    (out_dir / "README.md").write_text(content, encoding="utf-8")


def write_inventory(out_dir: Path, root: Path, source_files: list[SourceFile]) -> None:
    content = ["# Source Inventory", "", "| Title | File | Type | Bytes | SHA-256 first 12 | Pages/status |", "|---|---|---:|---:|---|---|"]
    for sf in sorted(source_files, key=lambda f: (f.title, f.rel)):
        pages = f"{sf.page_count} pages; {sf.read_status}" if sf.page_count is not None else sf.read_status
        content.append(f"| {md_escape(sf.title)} | `{md_escape(sf.rel)}` | `{sf.ext}` | {sf.size:,} | `{sf.hash12}` | {md_escape(pages)} |")
    (out_dir / "SOURCE_INVENTORY.md").write_text("\n".join(content), encoding="utf-8")


def write_ledger(out_dir: Path, groups: dict[str, TitleGroup]) -> None:
    content = ["# Title Ledger", "", "| Title | Files | Bytes | Wiki | Project detail | Dossier | Top lanes |", "|---|---:|---:|---|---|---|---|"]
    for title, group in sorted(groups.items(), key=lambda kv: kv[0]):
        total = sum(sf.size for sf in group.files)
        wiki = "FOUND" if group.wiki_links else "not found"
        project = "linked" if group.project_links else "none"
        lanes = "; ".join(infer_lanes(group.term_counts))
        dossier = f"dossiers/{title_slug(title)}.md"
        content.append(f"| {md_escape(title)} | {len(group.files)} | {total:,} | {wiki} | {project} | `{dossier}` | {md_escape(lanes)} |")
    (out_dir / "TITLE_LEDGER.md").write_text("\n".join(content), encoding="utf-8")


def write_wiki_shortcuts(out_dir: Path, groups: dict[str, TitleGroup]) -> None:
    content = ["# Internet Fan-Wiki Shortcuts", "", "These links were found in the first web pass. They are reference shortcuts only; local PDFs/TXT remain primary canon.", ""]
    for title, group in sorted(groups.items(), key=lambda kv: kv[0]):
        if not group.wiki_links:
            continue
        content.append(f"## {title}")
        content.append("")
        for link in group.wiki_links:
            content.append(f"- [{link['label']}]({link['url']}) - {link['note']}")
        content.append("")
    if len(content) <= 4:
        content.append("No internet fan-wiki shortcuts were attached in this pass.")
    (out_dir / "INTERNET_WIKI_SHORTCUTS.md").write_text("\n".join(content), encoding="utf-8")


def write_status(out_dir: Path, groups: dict[str, TitleGroup], source_files: list[SourceFile]) -> None:
    statuses = Counter(sf.read_status.split(":")[0] for sf in source_files)
    wiki_titles = [title for title, group in groups.items() if group.wiki_links]
    project_titles = [title for title, group in groups.items() if group.project_links]
    content = ["# Current Status", ""]
    content.append("## Coverage")
    content.append("")
    content.append(f"- Source files: {len(source_files)}")
    content.append(f"- Title groups: {len(groups)}")
    content.append(f"- Internet fan-wiki shortcuts attached: {len(wiki_titles)} titles")
    content.append(f"- Existing project detail links attached: {len(project_titles)} titles")
    content.append("")
    content.append("## Extraction Status Counts")
    content.append("")
    for status, count in sorted(statuses.items()):
        content.append(f"- `{status}`: {count}")
    content.append("")
    content.append("## Titles With Internet Fan-Wiki Shortcuts")
    content.append("")
    for title in sorted(wiki_titles):
        content.append(f"- {title}")
    if not wiki_titles:
        content.append("- none")
    content.append("")
    content.append("## Titles With Existing Project Detail Links")
    content.append("")
    for title in sorted(project_titles):
        content.append(f"- {title}")
    if not project_titles:
        content.append("- none")
    content.append("")
    content.append("## Next Deepening Pass")
    content.append("")
    content.append("Recommended order:")
    content.append("")
    content.append("1. Deepen titles already promoted in active projects.")
    content.append("2. Deepen titles with internet fan-wiki shortcuts because external terminology can speed verification.")
    content.append("3. Deepen remaining titles by local full-text extraction and manual canon sorting.")
    (out_dir / "CURRENT_STATUS.md").write_text("\n".join(content), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=str(ROOT_DEFAULT))
    args = parser.parse_args()
    summary = build(Path(args.root))
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

