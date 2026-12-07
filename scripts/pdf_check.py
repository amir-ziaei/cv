#!/usr/bin/env python3
"""Technical and accessibility check of the compiled CV.

ats_check.py checks what parsers read. This script checks the PDF itself:

  Integrity   strict parse, every object reference resolves, MuPDF opens it
              without repairs or warnings, PDF 1.7, not encrypted, no
              attachments, forms, scripts, layers or images
  Metadata    Info dictionary matches \\cvmeta in cv.tex, XMP agrees with it,
              dates are set and sane, PDF/UA-1 identifier, language, title
              shown in the window title bar, one bookmark per section
  Fonts       every font embedded, subset, Lato only, has a ToUnicode map, no
              Type 3 fonts or synthetic bold (stroked text)
  Links       exactly the links in cv.tex: URI actions with https or mailto,
              no border, inside the page, not overlapping, covering their
              visible text, with alternate text (/Contents)
  Tagging     marked PDF with a structure tree; every marked-content ID
              in the page belongs to exactly one structure element and the
              parent tree points back to it; all other content is an
              artifact; no empty elements; headings H1 (name) > H2 (sections)
              > H3 (entries) match cv.tex; lists are L > LI > Lbl + LBody;
              link elements hold their annotation and its text; the
              structure order reads the same as the page
  Layout      no text outside the margins (overfull lines), no overlapping
              lines, no text under 8.5 pt, text contrast at least 4.5:1
              (WCAG AA)

It does not replace a PDF/UA validator: `mise run check:pdfua` runs veraPDF.

Usage: pdf_check.py build/Amir_Ziaei_CV.pdf src/cv.tex [--render DIR]
Exit code 0 = all checks passed, 1 = failures (listed on stdout).
"""

import argparse
import re
import sys
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path

import pymupdf
from ats_check import Expected, Report, parse_source
from pdfminer.pdfdevice import PDFDevice
from pdfminer.pdfinterp import PDFPageInterpreter, PDFResourceManager
from pdfminer.pdfpage import PDFPage
from pdfminer.psparser import PSLiteral
from pypdf import PdfReader
from pypdf.generic import (
  ArrayObject,
  DictionaryObject,
  IndirectObject,
  NullObject,
)

CM = 72 / 2.54
MARGIN_X = 1.4 * CM  # \geometry hmargin in cv.cls
MIN_EDGE = 1.0 * CM  # no text closer than this to the top or bottom edge
MIN_FONT_PT = 8.5
MIN_CONTRAST = 4.5
FONT_RE = re.compile(r"^[A-Z]{6}\+Lato-(Light|Regular|Bold|Italic|BoldItalic)$")
BULLETS = ("\u2022", "\u2013")  # bullet, en dash: top-level, nested items
INFO_KEYS = {
  "/Title",
  "/Author",
  "/Subject",
  "/Keywords",
  "/Producer",
  "/CreationDate",
  "/ModDate",
  "/Trapped",
}
# /ListNumbering values in PDF 1.7 (ISO 32000-1, table 347).
LIST_NUMBERING = {
  "/None",
  "/Disc",
  "/Circle",
  "/Square",
  "/Decimal",
  "/UpperRoman",
  "/LowerRoman",
  "/UpperAlpha",
  "/LowerAlpha",
}

# Standard PDF 1.7 structure types (ISO 32000-1, 14.8.4).
STANDARD_TYPES = (
  "Document Part Art Sect Div BlockQuote Caption TOC TOCI Index NonStruct "
  "Private P H H1 H2 H3 H4 H5 H6 L LI Lbl LBody Table TR TH TD THead TBody "
  "TFoot Span Quote Note Reference BibEntry Code Link Annot Ruby RB RT RP "
  "Warichu WT WP Figure Formula Form"
)
STANDARD = frozenset(STANDARD_TYPES.split())


def ws(s: str) -> str:
  return re.sub(r"\s+", " ", s).strip()


def squash(s: str) -> str:
  return re.sub(r"\s+", "", s)


# --------------------------------------------------------------------------
# Integrity
# --------------------------------------------------------------------------


