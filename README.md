# CV

My personal CV, written in LaTeX. It is one page long, ATS-friendly, designed to
be easy to read on screen and in print, and a tagged, accessible PDF (PDF/UA-1,
validated with veraPDF).

## Setup

You need [TeX Live](https://tug.org/texlive/) 2026 or later (for LuaLaTeX's PDF
tagging) and [mise](https://mise.jdx.dev). mise installs every other tool at the
version this repo pins. Two checks need more: the ATS check reads the PDF with
[Poppler](https://poppler.freedesktop.org) too, and the PDF/UA check needs
[Docker](https://www.docker.com) running. Without them, `mise run check` skips
that part and says so; CI always runs both.

**macOS**, with [Homebrew](https://brew.sh) (MacTeX is TeX Live for macOS):

```bash
brew install --cask mactex-no-gui
brew install mise poppler
```

**Linux** (Debian, Ubuntu):

```bash
sudo apt update
sudo apt install git curl texlive-luatex texlive-latex-extra latexmk chktex poppler-utils
curl https://mise.run | sh
```

**Windows**: install [WSL](https://learn.microsoft.com/windows/wsl/install) and
follow the Linux steps in its Ubuntu terminal.

Then open a new terminal in the repo's root directory (where `mise.toml` is) and
run the commands below. Run every command in this README from that directory.

```bash
mise trust
mise install
mise run check
```

This builds the PDF to `build/Amir_Ziaei_CV.pdf` and runs every check.

In VS Code, install the recommended extensions when prompted. Saving a file then
formats it the same way `mise run format` does.

## Making a change

1. Edit `src/cv.tex` (content) or `src/cv.cls` (layout).
2. Run `mise run format`, then `mise run check`.
3. Open a pull request. CI runs the same checks.

## Commands

| Command                          | What it does                                    |
| -------------------------------- | ----------------------------------------------- |
| `mise run build`                 | Build the PDF                                   |
| `mise run clean`                 | Delete everything generated (all ignored files) |
| `mise run format`                | Format every file                               |
| `mise run check`                 | Build the PDF and run every check               |
| `mise run build:ci`              | Build the PDF in CI's TeX Live image (Docker)   |
| `mise run check:ci`              | Run exactly what CI runs, using `build:ci`      |
| `mise run check:reproducible`    | Build twice and check the PDFs are identical    |
| `mise run diff:visual <ref.pdf>` | Compare the PDF with an earlier one, as images  |
| `mise tasks`                     | List all tasks, including each individual check |

## Project structure

| Path                     | Contents                                               |
| ------------------------ | ------------------------------------------------------ |
| `src/`                   | The CV: `cv.tex`, `cv.cls`, `cv.lua`, fonts, latexmkrc |
| `scripts/ats_check.py`   | The ATS check                                          |
| `scripts/pdf_check.py`   | The PDF check (structure, tagging, layout)             |
| `scripts/visual_diff.py` | Visual comparison of two PDFs                          |
| `mise.toml`              | Tool versions and tasks                                |
| `package.json`           | Prettier and markdownlint                              |
| `pyproject.toml`         | Python tools and libraries                             |

## Checks

- **Formatting:** Prettier (Markdown, YAML, JSON), ruff (Python), tex-fmt
  (LaTeX) and tombi (TOML), all with the same style: 2-space indent, LF line
  endings, 80 columns (`.editorconfig`).
- **Linting:** chktex (LaTeX), ruff (Python), tombi (TOML), markdownlint,
  actionlint (CI workflow).
- **Spelling:** typos (every file) and cspell (`src/cv.tex`), in American
  English. Add names cspell doesn't know to `cspell.words` in `package.json`.
- **Build:** LuaLaTeX, via `src/latexmkrc`, with no LaTeX warnings. The build is
  reproducible: the PDF's dates come from the last commit (`SOURCE_DATE_EPOCH`),
  so the same commit always gives the same bytes. CI builds in a TeX Live Docker
  image pinned by digest (`TEXLIVE_IMAGE` in `mise.toml`); `mise run build:ci`
  builds in the same image, so its PDF is byte-identical to CI's.
  `mise run build` (and LaTeX Workshop) use your own TeX Live instead: faster,
  but its package versions can differ from CI's. `src/cv.cls` supports both the
  LaTeX kernel TeX Live 2026 shipped with (2025-11-01) and later ones, whose
  tagged lists and headings work differently.
- **ATS:** `scripts/ats_check.py` reads the PDF's text with four parsers, pypdf,
  pdfminer, PyMuPDF and Poppler (`pdftotext`), and checks it against
  `src/cv.tex`: one A4 page, metadata set, every line, bullet and link present
  and in order, and no characters or layouts that break parsing. What each
  parser read is saved to `build/ats/`.
- **PDF:** `scripts/pdf_check.py` checks the file itself: it parses cleanly,
  metadata and XMP match `\cvmeta`, fonts are embedded Lato subsets with Unicode
  maps, links are exactly those in `src/cv.tex`, and the tag structure is valid
  (headings H1 name > H2 sections > H3 entries, lists, links, reading order)
  with nothing untagged. It also fails on text in the margins, overlapping
  lines, text under 8.5 pt or low contrast. Page images are saved to
  `build/render/`.
- **PDF/UA:** [veraPDF](https://verapdf.org) validates the PDF against PDF/UA-1;
  its report is saved to `build/verapdf.txt`. Passing it is automated
  validation, not a full PDF/UA audit, which also needs a person to review the
  document.

CI runs all of them on every pull request. To block merging when they fail, mark
both CI jobs as required in the GitHub branch protection settings for `main`.

When every check passes on `main`, CI publishes the PDF to GitHub Pages:
<https://amir-ziaei.github.io/cv/Amir_Ziaei_CV.pdf>.

## Updating tools

Only releases at least 14 days old are installed: mise, npm (`.npmrc`), uv
(`pyproject.toml`) and Renovate all enforce this.

[Renovate](https://docs.renovatebot.com) opens a pull request when a pinned
version has a new release, and refreshes its lockfile.

To update a tool by hand, change its version, refresh the lockfile, then run
`mise run check`:

| Tools                                               | Version in       | Refresh the lockfile with                                          |
| --------------------------------------------------- | ---------------- | ------------------------------------------------------------------ |
| Node, Python, uv, tex-fmt, tombi, actionlint, typos | `mise.toml`      | `mise lock --platform macos-arm64,macos-x64,linux-x64,linux-arm64` |
| Prettier, markdownlint, cspell                      | `package.json`   | `npm install`                                                      |
| ruff, pypdf, pdfminer.six, PyMuPDF                  | `pyproject.toml` | `uv lock --upgrade-package <name>`                                 |
| TeX Live, veraPDF (Docker images, by digest)        | `mise.toml`      | (none: update the tag and digest)                                  |
