"""Locate layout evidence without importing paper text into reusable rules."""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import re
import statistics
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

from .patterns import _PDF_SUPERSCRIPT_NOTE_RE, _TABLE_NOTE_LINE_RE

_TITLE = re.compile(
    r"^(图|表|Fig\.?|Figure|Table)\s*(S?\d+)(?!\d)([.:|]|\s+|(?=[\u4e00-\u9fff])|$)(.*)$", re.I
)
_PROSE = re.compile(r"^(?:显示|表明|给出|所示|可见|中的|为|(?:shows?|is|illustrates?|presents?)\b)", re.I)
_KEY = re.compile(r"^(?:[a-z]\s*[–—]|[(][a-z][)]\s*\S)", re.I)


def plausible_note_marker(text: str) -> bool:
    if not text.startswith("^"):
        return True
    return bool(re.match(r"^\^(?:\{(?:[a-zA-Z*†‡]|\d+)\}|(?:[a-zA-Z*†‡]|\d+)\s)", text)
                and re.search(r"[a-zA-Z]{3,}|[\u4e00-\u9fff]{2,}", text))


def _role(text: str) -> str | None:
    s = unicodedata.normalize("NFKC", text).strip()
    m = _TITLE.match(s)
    if m and not _PROSE.match(m[4].strip()):
        return m[1] + m[2]
    if _KEY.match(s):
        return "panel-key?"
    if not plausible_note_marker(s):
        return None
    if _TABLE_NOTE_LINE_RE.match(s) or _PDF_SUPERSCRIPT_NOTE_RE.match(s):
        return "note?"
    return None


def _pdf(path: Path) -> dict:
    import pymupdf

    anchors, no_text, images, numbering = [], [], [], []
    sizes, fonts = Counter(), Counter()
    with pymupdf.open(str(path)) as doc:
        for page in doc:
            n = page.number + 1
            sizes[f"{page.rect.width * 25.4 / 72:.1f}×{page.rect.height * 25.4 / 72:.1f} mm"] += 1
            lines = [line for b in page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]
                     for line in b.get("lines", []) if line.get("spans")]
            if not any(s["text"].strip() for line in lines for s in line["spans"]):
                no_text.append(n)
            margin_numbers = []
            page_anchors = []
            # Embedded image placements are not equivalent to figures. Exclude icons.
            for img in page.get_image_info():
                x, y, right, bottom = img["bbox"]
                w, h = right - x, bottom - y
                if min(w, h) >= 35 and w * h >= page.rect.get_area() * .025:
                    images.append(dict(page=n, bbox_pt=[round(v, 1) for v in img["bbox"]],
                                       width_mm=round(w * 25.4 / 72, 1),
                                       dpi_xy=[round(img["width"] * 72 / w), round(img["height"] * 72 / h)]))
            for line in sorted(lines, key=lambda l: (l["bbox"][1], l["bbox"][0])):
                spans = line["spans"]
                for s in spans:
                    fonts[f"{s['font']} {s['size']:.1f} pt"] += len(s["text"].strip())
                text = "".join(s["text"] for s in spans).strip()
                if line["bbox"][2] < page.rect.width * .14 and re.fullmatch(r"\d{1,5}", text):
                    margin_numbers.append((int(text), line["bbox"][1]))
                role = _role(text)
                if not role:
                    continue
                dominant = max(spans, key=lambda s: len(s["text"].strip()))
                page_anchors.append(dict(page=n, role=role, bbox_pt=[round(v, 1) for v in line["bbox"]],
                                         font=dominant["font"], size_pt=round(dominant["size"], 1)))
            if len(margin_numbers) >= 5 and all(b[0] == a[0] + 1 for a, b in zip(margin_numbers, margin_numbers[1:])):
                gaps = [b[1] - a[1] for a, b in zip(margin_numbers, margin_numbers[1:])]
                numbering.append(dict(page=n, first=margin_numbers[0][0], last=margin_numbers[-1][0],
                                      pitch_pt=round(statistics.median(gaps), 1)))
            # Suppress unrelated letter sequences, especially in OCR'd appendices.
            has_figure = any(a["role"].lower().startswith(("图", "fig")) for a in page_anchors)
            anchors.extend(a for a in page_anchors if has_figure or a["role"] != "panel-key?")
        return dict(pages=len(doc), page_sizes=dict(sizes), no_text=no_text,
                    common_fonts=[k for k, _ in fonts.most_common(4)], anchors=anchors,
                    raster_candidates=images, margin_sequences=numbering)


def _attrs(node: ET.Element) -> dict:
    return {k.split("}")[-1]: v for k, v in node.attrib.items()}