def check_integrity(path: Path, r: Report) -> PdfReader | None:
  try:
    reader = PdfReader(path, strict=True)
  except Exception as e:
    r.check(False, f"strict PDF parse failed: {e}")
    return None
  r.check(reader.pdf_header == "%PDF-1.7", f"version is {reader.pdf_header}")
  r.check(not reader.is_encrypted, "PDF is encrypted")

  # Walk every object reachable from the trailer; all references resolve.
  seen, todo, broken = set(), [reader.trailer], []
  while todo:
    obj = todo.pop()
    if isinstance(obj, IndirectObject):
      if obj.idnum in seen:
        continue
      seen.add(obj.idnum)
      try:
        target = obj.get_object()
      except Exception as e:
        broken.append(f"{obj.idnum} {obj.generation} R ({e})")
        continue
      if target is None or isinstance(target, NullObject):
        broken.append(f"{obj.idnum} {obj.generation} R")
        continue
      todo.append(target)
    elif isinstance(obj, dict):
      todo.extend(v for k, v in obj.items() if k != "/Parent")
    elif isinstance(obj, list):
      todo.extend(obj)
  r.check(not broken, f"broken object references: {broken[:5]}")

  pymupdf.TOOLS.mupdf_warnings()  # clear
  doc = pymupdf.open(path)
  for page in doc:
    page.get_pixmap(dpi=36)
    r.check(not page.get_images(), f"page {page.number + 1} has images")
  r.check(not doc.is_repaired, "MuPDF had to repair the file")
  warnings = pymupdf.TOOLS.mupdf_warnings()
  r.check(not warnings, f"MuPDF warnings: {warnings[:300]}")

  root = reader.trailer["/Root"]
  names = root.get("/Names", {})
  for key, what in (
    ("/AF", "associated (attached) files"),
    ("/AcroForm", "form fields"),
    ("/OCProperties", "optional content (layers)"),
  ):
    r.check(key not in root, f"catalog has {what} ({key})")
  for key in ("/EmbeddedFiles", "/JavaScript"):
    r.check(key not in names, f"PDF has {key}")
  return reader


# --------------------------------------------------------------------------
# Metadata
# --------------------------------------------------------------------------


def pdf_date(s: str) -> datetime:
  m = re.match(r"D:(\d{14})(Z|[+-]\d\d'\d\d'?)?", s)
  if not m:
    raise ValueError(s)
  t = datetime.strptime(m.group(1), "%Y%m%d%H%M%S")
  tz = m.group(2) or "Z"
  if tz == "Z":
    return t.replace(tzinfo=UTC)
  sign = 1 if tz[0] == "+" else -1
  off = timedelta(hours=int(tz[1:3]), minutes=int(tz[4:6]))
  return (t - sign * off).replace(tzinfo=UTC)


