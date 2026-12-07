#!/usr/bin/env python3
"""ATS readiness check for the compiled CV.

Commercial applicant tracking systems can't be run in CI, so this script
does the next best thing: it extracts the PDF text layer with four
independent parsers and checks the text against what cv.tex says should be
there.

  * pypdf       - a stream-order extractor, like simple ATS parsers
  * pdfminer    - a layout-analyzing extractor, like many ATS (and the
                  libraries they build on), which groups text into blocks
  * pymupdf     - MuPDF, a C engine with its own font and text handling
  * poppler     - Poppler's pdftotext, the engine behind many ATS and
                  document converters. Needs Poppler installed: skipped
                  with a message if it isn't, except in CI, where it fails

Checks
  PDF       page count, A4 size, metadata, language, no encryption,
            embedded fonts, no images or form fields
  Text      only "safe" characters (no U+2010 hyphens, soft hyphens,
            ligature glyphs, private-use or replacement characters),
            no glued words, no words hyphenated across lines
  Content   (derived from cv.tex) header lines, section headings in order,
            every entry's "Role | Org" + "Dates | Location" lines adjacent,
            every bullet present in order, every PDF keyword in the visible
            text, every link present as a clickable annotation

Usage: ats_check.py build/Amir_Ziaei_CV.pdf src/cv.tex
                    [--max-pages N] [--dump DIR]
Exit code 0 = all checks passed, 1 = failures (listed on stdout).
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf
from pdfminer.high_level import extract_text as pdfminer_extract
from pypdf import PdfReader

A4_PT = (595.28, 841.89)
MAX_TOKEN_LEN = 40

# Non-ASCII characters that ATS tools handle well. Letters with diacritics
# (category L*) are also allowed.
# Below: en/em dash, curly quotes, bullet, middle dot, euro, pound, ellipsis,
# multiplication sign.
SAFE_NON_ASCII = set(
  "\u2013\u2014\u2019\u2018\u201c\u201d\u2022\u00b7\u20ac\u00a3\u2026\u00d7"
)

FORBIDDEN = {
  "\u2010": "U+2010 HYPHEN (breaks keyword/URL matching; should be '-')",
  "\u2011": "U+2011 NON-BREAKING HYPHEN",
  "\u00ad": "U+00AD SOFT HYPHEN",
  "\ufffd": "U+FFFD REPLACEMENT CHARACTER (glyph without Unicode mapping)",
  "\u200b": "U+200B ZERO WIDTH SPACE",
  "\u200c": "U+200C ZERO WIDTH NON-JOINER",
  "\u200d": "U+200D ZERO WIDTH JOINER",
  "\ufeff": "U+FEFF BYTE ORDER MARK",
}


# --------------------------------------------------------------------------
# Minimal LaTeX reader for the macros defined in cv.cls
# --------------------------------------------------------------------------


def strip_comments(tex: str) -> str:
  return re.sub(r"(?<!\\)%.*", "", tex)


def read_group(s: str, i: int) -> tuple[str, int]:
  """Read a {...} group starting at or after index i; return (body, end)."""
  while s[i].isspace():
    i += 1
  if s[i] != "{":
    raise ValueError(f"expected '{{' at offset {i}: {s[i : i + 30]!r}")
  depth, j = 0, i
  while True:
    c = s[j]
    if c == "\\":
      j += 2
      continue
    if c == "{":
      depth += 1
    elif c == "}":
      depth -= 1
      if depth == 0:
        return s[i + 1 : j], j + 1
    j += 1


def macro_args(tex: str, name: str, n: int) -> list[list[str]]:
  out = []
  for m in re.finditer(rf"\\{name}(?![A-Za-z])", tex):
    i, args = m.end(), []
    for _ in range(n):
      body, i = read_group(tex, i)
      args.append(body)
    out.append(args)
  return out


def tex_to_text(s: str) -> str:
  """Render the LaTeX subset used in cv.tex the way it appears in the PDF."""

  def unwrap(cmd: str, keep: int, src: str) -> str:
    # \cmd{a}{b}... -> argument number `keep` (1-based)
    nargs = {"href": 2}.get(cmd, 1)
    while True:
      m = re.search(rf"\\{cmd}(?![A-Za-z])", src)
      if not m:
        return src
      i, args = m.end(), []
      for _ in range(nargs):
        body, i = read_group(src, i)
        args.append(body)
      src = src[: m.start()] + args[keep - 1] + src[i:]

  # \cvrole{Title}{dates} -> "Title (dates)"; \cvdot -> " · "
  s = re.sub(r"\\cvdot(?![A-Za-z])", " \u00b7 ", s)
  while m := re.search(r"\\cvrole(?![A-Za-z])", s):
    title, i = read_group(s, m.end())
    dates, i = read_group(s, i)
    s = s[: m.start()] + f"{title} ({dates})" + s[i:]
  s = unwrap("href", 2, s)
  for cmd in ("url", "textbf", "textit", "emph", "mbox"):
    s = unwrap(cmd, 1, s)
  en, em = "\u2013", "\u2014"
  lsq, rsq, ldq, rdq = "\u2018", "\u2019", "\u201c", "\u201d"
  replacements = [
    ("~", " "),
    (r"\textasciitilde{}", "~"),
    (r"\cvsep", " | "),
    (r"\textendash{}", en),
    (r"\textendash", en),
    (r"\&", "&"),
    (r"\%", "%"),
    (r"\_", "_"),
    (r"\#", "#"),
    (r"\@", ""),
    (r"\\", " "),
    ("---", em),
    ("--", en),
    ("``", ldq),
    ("''", rdq),
    ("`", lsq),
    ("'", rsq),
  ]
  for a, b in replacements:
    s = s.replace(a, b)
  leftover = re.findall(r"\\[A-Za-z]+", s)
  if leftover:
    raise ValueError(
      f"ats_check: unsupported LaTeX command(s) {leftover} in {s!r}"
    )
  return re.sub(r"\s+", " ", s.replace("{", "").replace("}", "")).strip()


@dataclass
class Expected:
  header: list[str]
  sections: list[str]
  entries: list[tuple[str, str]]  # (first line, second line)
  projects: list[str]
  roles: list[str]  # \cvroles lines
  items: list[str]
  keywords: list[str]
  links: list[tuple[str, str]]  # (URL, visible text)
  title: str
  author: str


def parse_source(path: Path) -> Expected:
  raw = path.read_text(encoding="utf-8")
  tex = strip_comments(raw)
  body = tex[tex.index(r"\begin{document}") :]

  (name, headline, contact), *_ = macro_args(body, "cvheader", 3)
  meta = macro_args(tex, "cvmeta", 3)
  if not meta:
    raise ValueError("cv.tex has no \\cvmeta: PDF metadata would be empty")
  author, title, keywords = meta[0]

  entries = [
    (
      # An entry with an empty role (its roles on a \cvroles line) is
      # headed by the organization alone.
      f"{tex_to_text(org)} | {tex_to_text(role)}"
      if role.strip()
      else tex_to_text(org),
      f"{tex_to_text(dates)} | {tex_to_text(loc)}",
    )
    for org, loc, role, dates in macro_args(body, "cventry", 4)
  ]
  projects = [
    f"{tex_to_text(n)} | {tex_to_text(t)}"
    for n, t, _ in macro_args(body, "cvproject", 3)
  ]
  roles = [tex_to_text(n) for (n,) in macro_args(body, "cvroles", 1)]
  # A nested list ends its parent item's own text: the parent is its label
  # (e.g. "Sony - PlayStation:"), then each nested item counts as a bullet.
  items = [
    tex_to_text(m.group(1).replace(r"\begin{itemize}", ""))
    for m in re.finditer(
      r"\\item\s+(.*?)(?=\\item(?![A-Za-z])|\\end\{itemize\})", body, re.S
    )
  ]
  links = [(u, tex_to_text(t)) for u, t in macro_args(body, "href", 2)] + [
    (u, u) for (u,) in macro_args(body, "url", 1)
  ]

  return Expected(
    # The contact block may span several lines, separated by "\\".
    header=[
      tex_to_text(name),
      tex_to_text(headline),
      *(tex_to_text(line) for line in contact.split("\\\\")),
    ],
    sections=[tex_to_text(s) for (s,) in macro_args(body, "section", 1)],
    entries=entries,
    projects=projects,
    roles=roles,
    items=items,
    keywords=[k.strip() for k in keywords.split(",") if k.strip()],
    links=links,
    title=tex_to_text(title),
    author=tex_to_text(author),
  )


# --------------------------------------------------------------------------
# Checks
# --------------------------------------------------------------------------


@dataclass
class Report:
  failures: list[str] = field(default_factory=list)
  passes: int = 0

  def check(self, ok: bool, msg: str) -> bool:
    if ok:
      self.passes += 1
    else:
      self.failures.append(msg)
    return ok


def lines_of(text: str) -> list[str]:
  return [
    re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines() if ln.strip()
  ]


def squash(s: str) -> str:
  return re.sub(r"\s+", "", s)


def check_pdf(
  reader: PdfReader, r: Report, max_pages: int, exp: Expected
) -> None:
  r.check(not reader.is_encrypted, "PDF is encrypted")
  n = len(reader.pages)
  r.check(n <= max_pages, f"PDF has {n} pages (max {max_pages})")

  for i, page in enumerate(reader.pages, 1):
    w, h = float(page.mediabox.width), float(page.mediabox.height)
    r.check(
      abs(w - A4_PT[0]) < 1 and abs(h - A4_PT[1]) < 1,
      f"page {i} is {w:.0f}x{h:.0f}pt, not A4",
    )

    res = page.get("/Resources") or {}
    for xname, xobj in (res.get("/XObject") or {}).items():
      r.check(
        xobj.get_object().get("/Subtype") != "/Image",
        f"page {i} contains image {xname}",
      )

    for fname, font in (res.get("/Font") or {}).items():
      font = font.get_object()
      fonts = [font] + [
        d.get_object() for d in font.get("/DescendantFonts", [])
      ]
      embedded = any(
        any(
          k in (f.get("/FontDescriptor") or {})
          for k in ("/FontFile", "/FontFile2", "/FontFile3")
        )
        for f in fonts
      )
      r.check(
        embedded or font.get("/Subtype") == "/Type3",
        f"font {fname} ({font.get('/BaseFont')}) is not embedded",
      )

  r.check(
    "/AcroForm" not in reader.trailer["/Root"], "PDF contains form fields"
  )
  r.check(
    bool(reader.trailer["/Root"].get("/Lang")),
    "PDF has no document language (/Lang)",
  )

  meta = reader.metadata or {}
  for key in ("/Title", "/Author", "/Subject", "/Keywords"):
    r.check(bool(meta.get(key)), f"PDF metadata {key} is empty")
  r.check(
    meta.get("/Title") == exp.title,
    f"PDF title {meta.get('/Title')!r} != {exp.title!r}",
  )

  annots = {
    a.get_object().get("/A", {}).get("/URI")
    for page in reader.pages
    for a in page.get("/Annots", []) or []
  }
  for url, _ in exp.links:
    r.check(url in annots, f"link {url} is not a clickable annotation")


def check_text(text: str, parser: str, r: Report, exp: Expected) -> None:
  r.check(bool(text.strip()), f"[{parser}] PDF has no text layer")

  bad = {}
  for ch in text:
    if ch in FORBIDDEN:
      bad[ch] = FORBIDDEN[ch]
    elif ord(ch) > 127 and ch not in SAFE_NON_ASCII:
      cat = unicodedata.category(ch)
      if not cat.startswith("L") and not ch.isspace():
        name = unicodedata.name(ch, "?")
        bad[ch] = f"U+{ord(ch):04X} {name} (category {cat})"
      elif 0xFB00 <= ord(ch) <= 0xFB4F:
        bad[ch] = (
          f"U+{ord(ch):04X} ligature glyph (keywords like 'fi' won't match)"
        )
      elif 0xE000 <= ord(ch) <= 0xF8FF:
        bad[ch] = f"U+{ord(ch):04X} private-use character"
  for desc in bad.values():
    r.check(False, f"[{parser}] unsafe character: {desc}")
  if not bad:
    r.passes += 1

  # Long tokens with "/" or "@" are URLs, paths or emails, not glued words.
  tokens = text.split()
  glued = [
    t
    for t in tokens
    if len(t) > MAX_TOKEN_LEN and "/" not in t and "@" not in t
  ]
  r.check(
    not glued,
    f"[{parser}] words glued together (missing spaces): {glued[:3]}",
  )

  broken = re.findall(r"[A-Za-z]{2,}-\n[a-z]", text)
  r.check(not broken, f"[{parser}] words hyphenated across lines: {broken[:3]}")

  lines = lines_of(text)

  for want in exp.header:
    r.check(want in lines, f"[{parser}] header line missing or split: {want!r}")

  idx = -1
  for sec in exp.sections:
    pos = next((i for i, ln in enumerate(lines) if ln == sec and i > idx), None)
    if r.check(
      pos is not None,
      f"[{parser}] section heading {sec!r} missing or out of order",
    ):
      idx = pos

  for first, second in exp.entries:
    ok = any(
      lines[i] == first and lines[i + 1] == second
      for i in range(len(lines) - 1)
    )
    r.check(
      ok,
      f"[{parser}] entry lines not kept together: {first!r} / {second!r}",
    )

  for proj in exp.projects:
    r.check(
      proj in lines,
      f"[{parser}] project heading missing or split: {proj!r}",
    )

  for line in exp.roles:
    r.check(
      line in lines,
      f"[{parser}] roles line missing or split: {line!r}",
    )

  flat, pos = squash(text), 0
  for item in exp.items:
    found = flat.find(squash(item), pos)
    if r.check(
      found >= 0,
      f"[{parser}] bullet missing, altered or out of order: {item[:70]!r}",
    ):
      pos = found

  low = text.lower()
  for kw in exp.keywords:
    r.check(
      kw.lower() in low,
      f"[{parser}] PDF keyword {kw!r} does not appear in the visible text",
    )


def main() -> int:
  ap = argparse.ArgumentParser(
    description=__doc__,
    formatter_class=argparse.RawDescriptionHelpFormatter,
  )
  ap.add_argument("pdf", type=Path)
  ap.add_argument("tex", type=Path)
  ap.add_argument("--max-pages", type=int, default=1)
  ap.add_argument(
    "--dump",
    type=Path,
    help="write extracted text per parser to this directory",
  )
  args = ap.parse_args()

  exp = parse_source(args.tex)
  reader = PdfReader(args.pdf)
  texts = {
    "pypdf": "\n".join(p.extract_text() or "" for p in reader.pages),
    "pdfminer": pdfminer_extract(str(args.pdf)),
    "pymupdf": "\n".join(
      p.get_text(sort=False) for p in pymupdf.open(args.pdf)
    ),
  }
  skipped = ""
  if shutil.which("pdftotext"):
    texts["poppler"] = subprocess.run(
      ["pdftotext", "-enc", "UTF-8", str(args.pdf), "-"],
      capture_output=True,
      text=True,
      encoding="utf-8",
      check=True,
    ).stdout
  elif os.environ.get("CI"):
    print("ATS check: FAIL pdftotext (Poppler) is not installed")
    return 1
  else:
    skipped = " SKIPPED poppler: pdftotext is not installed (see README)"

  if args.dump:
    args.dump.mkdir(parents=True, exist_ok=True)
    for parser, text in texts.items():
      (args.dump / f"{parser}.txt").write_text(text, encoding="utf-8")

  r = Report()
  check_pdf(reader, r, args.max_pages, exp)
  for parser, text in texts.items():
    check_text(text, parser, r, exp)

  print(
    f"ATS check: {r.passes} passed, {len(r.failures)} failed "
    f"({len(exp.sections)} sections, {len(exp.entries)} entries, "
    f"{len(exp.items)} bullets, {len(exp.links)} links, "
    f"{len(exp.keywords)} keywords; parsers: {', '.join(texts)})"
  )
  if skipped:
    print(skipped)
  for f in r.failures:
    print(f"  FAIL {f}")
  return 1 if r.failures else 0


if __name__ == "__main__":
  sys.exit(main())
