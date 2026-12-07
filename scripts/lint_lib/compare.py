"""Post-edit fidelity gate and candidate author revision-preference extraction."""

from __future__ import annotations

from collections import Counter
import difflib
import re

from .patterns import (
    ASSERTIVE_RE,
    AUTHOR_YEAR_CITE_RE,
    DIRECTION_RE,
    DISPLAY_REF_RE,
    HEDGE_RE,
    LATEX_CITE_KEYS_RE,
    NEGATION_RE,
    NON_AUTHOR_CAPS,
    NUMBER_RE,
    PAREN_CITE_RE,
    URL_TOKEN,
)
from .style_audit import _mask_for_style, compute_prose_profile
from .text_utils import split_sections


_DOI_TOKEN_RE = re.compile(r"\b10\.\d{4,9}/[^\s,;)}\]]+")
_SAMPLE_ID_RE = re.compile(r"\b[A-Za-z]{1,6}\d*[-_]\d+(?:\.\d+)?(?:[-_][A-Za-z0-9.]+)*\b")
_DIM_TAG_RE = re.compile(r"\b[23]D\b")


def _extract_citations(text: str) -> Counter[str]:
    counts: Counter[str] = Counter()
    for m in LATEX_CITE_KEYS_RE.finditer(text):
        for key in m.group(1).split(","):
            k = key.strip()
            if k:
                counts[f"\\cite{{{k}}}"] += 1
    for m in AUTHOR_YEAR_CITE_RE.finditer(text):
        author = m.group(1).strip()
        if author.lower() in NON_AUTHOR_CAPS:
            continue
        for y in re.findall(r"(?:18|19|20)\d{2}[a-z]?", m.group(2)):
            counts[f"{author}, {y}"] += 1
    return counts


def _extract_display_refs(text: str) -> Counter[str]:
    counts: Counter[str] = Counter()
    for m in DISPLAY_REF_RE.finditer(text):
        norm = re.sub(r"\s+", " ", m.group(0)).strip().lower()
        norm = norm.replace("figure", "fig").replace("equation", "eq")
        norm = norm.replace(".", "").replace("(", "").replace(")", "").replace("（", "").replace("）", "")
        counts[norm] += 1
    return counts


def _strip_author_year_nums(match: re.Match[str]) -> str:
    if match.group(1).strip().lower() in NON_AUTHOR_CAPS:
        return match.group(0)
    return " "


def _extract_numbers(text: str) -> Counter[str]:
    # Exclude References section so bibliography years/DOIs do not pollute body number checks
    lines = text.splitlines()
    ref_idx, _ = split_sections(lines)
    if ref_idx < len(lines):
        ref_end = len(lines)
        for idx in range(ref_idx + 1, len(lines)):
            if lines[idx].strip().startswith("## "):
                ref_end = idx
                break
        body_text = "\n".join(lines[:ref_idx] + lines[ref_end:])
    else:
        body_text = text
    cleaned = URL_TOKEN.sub(" ", body_text)
    cleaned = _DOI_TOKEN_RE.sub(" ", cleaned)
    cleaned = LATEX_CITE_KEYS_RE.sub(" ", cleaned)
    cleaned = PAREN_CITE_RE.sub(" ", cleaned)
    cleaned = AUTHOR_YEAR_CITE_RE.sub(_strip_author_year_nums, cleaned)
    cleaned = DISPLAY_REF_RE.sub(" ", cleaned)
    cleaned = _SAMPLE_ID_RE.sub(" ", cleaned)
    cleaned = _DIM_TAG_RE.sub(" ", cleaned)
    counts: Counter[str] = Counter()
    for m in NUMBER_RE.finditer(cleaned):
        counts[m.group(0).replace(",", "")] += 1
    return counts


def _counter_diff(before: Counter[str], after: Counter[str]) -> tuple[dict[str, int], dict[str, int]]:
    missing = {k: before[k] - after[k] for k in sorted(before) if before[k] > after[k]}
    added = {k: after[k] - before[k] for k in sorted(after) if after[k] > before[k]}
    return missing, added