def check_metadata(reader: PdfReader, r: Report, exp: Expected) -> None:
  root = reader.trailer["/Root"]
  info = reader.metadata or {}
  want = {
    "/Title": exp.title,
    "/Author": exp.author,
    "/Subject": "Curriculum Vitae",
    "/Keywords": ", ".join(exp.keywords),
  }
  for key, value in want.items():
    r.check(
      info.get(key) == value, f"Info {key} is {info.get(key)!r}, not {value!r}"
    )
  r.check(bool(info.get("/Producer")), "Info /Producer is empty")
  # macOS shows Info /Creator as the author (see \cvmeta in cv.cls).
  r.check(
    "/Creator" not in info, "Info /Creator is set: macOS shows it as author"
  )
  extra = set(info) - INFO_KEYS
  r.check(not extra, f"non-standard Info keys: {sorted(extra)}")

  # Bookmarks: one per section, in order, each pointing into the document.
  marks = [o for o in reader.outline if not isinstance(o, list)]
  r.check(
    [m.title for m in marks] == exp.sections,
    f"bookmarks {[m.title for m in marks]} != sections {exp.sections}",
  )
  for m in marks:
    try:
      page_ok = reader.get_destination_page_number(m) >= 0
    except Exception:
      page_ok = False
    r.check(page_ok, f"bookmark {m.title!r} points nowhere")

  r.check(root.get("/Lang") == "en-US", f"/Lang is {root.get('/Lang')!r}")
  vp = root.get("/ViewerPreferences") or {}
  r.check(
    vp.get("/DisplayDocTitle") == True,  # noqa: E712 (pypdf BooleanObject)
    "ViewerPreferences /DisplayDocTitle is not true",
  )

  now = datetime.now(UTC) + timedelta(days=1)
  try:
    created = pdf_date(info["/CreationDate"])
    modified = pdf_date(info["/ModDate"])
    r.check(
      datetime(2020, 1, 1, tzinfo=UTC) < created <= modified < now,
      f"implausible dates: created {created}, modified {modified}",
    )
  except (KeyError, ValueError) as e:
    r.check(False, f"missing or malformed date: {e}")
    created = None

  xmp = reader.xmp_metadata
  if not r.check(xmp is not None, "no XMP metadata stream"):
    return
  r.check(
    (xmp.dc_title or {}).get("x-default") == exp.title,
    f"XMP dc:title {xmp.dc_title} != Info /Title",
  )
  r.check(xmp.dc_creator == [exp.author], f"XMP dc:creator {xmp.dc_creator}")
  r.check(
    (xmp.dc_description or {}).get("x-default") == want["/Subject"],
    f"XMP dc:description {xmp.dc_description} != Info /Subject",
  )
  r.check(
    xmp.dc_subject == exp.keywords,
    f"XMP dc:subject {xmp.dc_subject} != Info /Keywords",
  )
  r.check(
    xmp.pdf_producer == info.get("/Producer"),
    "XMP pdf:Producer != Info /Producer",
  )
  r.check(bool(xmp.xmp_creator_tool), "XMP xmp:CreatorTool is empty")
  if created and xmp.xmp_create_date:
    xc = xmp.xmp_create_date
    xc = xc if xc.tzinfo else xc.replace(tzinfo=UTC)
    r.check(
      abs((xc - created).total_seconds()) < 1,
      f"XMP xmp:CreateDate {xc} != Info /CreationDate {created}",
    )
  raw = root["/Metadata"].get_object().get_data().decode("utf-8")
  r.check(
    re.search(r"<pdfuaid:part>1</pdfuaid:part>|pdfuaid:part=\"1\"", raw)
    is not None,
    "XMP has no PDF/UA-1 identifier (pdfuaid:part = 1)",
  )


# --------------------------------------------------------------------------
# Fonts
# --------------------------------------------------------------------------


def check_fonts(path: Path, reader: PdfReader, r: Report) -> None:
  doc = pymupdf.open(path)
  for page in doc:
    fonts = page.get_fonts(full=True)
    r.check(bool(fonts), f"page {page.number + 1} has no fonts")
    for _, ext, ftype, base, *_ in fonts:
      r.check(ext != "n/a", f"font {base} is not embedded")
      r.check(ftype != "Type3", f"font {base} is a Type 3 (bitmap) font")
      r.check(
        FONT_RE.match(base) is not None,
        f"font {base!r} is not a subset of Lato (substituted font?)",
      )

  for i, page in enumerate(reader.pages, 1):
    for name, font in (page["/Resources"].get("/Font") or {}).items():
      font = font.get_object()
      r.check(
        "/ToUnicode" in font,
        f"page {i} font {name} has no ToUnicode map (text not extractable)",
      )
    content = page.get_contents().get_data().decode("latin-1")
    r.check(
      re.search(r"(?<![\d.])[12] Tr\b", content) is None,
      f"page {i} strokes text (synthetic bold)",
    )


# --------------------------------------------------------------------------
# Links
# --------------------------------------------------------------------------


