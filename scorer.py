"""
scorer.py
Engine tính điểm CV dựa trên keyword matching theo từng nhóm tiêu chí.
"""

import re
from dataclasses import dataclass, field
from typing import Dict, List, Tuple


@dataclass
class GroupResult:
    name: str
    weight: float
    matched: List[str]
    missed: List[str]
    raw_score: float      # số keyword khớp × weight
    max_raw: float        # tổng max có thể × weight


@dataclass
class ScoringResult:
    total_score: float
    max_score: float
    percentage: float
    passed: bool
    threshold: float
    groups: List[GroupResult] = field(default_factory=list)
    top_matched: List[str] = field(default_factory=list)
    summary: str = ""


def _normalize_text(text: str) -> str:
    """Lowercase + remove diacritics đơn giản cho matching."""
    return text.lower()


def _keyword_found(keyword: str, text_lower: str) -> bool:
    """Tìm keyword trong text, hỗ trợ cụm từ."""
    # Escape regex special chars trong keyword
    pattern = re.escape(keyword.lower())
    # Word boundary nếu keyword là 1 từ đơn
    if " " not in keyword:
        pattern = r"\b" + pattern + r"\b"
    return bool(re.search(pattern, text_lower))


def score_cv(raw_text: str, criteria: dict, threshold: float, max_possible: float) -> ScoringResult:
    """
    criteria: dict từ config.yaml['criteria']
    threshold: ngưỡng pass
    max_possible: dùng để normalize %
    """
    text_lower = _normalize_text(raw_text)
    total_score = 0.0
    total_max = 0.0
    groups: List[GroupResult] = []
    all_matched = []

    for group_name, group_cfg in criteria.items():
        weight = float(group_cfg.get("weight", 1.0))
        keywords = group_cfg.get("keywords", [])

        matched = []
        missed = []
        for kw in keywords:
            if _keyword_found(kw, text_lower):
                matched.append(kw)
            else:
                missed.append(kw)

        raw_score = len(matched) * weight
        max_raw = len(keywords) * weight
        total_score += raw_score
        total_max += max_raw
        all_matched.extend(matched)

        groups.append(GroupResult(
            name=group_name,
            weight=weight,
            matched=matched,
            missed=missed,
            raw_score=raw_score,
            max_raw=max_raw
        ))

    # Normalize điểm về thang max_possible (vd: 20)
    # Nhưng cũng giữ raw score cho threshold check (để config dễ hiểu)
    # Threshold check dựa trên raw score trực tiếp
    percentage = (total_score / max_possible * 100) if max_possible > 0 else 0
    percentage = min(percentage, 100.0)
    passed = total_score >= threshold

    # Top matched keywords để hiển thị
    top_matched = sorted(set(all_matched), key=lambda k: len(k), reverse=True)[:10]

    # Summary
    summary_parts = []
    for g in groups:
        if g.matched:
            summary_parts.append(f"{g.name}: {len(g.matched)}/{len(g.matched)+len(g.missed)} khớp")

    result = ScoringResult(
        total_score=round(total_score, 2),
        max_score=round(total_max, 2),
        percentage=round(percentage, 1),
        passed=passed,
        threshold=threshold,
        groups=groups,
        top_matched=top_matched,
        summary=" | ".join(summary_parts)
    )
    return result