def run_compare(
    before_text: str,
    after_text: str,
    before_is_tex: bool = False,
    after_is_tex: bool = False,
) -> dict:
    b_prose, _ = _mask_for_style(before_text, is_tex=before_is_tex)
    a_prose, _ = _mask_for_style(after_text, is_tex=after_is_tex)

    num_missing, num_added = _counter_diff(_extract_numbers(before_text), _extract_numbers(after_text))
    cite_missing, cite_added = _counter_diff(_extract_citations(before_text), _extract_citations(after_text))
    ref_missing, ref_added = _counter_diff(_extract_display_refs(before_text), _extract_display_refs(after_text))

    hard_pass = not any([num_missing, num_added, cite_missing, cite_added, ref_missing, ref_added])

    def _count_delta(regex: re.Pattern[str]) -> dict[str, int]:
        b_cnt = len(regex.findall(b_prose))
        a_cnt = len(regex.findall(a_prose))
        return {"before": b_cnt, "after": a_cnt, "delta": a_cnt - b_cnt}

    neg_delta = _count_delta(NEGATION_RE)
    dir_delta = _count_delta(DIRECTION_RE)
    hedge_delta = _count_delta(HEDGE_RE)
    assertive_delta = _count_delta(ASSERTIVE_RE)

    advisory_flags: list[str] = []
    if neg_delta["delta"] != 0:
        advisory_flags.append(
            f"Negation count changed ({neg_delta['before']} -> {neg_delta['after']}); verify polarity."
        )
    if dir_delta["delta"] != 0:
        advisory_flags.append(
            f"Direction-word count changed ({dir_delta['before']} -> {dir_delta['after']}); verify trend direction."
        )
    if assertive_delta["delta"] > 0 and hedge_delta["delta"] < 0:
        advisory_flags.append(
            f"Possible claim-strength upgrade: hedges {hedge_delta['before']}->{hedge_delta['after']}, "
            f"assertive verbs {assertive_delta['before']}->{assertive_delta['after']}."
        )
    elif assertive_delta["delta"] != 0 or hedge_delta["delta"] != 0:
        advisory_flags.append(
            f"Modality balance shifted (hedges {hedge_delta['before']}->{hedge_delta['after']}, "
            f"assertive {assertive_delta['before']}->{assertive_delta['after']}); confirm intended strength."
        )

    b_tokens = re.findall(r"[A-Za-z0-9]+|[\u4e00-\u9fff]", b_prose.lower())
    a_tokens = re.findall(r"[A-Za-z0-9]+|[\u4e00-\u9fff]", a_prose.lower())
    similarity = difflib.SequenceMatcher(None, b_tokens, a_tokens).ratio() if (b_tokens or a_tokens) else 1.0

    b_prof = compute_prose_profile(b_prose, is_tex=before_is_tex)
    a_prof = compute_prose_profile(a_prose, is_tex=after_is_tex)
    b_conn = Counter(b_prof["markers"]["connectors"])
    a_conn = Counter(a_prof["markers"]["connectors"])
    conn_removed, conn_added = _counter_diff(b_conn, a_conn)

    b_tier = Counter(b_prof["markers"]["tier1"]) + Counter(b_prof["markers"]["tier2"])
    a_tier = Counter(a_prof["markers"]["tier1"]) + Counter(a_prof["markers"]["tier2"])
    tier_removed, tier_added = _counter_diff(b_tier, a_tier)

    b_sent_mean = b_prof["sentence_length"]["mean"]
    a_sent_mean = a_prof["sentence_length"]["mean"]
    b_parens = b_prof["counts"]["parens"]
    a_parens = a_prof["counts"]["parens"]
    b_dashes = b_prof["counts"]["dashes"]
    a_dashes = a_prof["counts"]["dashes"]

    candidate_rules: list[str] = []
    if b_dashes >= 2 and a_dashes == 0:
        candidate_rules.append("The revision removed all em/double dashes. Confirm scope before adopting `no_em_dash: true`.")
    elif b_dashes - a_dashes >= 2:
        candidate_rules.append(f"The revision cut dashes ({b_dashes} -> {a_dashes}).")
    if b_parens - a_parens >= 2:
        candidate_rules.append(f"The revision reduced substantive parentheticals ({b_parens} -> {a_parens}).")
    if conn_removed:
        removed_list = ", ".join(f"{k} (-{v})" for k, v in conn_removed.items())
        candidate_rules.append(f"The revision pruned stock connectors: {removed_list}.")
    if tier_removed:
        removed_t = ", ".join(f"{k} (-{v})" for k, v in tier_removed.items())
        candidate_rules.append(f"The revision removed marked terms: {removed_t}.")
    if assertive_delta["delta"] < 0 and hedge_delta["delta"] >= 0:
        candidate_rules.append("The revision softened assertive verbs.")
    if b_prof["sentences"] >= 3 and a_prof["sentences"] >= 3 and b_sent_mean > 0:
        rel_shift = (a_sent_mean - b_sent_mean) / b_sent_mean
        if abs(rel_shift) >= 0.20:
            direction = "shorter" if rel_shift < 0 else "longer"
            candidate_rules.append(f"The revision shifted toward {direction} sentences (mean {b_sent_mean:.1f} -> {a_sent_mean:.1f}).")

    style_deltas = {
        "sentence_mean": {"before": b_sent_mean, "after": a_sent_mean, "delta": round(a_sent_mean - b_sent_mean, 2)},
        "parens": {"before": b_parens, "after": a_parens, "delta": a_parens - b_parens},
        "dashes": {"before": b_dashes, "after": a_dashes, "delta": a_dashes - b_dashes},
        "connectors": {"removed": conn_removed, "added": conn_added},
        "style_markers": {"removed": tier_removed, "added": tier_added},
        "candidate_rules": candidate_rules,
    }

    return {
        "mode": "compare",
        "hard_gate_passed": hard_pass,
        "edit_ratio": round(1.0 - similarity, 3),
        "hard_checks": {
            "numbers": {"missing": num_missing, "added": num_added},
            "citations": {"missing": cite_missing, "added": cite_added},
            "display_refs": {"missing": ref_missing, "added": ref_added},
        },
        "advisory_checks": {
            "negation": neg_delta,
            "direction": dir_delta,
            "hedges": hedge_delta,
            "assertive": assertive_delta,
            "flags": advisory_flags,
        },
        "style_deltas": style_deltas,
    }