def check_links(path: Path, reader: PdfReader, r: Report, exp: Expected):
  doc = pymupdf.open(path)
  want = dict(exp.links)
  found = []
  for page, mpage in zip(reader.pages, doc, strict=True):
    w, h = float(page.mediabox.width), float(page.mediabox.height)
    rects = []
    for a in page.get("/Annots") or []:
      a = a.get_object()
      if not r.check(
        a.get("/Subtype") == "/Link",
        f"unexpected annotation {a.get('/Subtype')}",
      ):
        continue
      action = a.get("/A") or {}
      uri = action.get("/URI")
      found.append(uri)
      r.check(action.get("/S") == "/URI", f"link {uri}: action is not URI")
      r.check(
        re.match(r"(https://|mailto:)", uri or "") is not None,
        f"link {uri}: not https or mailto",
      )
      r.check(
        uri in want, f"link {uri} is not in cv.tex (or was changed there)"
      )
      border = [float(x) for x in a.get("/Border", [0, 0, 1])][:3]
      r.check(border[2] == 0, f"link {uri} draws a border")
      x0, y0, x1, y1 = (float(v) for v in a["/Rect"])
      r.check(
        0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h,
        f"link {uri}: rectangle is outside the page",
      )
      for other, (ox0, oy0, ox1, oy1) in rects:
        r.check(
          x1 <= ox0 or ox1 <= x0 or y1 <= oy0 or oy1 <= y0,
          f"link {uri} overlaps link {other}",
        )
      rects.append((uri, (x0, y0, x1, y1)))
      r.check(
        bool(str(a.get("/Contents", "")).strip()),
        f"link {uri} has no alternate text (/Contents)",
      )
      r.check("/StructParent" in a, f"link {uri} is not tagged")
      if uri in want:
        # PDF space has y up, MuPDF y down. Inset 1pt so neighboring
        # characters that touch the rectangle don't count.
        box = pymupdf.Rect(x0 + 1, h - y1, x1 - 1, h - y0)
        under = ws(mpage.get_textbox(box))
        r.check(
          under == want[uri],
          f"link {uri}: clickable area covers {under!r}, not {want[uri]!r}",
        )
  r.check(
    sorted(found) == sorted(want),
    f"links in PDF {sorted(found)} != cv.tex {sorted(want)}",
  )


# --------------------------------------------------------------------------
# Tagging
# --------------------------------------------------------------------------


class MarkedContent(PDFDevice):
  """Collects the text of each marked-content sequence on a page."""

  def __init__(self, rsrcmgr):
    super().__init__(rsrcmgr)
    self.stack: list[tuple[str, int | None]] = []
    self.text: dict[int, str] = {}
    self.order: list[int] = []
    self.untagged = ""

  def begin_tag(self, tag: PSLiteral, props=None) -> None:
    mcid = props.get("MCID") if isinstance(props, dict) else None
    self.stack.append((tag.name, mcid))
    if mcid is not None:
      self.order.append(mcid)
      self.text.setdefault(mcid, "")

  def end_tag(self) -> None:
    if self.stack:
      self.stack.pop()

  def render_string(self, textstate, seq, ncs, graphicstate) -> None:
    font = textstate.font
    chars = "".join(
      font.to_unichr(cid)
      for obj in seq
      if isinstance(obj, bytes)
      for cid in font.decode(obj)
    )
    if any(tag == "Artifact" for tag, _ in self.stack):
      return
    mcid = next((m for _, m in reversed(self.stack) if m is not None), None)
    if mcid is None:
      self.untagged += chars
    else:
      self.text[mcid] += chars


def page_content(path: Path) -> list[MarkedContent]:
  out = []
  with open(path, "rb") as f:
    rsrc = PDFResourceManager()
    for page in PDFPage.get_pages(f):
      dev = MarkedContent(rsrc)
      PDFPageInterpreter(rsrc, dev).process_page(page)
      out.append(dev)
  return out


class Elem:
  def __init__(self, ref, obj, std: str):
    self.ref, self.obj, self.std = ref, obj, std
    self.kids: list[
      Elem | tuple
    ] = []  # Elem, ("mc", page, mcid), ("annot", ref)

  def text(self, content) -> str:
    out = ""
    for k in self.kids:
      if isinstance(k, Elem):
        out += k.text(content)
      elif k[0] == "mc":
        out += content[k[1]].text.get(k[2], "")
    return out

  def walk(self):
    yield self
    for k in self.kids:
      if isinstance(k, Elem):
        yield from k.walk()


def own_text(e: Elem, content) -> str:
  """An element's text, leaving out any lists nested in it."""
  out = ""
  for k in e.kids:
    if isinstance(k, Elem):
      if k.std != "L":
        out += own_text(k, content)
    elif k[0] == "mc":
      out += content[k[1]].text.get(k[2], "")
  return out


