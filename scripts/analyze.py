#!/usr/bin/env python3
"""Build the evidence-map analysis, static SVG figures, and browser data files."""

from __future__ import annotations

import csv
import json
from collections import Counter
from html import escape
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "papers.json"
DOCS_DATA = ROOT / "docs" / "data"
ASSETS = ROOT / "docs" / "assets"

THEMES = [
    ("pore", "孔隙与微生境", "#1f7a68"),
    ("cue", "微生物碳利用效率", "#d97706"),
    ("fixation", "CO₂ 固定与微生物源碳", "#2b6cb0"),
    ("stabilization", "有机碳稳定化", "#7c4d9e"),
]
THEME_SHORT = {
    "pore": "孔隙",
    "cue": "CUE",
    "fixation": "固定/残体",
    "stabilization": "稳定化",
}
EVIDENCE = [
    ("review_theory", "综述/理论", "#2f855a"),
    ("experiment", "实验/观测", "#d97706"),
    ("model_synthesis", "模型/定量综合", "#3c5f9e"),
]
EVIDENCE_LABEL = {key: label for key, label, _ in EVIDENCE}
JOURNAL_ABBR = {
    "Soil Biology and Biochemistry": "SBB",
    "Global Change Biology": "GCB",
    "Frontiers in Microbiology": "Front. Microbiol.",
    "Nature Communications": "Nat. Commun.",
    "Plant and Soil": "Plant Soil",
    "Nature Climate Change": "Nat. Clim. Change",
    "New Phytologist": "New Phytol.",
    "Nature Geoscience": "Nat. Geosci.",
}


def load_source() -> dict:
    return json.loads(SOURCE.read_text(encoding="utf-8"))


def count_themes(papers: list[dict]) -> list[dict]:
    counts = Counter(theme for paper in papers for theme in paper["themes"])
    total = len(papers)
    return [
        {
            "key": key,
            "label": label,
            "count": counts[key],
            "share": round(counts[key] / total, 4),
            "color": color,
        }
        for key, label, color in THEMES
    ]


def count_evidence(papers: list[dict]) -> list[dict]:
    counts = Counter(paper["evidence_type"] for paper in papers)
    total = len(papers)
    return [
        {
            "key": key,
            "label": label,
            "count": counts[key],
            "share": round(counts[key] / total, 4),
            "color": color,
        }
        for key, label, color in EVIDENCE
    ]


def build_crosswalk(papers: list[dict]) -> dict:
    keys = [key for key, _, _ in THEMES]
    matrix = {row: {column: 0 for column in keys} for row in keys}
    for paper in papers:
        for row in paper["themes"]:
            for column in paper["themes"]:
                matrix[row][column] += 1
    return matrix


def build_periods(papers: list[dict]) -> list[dict]:
    periods = [
        ("2002–2010", 2002, 2010),
        ("2011–2015", 2011, 2015),
        ("2016–2020", 2016, 2020),
        ("2021–2023", 2021, 2023),
    ]
    rows = []
    for label, start, end in periods:
        subset = [paper for paper in papers if start <= paper["year"] <= end]
        evidence = Counter(paper["evidence_type"] for paper in subset)
        rows.append(
            {
                "label": label,
                "start": start,
                "end": end,
                "total": len(subset),
                "evidence": {key: evidence[key] for key, _, _ in EVIDENCE},
            }
        )
    return rows


def build_analysis(data: dict) -> dict:
    papers = data["papers"]
    theme_counts = count_themes(papers)
    evidence_counts = count_evidence(papers)
    years = [paper["year"] for paper in papers]
    journals = Counter(paper["journal"] for paper in papers)
    dois = [paper["doi"].casefold() for paper in papers]
    return {
        "generated_for": data["verified_on"],
        "summary": {
            "total": len(papers),
            "doi_unique": len(set(dois)),
            "papers_with_doi": sum(bool(paper["doi"]) for paper in papers),
            "multi_theme": sum(len(paper["themes"]) > 1 for paper in papers),
            "earliest_year": min(years),
            "latest_year": max(years),
            "journal_count": len(journals),
        },
        "themes": theme_counts,
        "evidence_types": evidence_counts,
        "cross_theme": build_crosswalk(papers),
        "periods": build_periods(papers),
        "years": [
            {"year": year, "count": count}
            for year, count in sorted(Counter(years).items())
        ],
        "journals": [
            {"name": name, "count": count}
            for name, count in sorted(journals.items(), key=lambda item: (-item[1], item[0]))
        ],
        "definitions": {
            "theme_scope": "主题为多标签；一篇文献可同时讨论合成代谢、残体形成与长期稳定化。",
            "evidence_scope": "证据类型是按文章设计和题目范围标注的教学用粗分类，不替代系统评价或全文方法学审查。",
            "unit_of_analysis": "DOI 唯一的文献记录；计数反映本清单覆盖，不代表领域文献总体比例。",
        },
    }