def _props(node: ET.Element) -> dict:
    out = {}
    for prop in node:
        name = prop.tag.split("}")[-1]
        if name in {"pgSz", "pgMar", "cols", "lnNumType", "pgNumType", "titlePg", "type",
                    "spacing", "ind", "jc", "keepNext", "keepLines", "pageBreakBefore",
                    "widowControl", "outlineLvl", "rFonts", "sz", "b", "i", "u", "vertAlign",
                    "tblStyle", "tblW", "tblLayout", "pStyle", "color", "numPr"}:
            attrs = _attrs(prop)
            if name == "numPr":
                attrs = {v.tag.split("}")[-1]: _attrs(v).get("val") for v in prop}
            out[name] = attrs.get("val", attrs or True)
    return out


def _word(path: Path) -> dict:
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("word/document.xml"))
        styles = (ET.fromstring(z.read("word/styles.xml"))
                  if "word/styles.xml" in z.namelist() else ET.Element("styles"))
        parts = [p for p in z.namelist() if re.fullmatch(r"word/(?:header|footer)\d+\.xml", p)]
        page_fields = [p for p in parts if re.search(r"\bPAGE\b", z.read(p).decode("utf-8", "replace"))]
    sections = [_props(e) for e in root.findall(".//{*}sectPr")]
    paragraphs = root.findall("./{*}body/{*}p")
    anchors, tables, definitions = [], [], {}
    usage, direct = Counter(), Counter()
    examples = {}
    for i, para in enumerate(paragraphs, 1):
        pp = para.find("{*}pPr")
        fmt = _props(pp) if pp is not None else {}
        usage[fmt.get("pStyle", "(default)")] += 1
        text = "".join(t.text or "" for t in para.findall(".//{*}t")).strip()
        role = _role(text)
        # The longest run is a better body sample than a short bold label.
        runs = para.findall(".//{*}r")
        run = max(runs, key=lambda r: sum(len(t.text or "") for t in r.findall("{*}t")), default=None)
        main = run.find("{*}rPr") if run is not None else None
        if text:
            lead = re.match(r"^(Abstract|摘\s*要|Key\s*words?|关键词|Highlights|References|参考文献|"
                            r"Acknowledg[e]?ments?|Funding|基金项目|致谢)(?:[:：\s]|$)", text, re.I)
            kind = (lead[1] if lead else "display" if role else
                    "numbered heading?" if len(text) < 110 and re.match(r"^\d+(?:\.\d+)*\.?\s+\D", text)
                    else "long paragraph" if len(text) > 110 else "short paragraph")
            key = json.dumps([kind, fmt, _props(main) if main is not None else {}], sort_keys=True)
            direct[key] += 1
            examples.setdefault(key, i)
        if role or para.find(".//{*}drawing") is not None:
            rp = para.find(".//{*}r/{*}rPr")
            anchors.append(dict(paragraph=i, role=role or "drawing", paragraph_format=fmt,
                                first_run=_props(rp) if rp is not None else {}))
    for st in styles.findall("{*}style"):
        sid = _attrs(st).get("styleId", "")
        name = st.find("{*}name")
        name = _attrs(name).get("val", sid) if name is not None else sid
        if not (sid in usage or _attrs(st).get("default") == "1" or
                re.search(r"normal|title|heading|caption|abstract|reference|footnote|标题|正文|题注|表题|图题|摘要|参考文献", name, re.I)):
            continue
        base = st.find("{*}basedOn")
        settings = {k: _props(e) for k in ("pPr", "rPr") if (e := st.find("{*}" + k)) is not None}
        definitions[sid] = dict(name=name, based_on=_attrs(base).get("val") if base is not None else None,
                                uses=usage[sid], **settings)
    body = root.find("{*}body")
    positions = {elem: i for i, elem in enumerate(body, 1)} if body is not None else {}
    for a in anchors:
        a["block"] = positions[paragraphs[a["paragraph"] - 1]]
    for tbl in root.findall("./{*}body/{*}tbl"):
        props = tbl.find("{*}tblPr")
        rows = tbl.findall("{*}tr")
        tables.append(dict(block=positions[tbl], rows=len(rows), grid_columns=len(tbl.findall("./{*}tblGrid/{*}gridCol")),
                           repeating_headers=sum(_attrs(e).get("val", "1") not in {"0", "false", "off"}
                                                 for e in tbl.findall("./{*}tr/{*}trPr/{*}tblHeader")),
                           spans=len(tbl.findall(".//{*}gridSpan")), vertical_merges=len(tbl.findall(".//{*}vMerge")),
                           borders={b.tag.split("}")[-1]: _attrs(b) for b in tbl.findall("./{*}tblPr/{*}tblBorders/*")},
                           properties=_props(props) if props is not None else {}))
    samples = []
    for key, count in direct.most_common():
        kind, pp, run = json.loads(key)
        samples.append(dict(kind=kind, paragraph=examples[key], count=count, paragraph_format=pp, main_run=run))
    return dict(sections=sections, paragraphs=len(paragraphs), parts=parts, page_fields=page_fields,
                direct_formats=samples,
                styles=definitions, tables=tables, anchors=anchors)