def build_tree(reader: PdfReader, r: Report) -> Elem | None:
  root = reader.trailer["/Root"]
  str_root = root["/StructTreeRoot"].get_object()
  rolemap = str_root.get("/RoleMap") or {}
  page_index = {
    p.indirect_reference.idnum: i for i, p in enumerate(reader.pages)
  }

  def std_type(s: str) -> str:
    seen = set()
    while s[1:] not in STANDARD and s in rolemap and s not in seen:
      seen.add(s)
      s = rolemap[s]
    return s[1:]

  def build(ref, page) -> Elem:
    obj = ref.get_object()
    s = obj["/S"]
    e = Elem(ref, obj, std_type(s))
    r.check(
      e.std in STANDARD,
      f"structure type {s} doesn't map to a standard type",
    )
    if "/Pg" in obj:
      page = page_index[obj.raw_get("/Pg").idnum]
    kids = obj.get("/K")
    kids = kids if isinstance(kids, list) else [] if kids is None else [kids]
    for k in kids:
      kobj = k.get_object() if isinstance(k, IndirectObject) else k
      if isinstance(kobj, int):
        e.kids.append(("mc", page, int(kobj)))
      elif isinstance(kobj, DictionaryObject) and kobj.get("/Type") == "/MCR":
        pg = page_index[kobj.raw_get("/Pg").idnum] if "/Pg" in kobj else page
        e.kids.append(("mc", pg, int(kobj["/MCID"])))
      elif isinstance(kobj, DictionaryObject) and kobj.get("/Type") == "/OBJR":
        e.kids.append(("annot", kobj.raw_get("/Obj")))
      elif isinstance(kobj, DictionaryObject) and "/S" in kobj:
        e.kids.append(build(k, page))
    return e

  kids = str_root.get("/K")
  kids = kids if isinstance(kids, list) else [kids]
  if not r.check(len(kids) == 1, "structure tree has no single root element"):
    return None
  doc = build(kids[0], None)
  r.check(doc.std == "Document", f"root element is {doc.std}, not Document")
  return doc


def parent_tree(reader: PdfReader) -> dict[int, object]:
  out: dict[int, object] = {}

  def walk(node):
    node = node.get_object()
    nums = node.get("/Nums") or []
    for i in range(0, len(nums), 2):
      out[int(nums[i])] = nums[i + 1]
    for kid in node.get("/Kids") or []:
      walk(kid)

  walk(reader.trailer["/Root"]["/StructTreeRoot"]["/ParentTree"])
  return out


def same(a, b) -> bool:
  return (
    isinstance(a, IndirectObject)
    and isinstance(b, IndirectObject)
    and a.idnum == b.idnum
  )


