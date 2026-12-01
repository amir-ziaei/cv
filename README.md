# CV

My personal CV, written in LaTeX. It is one page long, ATS-friendly, and
designed to be easy to read on screen and in print.

## Setup

You need [TeX Live](https://tug.org/texlive/) and [mise](https://mise.jdx.dev).
mise installs every other tool at the version this repo pins.

**macOS**, with [Homebrew](https://brew.sh) (MacTeX is TeX Live for macOS):

```bash
brew install --cask mactex-no-gui
brew install mise
```

**Linux** (Debian, Ubuntu):

```bash
sudo apt update
sudo apt install git curl texlive-xetex texlive-latex-extra latexmk chktex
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

| Command           | What it does                                    |
| ----------------- | ----------------------------------------------- |
| `mise run build`  | Build the PDF                                   |
| `mise run clean`  | Delete everything generated (all ignored files) |
| `mise run format` | Format every file                               |
| `mise run check`  | Run every check and build the PDF, as CI does   |
| `mise tasks`      | List all tasks, including each individual check |

## Project structure

| Path                   | Contents                                     |
| ---------------------- | -------------------------------------------- |
| `src/`                 | The CV: `cv.tex`, `cv.cls`, fonts, latexmkrc |
| `scripts/ats_check.py` | The ATS check                                |
| `mise.toml`            | Tool versions and tasks                      |
| `package.json`         | Prettier and markdownlint                    |
| `pyproject.toml`       | Python tools and libraries                   |

## Checks

- **Formatting:** Prettier (Markdown, YAML, JSON), ruff (Python), tex-fmt
  (LaTeX) and tombi (TOML), all with the same style: 2-space indent, LF line
  endings, 80 columns (`.editorconfig`).
- **Linting:** chktex (LaTeX), ruff (Python), tombi (TOML), markdownlint,
  actionlint (CI workflow).
- **Spelling:** typos (every file) and cspell (`src/cv.tex`), in American
  English. Add names cspell doesn't know to `cspell.words` in `package.json`.
- **Build:** no LaTeX warnings.
- **ATS:** `scripts/ats_check.py` reads the PDF's text with two parsers, pypdf
  and pdfminer, and checks it against `src/cv.tex`: one A4 page, metadata set,
  every line, bullet and link present and in order, and no characters or layouts
  that break parsing. What each parser read is saved to `build/ats/`.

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
| ruff, pypdf, pdfminer.six                           | `pyproject.toml` | `uv lock --upgrade-package <name>`                                 |