def inspect_layout(path: Path, role: str) -> dict:
    item = {"source": str(path), "role": role}
    try:
        if path.suffix.lower() == ".pdf":
            item.update(_pdf(path))
        elif path.suffix.lower() in {".docx", ".dotx"}:
            item.update(_word(path))
        else:
            item["unavailable"] = "No page geometry in this format"
    except (ImportError, OSError, RuntimeError, ValueError, KeyError, zipfile.BadZipFile, ET.ParseError) as exc:
        item["unavailable"] = str(exc)
    return item


def compare_template(template: dict, target: dict) -> list[str]:
    """Review explicit template settings. Missing properties can be inherited."""
    if "sections" not in template or "sections" not in target:
        return ["Visual comparison required. No matching Word section properties."]
    differences = []
    def compare(label, expected, observed):
        for k, v in expected.items():
            value = observed.get(k)
            if isinstance(v, dict):
                compare(f"{label}.{k}", v, value if isinstance(value, dict) else {})
            elif value != v:
                differences.append(f"{label}.{k}: {v} → {value if value is not None else 'not explicit'}")

    if len(template["sections"]) != len(target["sections"]):
        differences.append(f"Section count: {len(template['sections'])} → {len(target['sections'])}")
    for i, props in enumerate(template["sections"]):
        if i < len(target["sections"]):
            compare(f"Section {i + 1}", props, target["sections"][i])
    by_name = {s["name"].casefold(): s for s in target["styles"].values()}
    for style in template["styles"].values():
        match = by_name.get(style["name"].casefold())
        if match is None:
            differences.append(f"Style not matched: {style['name']}")
            continue
        for key in ("rPr", "pPr"):
            compare(f"{style['name']}.{key}", style.get(key, {}), match.get(key, {}))
    if template["page_fields"] and not target["page_fields"]:
        differences.append("PAGE field not located in target headers or footers")
    # A single model table can suggest rules. Column count and contents vary by study.
    if len(template["tables"]) == 1:
        model = template["tables"][0]
        for table in target["tables"]:
            label = f"Table block {table['block']} vs example"
            compare(label, model["properties"], table["properties"])
            compare(label + ".borders", model["borders"], table["borders"])
            if model["repeating_headers"] and not table["repeating_headers"]:
                differences.append(f"{label}: no repeated header set")
        if len(target["tables"]) == 1:
            def notes(item):
                return [a["block"] for a in item["anchors"] if a["role"] == "note?"]
            before, after = notes(template), notes(target)
            if len(before) == len(after) == 1 and (
                    (before[0] < model["block"]) != (after[0] < target["tables"][0]["block"])):
                differences.append("Note candidate and table in reverse order")
    # Match captions only by unique label. Missing notes need visual review.
    for caption in template["anchors"]:
        role = caption["role"]
        if role == "drawing" or role.endswith("?"):
            continue
        if sum(a["role"] == role for a in template["anchors"]) != 1:
            continue
        matches = [a for a in target["anchors"] if a["role"] == role]
        if len(matches) == 1:
            for field in ("paragraph_format", "first_run"):
                compare(f"{role} ¶{matches[0]['paragraph']} {field}", caption[field], matches[0][field])
            if role.lower().startswith(("表", "table")) and len(template["tables"]) == len(target["tables"]) == 1:
                if ((caption["block"] < template["tables"][0]["block"]) !=
                        (matches[0]["block"] < target["tables"][0]["block"])):
                    differences.append(f"{role}: title and table in reverse order")
    for kind in sorted({s["kind"] for s in template["direct_formats"]}):
        choices = [s for s in template["direct_formats"] if s["kind"] == kind]
        if len(choices) != 1 or kind in {"short paragraph", "display", "numbered heading?"}:
            continue
        for sample in target["direct_formats"]:
            if sample["kind"] == kind:
                for field in ("paragraph_format", "main_run"):
                    compare(f"{kind} ¶{sample['paragraph']} {field}", choices[0][field], sample[field])
    return differences


def _compact(props: dict) -> str:
    return " ".join(f"{k}={_compact(v) if isinstance(v, dict) else v}" for k, v in props.items())