def check_tagging(path: Path, reader: PdfReader, r: Report, exp: Expected):
  root = reader.trailer["/Root"]
  r.check(
    (root.get("/MarkInfo") or {}).get("/Marked") == True,  # noqa: E712
    "catalog /MarkInfo /Marked is not true",
  )
  if not r.check("/StructTreeRoot" in root, "PDF is not tagged"):
    return
  for i, page in enumerate(reader.pages, 1):
    r.check(page.get("/Tabs") == "/S", f"page {i}: /Tabs is not /S")

  content = page_content(path)
  doc = build_tree(reader, r)
  if doc is None:
    return
  elems = list(doc.walk())

  # Every marked-content sequence belongs to exactly one element.
  owner: dict[tuple[int, int], list[Elem]] = {}
  for e in elems:
    for k in e.kids:
      if not isinstance(k, Elem) and k[0] == "mc":
        owner.setdefault((k[1], k[2]), []).append(e)
  for p, dev in enumerate(content):
    for mcid in dev.order:
      n = len(owner.get((p, mcid), []))
      r.check(
        n == 1,
        f"page {p + 1} MCID {mcid} belongs to {n} structure elements",
      )
    r.check(
      len(dev.order) == len(set(dev.order)),
      f"page {p + 1} reuses MCIDs",
    )
    r.check(
      not dev.untagged.strip(),
      f"page {p + 1} has text that is neither tagged nor an artifact: "
      f"{dev.untagged.strip()[:60]!r}",
    )
  for (p, mcid), _ in owner.items():
    r.check(
      mcid in content[p].text,
      f"structure refers to MCID {mcid} not on page {p + 1}",
    )

  # The parent tree maps every MCID and annotation back to its element.
  ptree = parent_tree(reader)
  for p, page in enumerate(reader.pages):
    sp = page.get("/StructParents")
    if not r.check(sp is not None, f"page {p + 1} has no /StructParents"):
      continue
    arr = ptree.get(int(sp))
    arr = arr.get_object() if arr is not None else None
    if not r.check(
      isinstance(arr, ArrayObject),
      f"parent tree has no entry for page {p + 1}",
    ):
      continue
    for mcid in content[p].order:
      want = owner.get((p, mcid), [None])[0]
      got = arr[mcid] if mcid < len(arr) else None
      r.check(
        want is not None and same(got, want.ref),
        f"parent tree entry for page {p + 1} MCID {mcid} is wrong",
      )
    for a in page.get("/Annots") or []:
      sp_a = a.get_object().get("/StructParent")
      if sp_a is None:
        continue  # reported by check_links
      link = ptree.get(int(sp_a))
      link_e = next((e for e in elems if same(link, e.ref)), None)
      r.check(
        link_e is not None and link_e.std == "Link",
        f"annotation {a.idnum}: parent tree entry is not a Link element",
      )
      r.check(
        link_e is not None
        and any(
          not isinstance(k, Elem) and k[0] == "annot" and same(k[1], a)
          for k in link_e.kids
        ),
        f"annotation {a.idnum}: its Link element doesn't reference it",
      )

  # No empty elements.
  for e in elems:
    r.check(bool(e.kids), f"empty structure element {e.obj['/S']} ({e.std})")

  # Headings: H1 name > H2 sections > H3 entries, matching cv.tex.
  heads = [
    (int(e.std[1]), ws(e.text(content)))
    for e in elems
    if re.fullmatch(r"H[1-6]", e.std)
  ]
  r.check(all(e.std != "H" for e in elems), "untyped H headings (use H1-H6)")
  r.check(
    [t for lv, t in heads if lv == 1] == [exp.header[0]],
    f"H1 headings {[t for lv, t in heads if lv == 1]} != the name",
  )
  r.check(
    [t for lv, t in heads if lv == 2] == exp.sections,
    f"H2 headings {[t for lv, t in heads if lv == 2]} != sections",
  )
  want_h3 = [first for first, _ in exp.entries] + exp.projects
  r.check(
    sorted(t for lv, t in heads if lv == 3) == sorted(want_h3),
    f"H3 headings {[t for lv, t in heads if lv == 3]} != entries",
  )
  r.check(bool(heads) and heads[0][0] == 1, "first heading is not H1")
  for (a, ta), (b, tb) in pairwise(heads):
    r.check(b <= a + 1, f"heading level skipped: H{a} {ta!r} -> H{b} {tb!r}")

  # Attributes use PDF 1.7 values.
  classmap = root["/StructTreeRoot"].get("/ClassMap") or {}
  for name, attr in classmap.items():
    for a in attr if isinstance(attr, list) else [attr]:
      a = a.get_object()
      if "/ListNumbering" in a:
        r.check(
          a["/ListNumbering"] in LIST_NUMBERING,
          f"attribute class {name}: /ListNumbering {a['/ListNumbering']} "
          "is not a PDF 1.7 value",
        )

  # Lists: L > LI > Lbl + LBody, with the bullets from cv.tex.
  items = []
  for e in elems:
    if e.std == "L":
      for li in e.kids:
        r.check(
          isinstance(li, Elem) and li.std in ("LI", "Caption"),
          "list has a child that isn't LI",
        )
    if e.std == "LI":
      kinds = [k.std for k in e.kids if isinstance(k, Elem)]
      r.check(kinds == ["Lbl", "LBody"], f"list item has children {kinds}")
      for k in e.kids:
        if isinstance(k, Elem) and k.std == "Lbl":
          r.check(
            ws(k.text(content)) in BULLETS,
            f"list label is {k.text(content)!r}, not a bullet or dash",
          )
        if isinstance(k, Elem) and k.std == "LBody":
          # A nested list's items are counted on their own.
          items.append(ws(own_text(k, content)))
  r.check(
    [squash(i) for i in items] == [squash(i) for i in exp.items],
    f"list items in the structure ({len(items)}) != bullets in cv.tex "
    f"({len(exp.items)})",
  )

  # Links: text matches cv.tex.
  link_texts = sorted(ws(e.text(content)) for e in elems if e.std == "Link")
  r.check(
    link_texts == sorted(t for _, t in exp.links),
    f"Link elements read {link_texts}",
  )

  # Reading order: the structure, read in order, gives the page's text in
  # the order the page shows it.
  tree_text = squash(doc.text(content))
  page_text = squash("".join(p.get_text(sort=True) for p in pymupdf.open(path)))
  r.check(
    tree_text == page_text,
    "structure order differs from the visual reading order",
  )


