#!/usr/bin/env python3
"""Deterministic checks for evidence-faithful soil-carbon translations.

Usage:
    python audit_translation.py source.txt translation.txt
    python audit_translation.py source.txt translation.txt --json --strict

The report is a reviewer aid, not an automated translation-quality verdict.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable


SCRIPT_DIGITS = str.maketrans(
    {
        "₀": "0",
        "₁": "1",
        "₂": "2",
        "₃": "3",
        "₄": "4",
        "₅": "5",
        "₆": "6",
        "₇": "7",
        "₈": "8",
        "₉": "9",
        "⁰": "0",
        "¹": "1",
        "²": "2",
        "³": "3",
        "⁴": "4",
        "⁵": "5",
        "⁶": "6",
        "⁷": "7",
        "⁸": "8",
        "⁹": "9",
        "⁺": "+",
        "⁻": "-",
        "−": "-",
        "–": "-",
        "—": "-",
        "µ": "μ",
        "\u00a0": " ",
        "\u202f": " ",
    }
)


@dataclass(frozen=True)
class Finding:
    severity: str
    code: str
    message: str
    source_evidence: str = ""
    translation_evidence: str = ""


def normalize(text: str) -> str:
    return text.translate(SCRIPT_DIGITS)


def compact(text: str, limit: int = 100) -> str:
    value = re.sub(r"\s+", " ", text).strip()
    return value if len(value) <= limit else value[: limit - 1] + "…"


def context(text: str, needle: str, radius: int = 45) -> str:
    index = text.casefold().find(needle.casefold())
    if index < 0:
        return ""
    return compact(text[max(0, index - radius) : index + len(needle) + radius], 140)


def add_multiset_findings(
    findings: list[Finding],
    source_tokens: Counter[str],
    target_tokens: Counter[str],
    *,
    code: str,
    label: str,
    missing_severity: str,
    extra_severity: str,
    source_text: str,
    target_text: str,
) -> None:
    for token, count in sorted((source_tokens - target_tokens).items()):
        findings.append(
            Finding(
                missing_severity,
                f"{code}_missing",
                f"译文缺少 {count} 处{label}：{token}",
                context(source_text, token),
                "",
            )
        )
    for token, count in sorted((target_tokens - source_tokens).items()):
        findings.append(
            Finding(
                extra_severity,
                f"{code}_extra",
                f"译文多出 {count} 处{label}：{token}",
                "",
                context(target_text, token),
            )
        )


def extract_numbers(text: str) -> Counter[str]:
    # Unicode scripts are normalised first so CO₂ and CO2 compare equally.
    value = normalize(re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))", "", text))
    pattern = re.compile(
        r"(?<![\w])[-+]?(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)(?:[eE][-+]?\d+)?%?"
    )
    tokens = []
    for token in pattern.findall(value):
        if token.endswith("%"):
            token = token[:-1]
        if token.startswith("+"):
            token = token[1:]
        if re.fullmatch(r"-0+(?:\.0+)?", token):
            token = token[1:]
        tokens.append(token)
    return Counter(tokens)


def extract_units(text: str) -> Counter[str]:
    value = normalize(text)
    unit_pattern = re.compile(
        r"(?<![A-Za-z])(?:"
        r"%|‰|°C|"
        r"(?:fg|pg|ng|μg|mg|kg|Mg|Gg|Tg|Pg|Gt|g)"
        r"(?:\s*(?:C|N|P))?"
        r"(?:\s*(?:kg|g|m|L|ha)(?:[-−]?[123])?)?|"
        r"(?:kmol|mmol|μmol|mol|km|mm|cm|μm|nm|km|mL|mL|μL|ha|yr|years?|days?|hours?|min|sec|s)"
        r"(?:\s*(?:[-−]?[123]))?|"
        r"m[-−]?[123]"
        r")(?![A-Za-z])",
        re.IGNORECASE,
    )
    tokens = []
    for raw in unit_pattern.findall(value):
        token = re.sub(r"\s+", "", raw)
        token = token.replace("−", "-")
        if token.endswith("s") and token[:-1] in {"year", "day", "hour"}:
            token = token[:-1]
        tokens.append(token)
    return Counter(tokens)


def extract_references(text: str) -> Counter[str]:
    tokens: list[str] = []
    for doi in re.findall(r"10\.\d{4,9}/[-._;()/:A-Z0-9]+", text, flags=re.IGNORECASE):
        tokens.append("doi:" + doi.rstrip(".,;)").casefold())
    for bracket in re.findall(r"\[\s*\d+(?:\s*[-–,]\s*\d+)*\s*\]", text):
        tokens.append("ref:" + re.sub(r"\s+", "", bracket).replace("–", "-"))
    for citation in re.findall(
        r"\((?![^()]*(?:Fig|Table|图|表|Eq|式))[^()]{0,90}"
        r"(?:19|20)\d{2}[a-z]?[^()]{0,25}\)",
        text,
        flags=re.IGNORECASE,
    ):
        tokens.append("author-year:" + re.sub(r"\s+", "", citation).casefold())
    for citation in re.findall(
        r"\b[A-Z][A-Za-zÀ-ÖØ-öø-ÿ'’-]{2,}"
        r"(?:\s+et\s+al\.)?(?:\s*(?:&|and)\s*[A-Z][A-Za-zÀ-ÖØ-öø-ÿ'’-]{2,})?"
        r"\s*,?\s*(?:19|20)\d{2}\b",
        text,
    ):
        tokens.append("author-year:" + re.sub(r"\s+", "", citation).casefold())
    return Counter(tokens)


def extract_locators(text: str) -> Counter[str]:
    tokens: list[str] = []
    rules = [
        (r"\b(?:Supplementary\s+)?(?:Fig(?:ure)?\.?|图)\s*(S?\d+[A-Za-z]?)", "figure"),
        (r"\b(?:Supplementary\s+)?Table\s*(S?\d+[A-Za-z]?)", "table-en"),
        (r"表\s*(S?\d+[A-Za-z]?)", "table-zh"),
        (r"\b(?:Eq(?:uation)?\.?|式)\s*\(?(\d+[A-Za-z]?)\)?", "equation"),
        (r"\b(?:Section|Sect\.|章节?)\s*(\d+(?:\.\d+)*)", "section"),
    ]
    for pattern, label in rules:
        for match in re.finditer(pattern, text, flags=re.IGNORECASE):
            value = match.group(1).casefold()
            kind = "table" if label.startswith("table") else label
            tokens.append(f"{kind}:{value}")
    return Counter(tokens)


def extract_markers(text: str) -> Counter[str]:
    value = normalize(text)
    patterns = [
        r"(?<![A-Za-z])(?:δ|Δ)?1[3458][CN](?![A-Za-z])",
        r"(?<![A-Za-z])(?:CO2|CH4|N2O|O2|H2O)(?![A-Za-z0-9])",
        r"(?<![A-Za-z])(?:C:N|Q10|R2)(?![A-Za-z0-9])",
    ]
    tokens = []
    for pattern in patterns:
        tokens.extend(match.upper() for match in re.findall(pattern, value, flags=re.IGNORECASE))
    return Counter(tokens)


def extract_statistics(text: str) -> Counter[str]:
    value = normalize(text)
    tokens: list[str] = []
    patterns = [
        r"\b(?:p|n|r|F|t|df)\s*(?:=|<|>|≤|≥|⩽|⩾)\s*[-+]?\d+(?:\.\d+)?",
        r"\b(?:R2|R²)\s*(?:=|<|>|≤|≥)\s*[-+]?\d*(?:\.\d+)?",
        r"\b(?:95|90|99)\s*%\s*(?:CI|credible\s+interval)\b",
        r"\b(?:SD|SE|SEM|CI)\b",
    ]
    for pattern in patterns:
        for match in re.findall(pattern, value, flags=re.IGNORECASE):
            token = re.sub(r"\s+", "", match).replace("²", "2").casefold()
            tokens.append(token)
    return Counter(tokens)


def has_any(text: str, pattern: str) -> bool:
    return re.search(pattern, text, flags=re.IGNORECASE) is not None


def first_match(text: str, pattern: str) -> str:
    match = re.search(pattern, text, flags=re.IGNORECASE)
    return context(text, match.group(0)) if match else ""


def concept_findings(source: str, target: str) -> list[Finding]:
    findings: list[Finding] = []

    def add(
        severity: str,
        code: str,
        message: str,
        source_pattern: str = "",
        target_pattern: str = "",
    ) -> None:
        findings.append(
            Finding(
                severity,
                code,
                message,
                first_match(source, source_pattern) if source_pattern else "",
                first_match(target, target_pattern) if target_pattern else "",
            )
        )

    source_cue = has_any(source, r"\b(?:CUE|carbon[-\s]?use efficiency)\b")
    source_fix = has_any(source, r"\b(?:CO2|carbon)\s+fixation\b|(?:\bCO2\b).*?\bfix")
    source_seq = has_any(source, r"\bcarbon sequestration\b|\bsequester(?:ed|ing|s|ation)\b")

    if source_cue and not has_any(target, r"碳利用效率|碳利用率"):
        add(
            "critical",
            "cue_not_rendered",
            "原文含有 CUE，但译文未出现“碳利用效率/碳利用率”。",
            r"\b(?:CUE|carbon[-\s]?use efficiency)\b",
        )
    if source_cue and not source_fix and not source_seq and has_any(
        target, r"碳固定|CO2\s*固定|碳固存|固碳"
    ):
        add(
            "critical",
            "cue_to_fixation_or_sequestration",
            "原文只涉及 CUE，译文却出现碳固定/固碳；请确认未把 CUE 译成另一过程。",
            r"\b(?:CUE|carbon[-\s]?use efficiency)\b",
            r"碳固定|CO2\s*固定|碳固存|固碳",
        )
    if source_fix and not source_cue and not has_any(target, r"碳固定|CO2\s*固定|固定"):
        add(
            "critical",
            "fixation_not_rendered",
            "原文含有 carbon/CO2 fixation，但译文未出现“碳固定/CO2 固定/固定”。",
            r"\b(?:CO2|carbon)\s+fixation\b",
        )
    if source_seq and not has_any(target, r"固存|固碳|封存"):
        add(
            "high",
            "sequestration_not_rendered",
            "原文含有 carbon sequestration，但译文未出现“碳固存/固碳/封存”。",
            r"carbon sequestration|\bsequester\w+\b",
        )
    if has_any(source, r"\bpore diameter\b|\bdiameter\b") and not has_any(
        target, r"直径|孔径"
    ) and has_any(target, r"半径"):
        add(
            "critical",
            "diameter_to_radius",
            "原文写 diameter，译文似乎改成了 radius（半径）。",
            r"\b(?:pore\s+)?diameter\b",
            r"半径",
        )
    if has_any(source, r"\b(?:pore\s+)?radius\b") and not has_any(
        target, r"半径"
    ) and has_any(target, r"直径|孔径"):
        add(
            "high",
            "radius_to_diameter",
            "原文写 radius，译文似乎改成了 diameter（直径）。",
            r"\b(?:pore\s+)?radius\b",
            r"直径|孔径",
        )
    if has_any(source, r"\bpersistence\b") and not has_any(
        target, r"持久|长期保存|长期存在"
    ) and has_any(target, r"稳定"):
        add(
            "medium",
            "persistence_to_stability",
            "原文写 persistence；译文若只用“稳定”，请确认没有把“持久性”压成“稳定性”。",
            r"\bpersistence\b",
            r"稳定",
        )
    if has_any(source, r"\bstabilization\b") and not has_any(
        target, r"稳定化|稳定作用|稳定机制"
    ):
        add(
            "medium",
            "stabilization_not_rendered",
            "原文写 stabilization；译文未出现“稳定化/稳定作用/稳定机制”。",
            r"\bstabilization\b",
        )
    if has_any(source, r"\brecalcitrance\b") and not has_any(
        target, r"抗分解|难分解|抗降解|难降解"
    ):
        add(
            "medium",
            "recalcitrance_not_rendered",
            "原文写 recalcitrance；译文未出现“抗分解/难分解/抗降解”。",
            r"\brecalcitrance\b",
        )
    return findings


def evidence_findings(source: str, target: str) -> list[Finding]:
    findings: list[Finding] = []

    def add(severity: str, code: str, message: str, source_pattern: str, target_pattern: str) -> None:
        findings.append(
            Finding(
                severity,
                code,
                message,
                first_match(source, source_pattern),
                first_match(target, target_pattern),
            )
        )

    association_pattern = (
        r"\b(?:associated|association|correlated|correlation|linked)\b.{0,35}"
        r"\b(?:with|to|between)\b|\bassociated\s+with\b|\bcorrelated\s+with\b"
    )
    if has_any(source, association_pattern) and has_any(
        target, r"导致|造成|引起|决定了?|驱动了?|促进了?|推动|证明|证实"
    ):
        add(
            "high",
            "association_upgraded",
            "原文使用相关/关联措辞；译文出现明确因果或“证明/证实”，需核对是否升级证据。",
            association_pattern,
            r"导致|造成|引起|决定了?|驱动了?|促进了?|推动|证明|证实",
        )

    consistent_pattern = r"\b(?:consistent|compatible|in\s+line)\s+with\b|\bconsistent\s+with\b"
    if has_any(source, consistent_pattern) and has_any(target, r"证明|证实|必然"):
        add(
            "high",
            "consistency_upgraded",
            "原文为 consistent/compatible with，译文不应无依据升级为“证明/证实”。",
            consistent_pattern,
            r"证明|证实|必然",
        )

    suggestion_pattern = r"\b(?:suggest|suggests|suggested|indicate|indicates|indicated)\b"
    if has_any(source, suggestion_pattern) and has_any(target, r"证明|证实"):
        add(
            "high",
            "suggestion_upgraded",
            "原文 suggest/indicate 通常译“提示/表明”；译文“证明/证实”可能过强。",
            suggestion_pattern,
            r"证明|证实",
        )

    uncertainty_pattern = (
        r"\b(?:may|might|could|possibly|uncertain|uncertainty|likely|probably)\b"
    )
    if has_any(source, uncertainty_pattern) and has_any(
        target, r"必然|一定|毫无疑问|完全证明|明确证明|已经证实"
    ):
        add(
            "high",
            "uncertainty_removed",
            "原文含不确定性或情态词，译文出现确定性表述；请恢复可能性边界。",
            uncertainty_pattern,
            r"必然|一定|毫无疑问|完全证明|明确证明|已经证实",
        )

    if has_any(source, r"\btended\s+to\b") and has_any(
        target, r"显著(?:增加|降低|升高|下降|提高)|显著地"
    ):
        add(
            "high",
            "trend_upgraded_to_significance",
            "原文为 tended to（趋势），译文写成统计显著；除非另有检验依据，否则应改为“呈现……趋势”。",
            r"\btended\s+to\b",
            r"显著(?:增加|降低|升高|下降|提高)|显著地",
        )
    return findings


def audit(source: str, target: str) -> list[Finding]:
    findings: list[Finding] = []
    specs: Iterable[tuple[Counter[str], Counter[str], str, str, str, str]] = [
        (extract_numbers(source), extract_numbers(target), "number", "数字", "high", "medium"),
        (extract_units(source), extract_units(target), "unit", "单位", "high", "medium"),
        (extract_references(source), extract_references(target), "reference", "引文", "high", "medium"),
        (extract_locators(source), extract_locators(target), "locator", "图表/公式定位", "medium", "medium"),
        (extract_markers(source), extract_markers(target), "marker", "同位素/化学式/参数记号", "high", "medium"),
        (extract_statistics(source), extract_statistics(target), "statistic", "统计记号", "high", "medium"),
    ]
    for src, dst, code, label, missing_sev, extra_sev in specs:
        add_multiset_findings(
            findings,
            src,
            dst,
            code=code,
            label=label,
            missing_severity=missing_sev,
            extra_severity=extra_sev,
            source_text=source,
            target_text=target,
        )
    findings.extend(concept_findings(source, target))
    findings.extend(evidence_findings(source, target))
    rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    return sorted(findings, key=lambda item: (rank[item.severity], item.code, item.message))


def render_markdown(findings: list[Finding], source_name: str, target_name: str) -> str:
    counts = Counter(item.severity for item in findings)
    lines = [
        "# 学术译文确定性审计报告",
        "",
        f"- 源文件：`{source_name}`",
        f"- 译文文件：`{target_name}`",
        "- 结果："
        + (
            "未发现脚本可检测的冲突。"
            if not findings
            else f"critical {counts['critical']}；high {counts['high']}；medium {counts['medium']}；low {counts['low']}"
        ),
        "",
        "> 本报告只核对可机械比较的记号与高风险措辞，不能证明全句语义正确，仍需逐段人工复核。",
    ]
    if findings:
        lines.extend(["", "## 发现", ""])
        for index, item in enumerate(findings, start=1):
            lines.append(f"### {index}. [{item.severity.upper()}] {item.message}")
            lines.append("")
            lines.append(f"- 检查码：`{item.code}`")
            if item.source_evidence:
                lines.append(f"- 原文片段：{item.source_evidence}")
            if item.translation_evidence:
                lines.append(f"- 译文片段：{item.translation_evidence}")
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="English UTF-8 source text")
    parser.add_argument("translation", type=Path, help="Chinese UTF-8 translation")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of Markdown")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="exit with status 2 when critical or high findings exist",
    )
    args = parser.parse_args(argv)

    source = args.source.read_text(encoding="utf-8-sig")
    target = args.translation.read_text(encoding="utf-8-sig")
    findings = audit(source, target)

    if args.json:
        payload = {
            "source": str(args.source),
            "translation": str(args.translation),
            "summary": Counter(item.severity for item in findings),
            "findings": [asdict(item) for item in findings],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(render_markdown(findings, str(args.source), str(args.translation)), end="")

    if args.strict and any(item.severity in {"critical", "high"} for item in findings):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