def _describe(item: dict) -> list[str]:
    if "unavailable" in item:
        return ["- Unavailable: " + item["unavailable"]]
    rows = []
    if "pages" in item:
        rows.append(f"- {item['pages']} pages. Page sizes: {item['page_sizes']}. Frequent fonts: "
                    + ", ".join(item["common_fonts"]))
        if item["no_text"]:
            rows.append(f"- Pages without extracted text: {item['no_text']}. Inspect page images.")
        if item["margin_sequences"]:
            seq = item["margin_sequences"]
            rows.append(f"- Possible line numbers on {len(seq)}/{item['pages']} pages. "
                        f"First match p.{seq[0]['page']}: {seq[0]['first']}–{seq[0]['last']}, "
                        f"median pitch {seq[0]['pitch_pt']} pt.")
        by_page: dict[int, list[str]] = {}
        for a in item["anchors"]:
            x, y = a["bbox_pt"][:2]
            by_page.setdefault(a["page"], []).append(f"{a['role']} @{x:g},{y:g} ({a['size_pt']:g}pt)")
        for img in item["raster_candidates"]:
            x, y = img["bbox_pt"][:2]
            dx, dy = img["dpi_xy"]
            by_page.setdefault(img["page"], []).append(
                f"raster @{x:g},{y:g} ({img['width_mm']}mm, ~{dx}×{dy} dpi)")
        rows.extend(f"- p.{n} · " + " / ".join(by_page[n]) for n in sorted(by_page))
    else:
        rows.append(f"- {item['paragraphs']} body paragraphs. Header/footer parts {item['parts']}. "
                    f"PAGE fields {item['page_fields']}. Direct XML values, lengths in twips, sz in half-points.")
        for i, s in enumerate(item["sections"], 1):
            rows.append(f"- Section {i}: {_compact(s)}")
        for sid, st in item["styles"].items():
            rows.append(f"- Style {sid}: {_compact(st)}")
        for s in item["direct_formats"][:14]:
            rows.append(f"- {s['kind']} · ¶{s['paragraph']} ({s['count']} matching): "
                        f"{_compact(s['paragraph_format'])} main run {_compact(s['main_run'])}")
        if len(item["direct_formats"]) > 14:
            rows.append("- Additional direct formats in --json.")
        for i, t in enumerate(item["tables"], 1):
            rows.append(f"- Table {i}: {_compact(t)}")
        for a in item["anchors"]:
            rows.append(f"- Block {a['block']} ¶{a['paragraph']} {a['role']}: {_compact(a['paragraph_format'])} "
                        f"first run {_compact(a['first_run'])}")
    if not item["anchors"]:
        rows.append("- No title or note candidates located. Visual coverage unknown.")
    return rows


def render_layout(items: list[dict]) -> str:
    if not items:
        return ""
    lines = ["<!-- LAYOUT-SCAN:START -->", "### Layout evidence to inspect",
             "Candidates only. PDF coordinates are top-left x,y in points. Check the actual page, "
             "including unlabelled objects. Source roles do not establish submission rules."]
    for item in items:
        lines.extend(["", f"#### {item['role']} · {item['source']}", *_describe(item)])
    lines.extend(["<!-- LAYOUT-SCAN:END -->", "", "<!-- LAYOUT-NOTES:START -->",
                  "### Verified layout decisions",
                  "Record guide/template requirements separately from printed examples and author choices. "
                  "Use one row per decision. Count eligible objects and papers, including exceptions and unknowns.",
                  "", "| Scope / object | Source + page / object / style | Observed detail + coverage | Apply when / exception | Output check |",
                  "| --- | --- | --- | --- | --- |", "<!-- LAYOUT-NOTES:END -->"])
    return "\n".join(lines)


def merge_layout(existing: str, items: list[dict]) -> str:
    """Refresh locator evidence per source, leaving reviewed decisions untouched."""
    if not items:
        return existing
    fresh = render_layout(items)
    scan_end = "<!-- LAYOUT-SCAN:END -->"
    pattern = re.compile(r"<!-- LAYOUT-SCAN:START -->.*?" + re.escape(scan_end), re.S)
    prior = pattern.search(existing)
    if not prior:
        return existing.rstrip() + "\n\n" + fresh
    old = prior[0].split(scan_end)[0]
    for item in items:
        if "unavailable" in item:
            continue
        heading = f"#### {item['role']} · {item['source']}"
        block = "\n".join([heading, *_describe(item)]) + "\n\n"
        source = re.compile(r"^" + re.escape(heading) + r"\n.*?(?=^#### |\Z)", re.M | re.S)
        old = source.sub(lambda _: block, old) if source.search(old) else old.rstrip() + "\n\n" + block
    return pattern.sub(lambda _: old.rstrip() + "\n" + scan_end, existing, count=1)