# --------------------------------------------------------------------------
# Layout
# --------------------------------------------------------------------------


def luminance(rgb: int) -> float:
  def ch(c: float) -> float:
    c /= 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

  r, g, b = (rgb >> 16) & 255, (rgb >> 8) & 255, rgb & 255
  return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def check_layout(path: Path, r: Report) -> None:
  for page in pymupdf.open(path):
    n = page.number + 1
    w, h = page.rect.width, page.rect.height
    lines, small, faint = [], set(), set()
    # Measure visible glyphs only: tagging adds a real space character after
    # each word (so extractors see word breaks), and a space at the end of a
    # line may extend past the margin without anything visible being there.
    for block in page.get_text("rawdict")["blocks"]:
      for line in block.get("lines", []):
        box, text = pymupdf.Rect(), ""
        for s in line["spans"]:
          chars = [c for c in s["chars"] if c["c"].strip()]
          if not chars:
            continue
          text += "".join(c["c"] for c in s["chars"])
          for c in chars:
            box |= pymupdf.Rect(c["bbox"])
          if s["size"] < MIN_FONT_PT - 0.05:
            small.add(f"{text[:30]!r} {s['size']:.1f}pt")
          contrast = 1.05 / (luminance(s["color"]) + 0.05)
          if contrast < MIN_CONTRAST:
            faint.add(f"{text[:30]!r} {contrast:.1f}:1")
        if not box.is_empty:
          lines.append((box, ws(text)))

    for box, text in lines:
      r.check(
        box.x0 >= MARGIN_X - 0.5 and box.x1 <= w - MARGIN_X + 0.5,
        f"page {n}: text in the side margin (overfull line?): {text[:40]!r}",
      )
      r.check(
        box.y0 >= MIN_EDGE and box.y1 <= h - MIN_EDGE,
        f"page {n}: text too close to the top/bottom edge: {text[:40]!r}",
      )
    for i, (a, ta) in enumerate(lines):
      for b, tb in lines[i + 1 :]:
        inter = a & b
        r.check(
          inter.is_empty or inter.height < 1.5,
          f"page {n}: lines overlap: {ta[:30]!r} / {tb[:30]!r}",
        )
    r.check(not small, f"page {n}: text under {MIN_FONT_PT}pt: {small}")
    r.check(not faint, f"page {n}: low-contrast text: {faint}")


def render(path: Path, out: Path) -> None:
  out.mkdir(parents=True, exist_ok=True)
  for page in pymupdf.open(path):
    for dpi in (110, 300):
      page.get_pixmap(dpi=dpi).save(
        out / f"page-{page.number + 1}-{dpi}dpi.png"
      )


def main() -> int:
  ap = argparse.ArgumentParser(
    description=__doc__,
    formatter_class=argparse.RawDescriptionHelpFormatter,
  )
  ap.add_argument("pdf", type=Path)
  ap.add_argument("tex", type=Path)
  ap.add_argument(
    "--render", type=Path, help="write page images (110, 300 dpi) here"
  )
  args = ap.parse_args()

  exp = parse_source(args.tex)
  r = Report()
  reader = check_integrity(args.pdf, r)
  if reader is not None:
    check_metadata(reader, r, exp)
    check_fonts(args.pdf, reader, r)
    check_links(args.pdf, reader, r, exp)
    check_tagging(args.pdf, reader, r, exp)
    check_layout(args.pdf, r)
  if args.render:
    render(args.pdf, args.render)

  print(f"PDF check: {r.passes} passed, {len(r.failures)} failed")
  for f in r.failures:
    print(f"  FAIL {f}")
  return 1 if r.failures else 0


if __name__ == "__main__":
  sys.exit(main())