def format_compare_markdown(report: dict, before_name: str, after_name: str) -> str:
    status = "PASS" if report["hard_gate_passed"] else "FAIL (review hard discrepancies)"
    lines = [
        f"Fidelity Gate Compare: {before_name} -> {after_name}",
        f"Hard Gate: {status} | Token Edit Ratio: {report['edit_ratio'] * 100:.1f}%",
        "",
    ]
    hc = report["hard_checks"]
    for label, key in [("Numbers", "numbers"), ("Citations", "citations"), ("Display Refs", "display_refs")]:
        missing = hc[key]["missing"]
        added = hc[key]["added"]
        if missing or added:
            lines.append(f"- [HARD] {label}: missing={missing or '{}'}, added={added or '{}'}")
    if report["hard_gate_passed"]:
        lines.append("- [HARD] Numbers, citations, and display references preserved.")

    flags = report["advisory_checks"]["flags"]
    if flags:
        lines.append("")
        lines.append("Advisory Checks (verify semantic intent):")
        for f in flags:
            lines.append(f"- [ADVISORY] {f}")

    candidate_rules = report.get("style_deltas", {}).get("candidate_rules", [])
    if candidate_rules:
        lines.append("")
        lines.append("Style & Preference Deltas (revision observations; future use requires author confirmation):")
        for rule in candidate_rules:
            lines.append(f"- [LEARN] {rule}")
    return "\n".join(lines)