def svg_frame(width: int, height: int, title: str, desc: str, body: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">
  <title id="title">{escape(title)}</title>
  <desc id="desc">{escape(desc)}</desc>
  <style>
    text {{ font-family: "Segoe UI", "Microsoft YaHei", Arial, sans-serif; fill: #1c2a24; }}
    .title {{ font-size: 22px; font-weight: 600; }}
    .subtitle {{ font-size: 13px; fill: #5b6d64; }}
    .label {{ font-size: 14px; }}
    .value {{ font-size: 13px; font-weight: 600; }}
    .grid {{ stroke: #dce5df; stroke-width: 1; }}
    .axis {{ stroke: #9fb2a7; stroke-width: 1; }}
  </style>
  <rect width="{width}" height="{height}" rx="18" fill="#f7faf8"/>
  {body}
</svg>
"""


def theme_svg(analysis: dict) -> str:
    width, height = 920, 430
    items = analysis["themes"]
    max_count = max(item["count"] for item in items)
    left, right, top, row_h = 245, 80, 108, 66
    plot_w = width - left - right
    ticks = list(range(0, max_count + 2, 2))
    body = [
        f'<text class="title" x="36" y="46">四类研究主题的文献覆盖</text>',
        f'<text class="subtitle" x="36" y="72">n = {analysis["summary"]["total"]}；允许一篇文章同时进入多个主题</text>',
    ]
    for tick in ticks:
        x = left + plot_w * tick / max(max_count, 1)
        body.append(f'<line class="grid" x1="{x:.1f}" y1="94" x2="{x:.1f}" y2="366"/>')
        body.append(f'<text class="subtitle" x="{x:.1f}" y="392" text-anchor="middle">{tick}</text>')
    body.append(f'<text class="subtitle" x="{left + plot_w / 2:.1f}" y="418" text-anchor="middle">文献数（篇）</text>')
    for index, item in enumerate(items):
        y = top + index * row_h
        bar_w = plot_w * item["count"] / max(max_count, 1)
        body.append(f'<text class="label" x="{left - 18}" y="{y + 26}" text-anchor="end">{escape(item["label"])}</text>')
        body.append(f'<rect x="{left}" y="{y}" width="{bar_w:.1f}" height="34" rx="6" fill="{item["color"]}"/>')
        body.append(f'<text class="value" x="{left + bar_w + 12:.1f}" y="{y + 23}">{item["count"]} 篇</text>')
    desc = "；".join(f'{item["label"]} {item["count"]} 篇' for item in items)
    return svg_frame(width, height, "四类研究主题的文献覆盖", desc, "\n  ".join(body))


def crosswalk_svg(analysis: dict) -> str:
    width, height = 920, 660
    keys = [key for key, _, _ in THEMES]
    matrix = analysis["cross_theme"]
    colors = {key: color for key, _, color in THEMES}
    cell, x0, y0 = 112, 220, 146
    max_value = max(matrix[row][column] for row in keys for column in keys)
    body = [
        '<text class="title" x="36" y="46">主题交叉矩阵</text>',
        '<text class="subtitle" x="36" y="72">每个单元格表示同时带有对应主题标签的文献数；对角线为主题覆盖量</text>',
    ]
    for col_index, column in enumerate(keys):
        x = x0 + col_index * cell + cell / 2
        body.append(f'<text class="label" x="{x:.1f}" y="122" text-anchor="middle">{escape(THEME_SHORT[column])}</text>')
    for row_index, row in enumerate(keys):
        y = y0 + row_index * cell
        body.append(f'<text class="label" x="{x0 - 18}" y="{y + cell / 2 + 5:.1f}" text-anchor="end">{escape(THEME_SHORT[row])}</text>')
        for col_index, column in enumerate(keys):
            value = matrix[row][column]
            x = x0 + col_index * cell
            opacity = 0.12 + 0.68 * (value / max(max_value, 1))
            fill = colors[row] if row == column else colors[column]
            text_fill = "#ffffff" if opacity >= 0.52 else "#1c2a24"
            body.append(f'<rect x="{x}" y="{y}" width="{cell - 8}" height="{cell - 8}" rx="12" fill="{fill}" fill-opacity="{opacity:.2f}"/>')
            body.append(f'<text x="{x + (cell - 8) / 2:.1f}" y="{y + (cell - 8) / 2 + 6:.1f}" text-anchor="middle" style="font-size:20px;font-weight:600" fill="{text_fill}">{value}</text>')
    body.append('<text class="subtitle" x="36" y="636">读法：行、列表示概念交集；对角线数字等于该主题的文献覆盖数。</text>')
    desc = "；".join(
        f"{THEME_SHORT[row]}与{THEME_SHORT[column]}交叉为{matrix[row][column]}篇"
        for row in keys
        for column in keys
        if row != column and matrix[row][column]
    )
    return svg_frame(width, height, "四类研究主题的交叉覆盖", desc, "\n  ".join(body))


def timeline_svg(analysis: dict) -> str:
    width, height = 920, 440
    periods = analysis["periods"]
    max_total = max(period["total"] for period in periods)
    y_top = max_total + 1
    left, right, top, bottom = 88, 36, 132, 398
    plot_h = bottom - top
    slot_w = (width - left - right) / len(periods)
    bar_w = 96
    body = [
        '<text class="title" x="36" y="46">证据类型的时间分布</text>',
        f'<text class="subtitle" x="36" y="72">按发表时段堆叠；n = {analysis["summary"]["total"]}，以 DOI 文献记录为单位</text>',
    ]
    for tick in range(0, y_top + 1):
        y = bottom - plot_h * tick / y_top
        body.append(f'<line class="grid" x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}"/>')
        body.append(f'<text class="subtitle" x="{left - 14}" y="{y + 4:.1f}" text-anchor="end">{tick}</text>')
    body.append(f'<line class="axis" x1="{left}" y1="{bottom}" x2="{width - right}" y2="{bottom}"/>')
    body.append(f'<text class="subtitle" x="28" y="{(top + bottom) / 2:.1f}" transform="rotate(-90 28 {(top + bottom) / 2:.1f})" text-anchor="middle">文献数（篇）</text>')
    color_map = {key: color for key, _, color in EVIDENCE}
    for index, period in enumerate(periods):
        center = left + slot_w * (index + 0.5)
        x = center - bar_w / 2
        cursor = bottom
        for key, _, _ in reversed(EVIDENCE):
            count = period["evidence"][key]
            if not count:
                continue
            h = plot_h * count / y_top
            cursor -= h
            body.append(f'<rect x="{x:.1f}" y="{cursor:.1f}" width="{bar_w}" height="{h:.1f}" fill="{color_map[key]}"/>')
        body.append(f'<text class="value" x="{center:.1f}" y="{cursor - 10:.1f}" text-anchor="middle">{period["total"]} 篇</text>')
        body.append(f'<text class="label" x="{center:.1f}" y="424" text-anchor="middle">{escape(period["label"])}</text>')
    legend_x = left
    for key, label, color in EVIDENCE:
        body.append(f'<rect x="{legend_x}" y="86" width="16" height="16" rx="4" fill="{color}"/>')
        body.append(f'<text class="subtitle" x="{legend_x + 23}" y="99">{escape(label)}</text>')
        legend_x += 172
    desc = "；".join(
        f'{period["label"]}共{period["total"]}篇' for period in periods
    )
    return svg_frame(width, height, "证据类型的时间分布", desc, "\n  ".join(body))


def write_csv(papers: list[dict], destination: Path) -> None:
    fields = [
        "id",
        "authors",
        "first_author",
        "year",
        "title",
        "journal",
        "doi",
        "themes",
        "evidence_type",
        "focus",
        "translation_notes",
    ]
    with destination.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for paper in papers:
            row = {field: paper[field] for field in fields}
            row["themes"] = ";".join(paper["themes"])
            row["translation_notes"] = ";".join(paper["translation_notes"])
            writer.writerow(row)


def main() -> None:
    DOCS_DATA.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)
    data = load_source()
    papers = data["papers"]
    if len(papers) != 22:
        raise SystemExit(f"Expected 22 records, found {len(papers)}")
    if len({paper["id"] for paper in papers}) != len(papers):
        raise SystemExit("Paper IDs must be unique")
    if len({paper["doi"].casefold() for paper in papers}) != len(papers):
        raise SystemExit("DOIs must be unique")

    analysis = build_analysis(data)
    payload = {"analysis": analysis, "papers": papers, "meta": {
        "verified_on": data["verified_on"],
        "verification_method": data["verification_method"],
        "scope_note": data["scope_note"],
    }}

    (DOCS_DATA / "analysis.json").write_text(
        json.dumps(analysis, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (DOCS_DATA / "papers.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    js_payload = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    (DOCS_DATA / "study-data.js").write_text(
        f"window.STUDY_DATA = {js_payload};\n", encoding="utf-8"
    )
    write_csv(papers, DOCS_DATA / "papers.csv")

    (ASSETS / "theme-coverage.svg").write_text(theme_svg(analysis), encoding="utf-8")
    (ASSETS / "theme-crosswalk.svg").write_text(crosswalk_svg(analysis), encoding="utf-8")
    (ASSETS / "evidence-timeline.svg").write_text(timeline_svg(analysis), encoding="utf-8")

    print(
        json.dumps(
            {
                "papers": analysis["summary"]["total"],
                "multi_theme": analysis["summary"]["multi_theme"],
                "themes": {item["key"]: item["count"] for item in analysis["themes"]},
                "evidence": {
                    item["key"]: item["count"] for item in analysis["evidence_types"]
                },
                "outputs": [
                    "docs/data/analysis.json",
                    "docs/data/papers.json",
                    "docs/data/papers.csv",
                    "docs/data/study-data.js",
                    "docs/assets/theme-coverage.svg",
                    "docs/assets/theme-crosswalk.svg",
                    "docs/assets/evidence-timeline.svg",
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
