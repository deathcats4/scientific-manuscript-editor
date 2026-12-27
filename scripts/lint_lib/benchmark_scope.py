"""Repair reading boundaries for reference profiling only. Never rewrite a source."""
from __future__ import annotations

import re

from .patterns import PDF_KNOWN_SECTION_RE

EXTRACTOR = "section-scope-2"
_JOIN = re.compile(r"\b([A-Za-z]{3,})\.(?=[A-Z][a-z]{1,}\b)")
_ABBREV = {"fig", "figs", "eqs", "ref", "refs", "sec", "vol", "e.g", "etc", "drs",
           "prof", "supp", "app", "jan", "feb", "mar", "apr", "jun", "jul", "aug",
           "sep", "sept", "oct", "nov", "dec", "inc", "www", "org", "com"}
_JOINED_TITLE = re.compile(
    r"^(?:#+\s*)?(?:(?:[0-9０-９]+)[.．、]?\s+)?"
    r"(摘\s*要|Abstract\b|引言|概述|区域地质背景|地质概况|样品采集及实验方法|样品与方法|"
    r"材料与方法|结果与讨论|结果|讨论|结论与展望|结论|致谢)(.*)$", re.I)
_BIB = re.compile(r"^(?:#+\s*)?(?:参考文献(?:\s*[(（]|$)|附(?:加文)?件\s*[:：]|References\s*$)", re.I)
_KEY = re.compile(r"^(?:#+\s*)?(?:关\s*键\s*词|Key\s*words?\b|About the (?:first|corresponding) author\b)", re.I)
_JOINT = re.compile(r"\bresults?\s*(?:and|&|/)\s*discussion\b|结果[和与及、/]讨论", re.I)
_WIDTH = str.maketrans({n: n - 0xFEE0 for n in range(0xFF01, 0xFF5F)})


def separated_query(query: str, headings: list[str]) -> bool:
    return (query.strip().lower() in {"result", "results", "discussion", "结果", "讨论"}
            and any(_JOINT.search(h) for h in headings))


def _repair_space(m):
    word = m[1]
    prefix = m.string[max(0, m.start()-100):m.start()].split(" ")[-1]
    if (word.lower() in _ABBREV or not word[-1].islower()
            or re.search(r"[@/]", prefix)):
        return m[0]
    return word + ". "


def prepare(text: str, *, pdf: bool) -> str:
    """Separate run-in labels, close abstracts at keywords and contain PDF noise."""
    output = []
    abstract = False
    for line in text.splitlines():
        s = line.strip()
        if pdf:
            s = s.translate(_WIDTH).replace("\u3000", " ")
            # Some PDF blocks join the last affiliation (postcode) with the abstract.
            run_in = re.search(r"\d{6}\s+(摘\s*要.{25,})", s)
            if run_in:
                s = re.sub(r"^摘\s*要", "摘 要 ", run_in[1])
        if _BIB.match(s):
            output.append("## References")
            break
        if abstract and _KEY.match(s):
            output.append("## Keywords")
            abstract = False
            continue
        if pdf:
            # OCR of a full stop as 0 within a column can appear as a new chapter.
            if re.match(r"^(?:#+\s*)?0\s+[\u4e00-\u9fff]", s) and not re.match(
                    r"^(?:#+\s*)?0\s+(?:引言|前言|绪论|概述|研究背景)", s):
                s = "。" + re.sub(r"^(?:#+\s*)?0\s+", "", s)
            if re.match(r"^(?:#+\s*)?\d+\s+", s) and re.search(
                    r"大学|学院|研究院|University|Department of|School of", s):
                s = re.sub(r"^(?:#+\s*)?\d+\s+", "", s)
            # Repair the interrupted body after a page header and bilingual caption.
            s = re.sub(r"(?<=[\u4e00-\u9fff])第\d+卷第\d+期.{1,85}\s+\d{3,5}$", "", s)
            caption = re.match(r"^Fig(?:ure)?\.?\s*\d+[. ]+[^\u4e00-\u9fff]+\s+([\u4e00-\u9fff].*。)$", s, re.I)
            if caption and output:
                prev = len(output) - 1
                while prev >= 0 and not output[prev]:
                    prev -= 1
                if prev >= 0 and re.match(r"^图\s*\d+", output[prev]):
                    label = prev
                    prev -= 1
                    while prev >= 0 and not output[prev]:
                        prev -= 1
                    if prev >= 0 and not output[prev].startswith("#") and re.search(r"[\u4e00-\u9fff]$", output[prev]):
                        output[label] = ""
                        output[prev] += caption[1]
                        continue
            s = _JOIN.sub(_repair_space, s)
        m = _JOINED_TITLE.match(s)
        if m:
            title = re.sub(r"\s", "", m[1])
            rest = m[2].lstrip(" \t:：")
            is_abstract = title.lower() in {"摘要", "abstract"}
            # Restrict glued Chinese labels to numbered sections or explicit front matter.
            numbered = bool(re.match(r"^(?:#+\s*)?[0-9０-９]+\s*[.．、]?\s+", s))
            if ((is_abstract and (not rest or re.match(r"^摘\s+要|^摘要[:：\s]|^(?i:abstract)(?:[:：]|\s+[A-Z])", s)
                                  or (pdf and title == "摘要" and len(rest) > 50)))
                    or (pdf and numbered and not re.match(r"^(?:支持|表明|得到|显示|[，。；])", rest))
                    or (not rest and not s.startswith("#"))):
                output.append("## " + title)
                abstract = is_abstract
                if rest:
                    output.append(rest)
                continue
        if PDF_KNOWN_SECTION_RE.fullmatch(s.lstrip("# ")):
            abstract = s.lstrip("# ").casefold() in {"abstract", "摘要"}
        output.append(s if pdf else line)
    return "\n".join(output)
