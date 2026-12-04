% cv.cls - single-column CV class, built to parse cleanly in ATS tools.
%
% Design rules:
%   * One column, reading order = source order (no minipages, floats, tikz).
%   * Real text only: no skill bars, icons or images.
%   * Content is written in normal case; styling never rewrites the text layer.
%   * PDF metadata (title, author, keywords, language) is set via \cvmeta.
%
% Compile with XeLaTeX; see latexmkrc.

\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{cv}[2026/12/01 Single-column ATS-friendly CV]

\LoadClass[10pt]{article}

% ---------------------------------------------------------------- Page
\RequirePackage[a4paper, hmargin=1.6cm, vmargin=1.3cm]{geometry}
\pagestyle{empty}
\setlength{\parindent}{0pt}
\setlength{\parskip}{0pt}
\frenchspacing % single space after full stops (CV convention)
\raggedright%
% Never hyphenate: a word split across lines ("Java-/Script", "front-/end")
% is no longer one keyword in the extracted text.
\hyphenpenalty=10000
\exhyphenpenalty=10000

% ---------------------------------------------------------------- Colors
\RequirePackage{xcolor}
\definecolor{cvtext}{HTML}{1A1A1A}
\definecolor{cvaccent}{HTML}{1F4E79}
\definecolor{cvmuted}{HTML}{4D4D4D}
% Set the text color here, not as a fontspec Color option: a font-level color
% overrides every \color command, which would hide the accent and muted colors.
\AtBeginDocument{\color{cvtext}}

% ---------------------------------------------------------------- Fonts
\RequirePackage{fontspec}
\defaultfontfeatures{Ligatures=TeX}
\setmainfont{Lato}[
  Path           = fonts/lato/,
  Extension      = {.ttf},
  UprightFont    = *-Reg,
  BoldFont       = *-Bol,
  ItalicFont     = *-RegIta,
  BoldItalicFont = *-BolIta,
]
\newfontfamily\cvnamefont{Lato-Lig}[Path=fonts/lato/, Extension=.ttf]
% Lato 1.x on purpose: under XeLaTeX, Lato 2.x maps "-" to U+2010 in the PDF
% text layer (breaking URL/keyword matching in ATS) and loses word spaces in
% some extractors. Lato 1.x extracts as plain ASCII "-" with correct spacing.

% ---------------------------------------------------------------- Sections
\RequirePackage{titlesec}
\titleformat{\section}
{\color{cvaccent}\normalsize\bfseries\addfontfeature{LetterSpace=8}}
{}{0pt}{}
[{\color{cvaccent}\titlerule[0.6pt]}]
\titlespacing*{\section}{0pt}{9pt}{5pt}

% ---------------------------------------------------------------- Lists
\RequirePackage{enumitem}
\RequirePackage{needspace}
\setlist[itemize]{
  label     = \textbullet,
  leftmargin= 1.1em,
  labelsep  = 0.5em,
  topsep    = 2pt,
  itemsep   = 1.5pt,
  parsep    = 0pt,
  partopsep = 0pt,
  % Never split a bullet across pages.
  before    = {\interlinepenalty=10000\relax},
}

% ---------------------------------------------------------------- Links
\RequirePackage[hidelinks]{hyperref}
\urlstyle{same}

% \cvmeta{author}{title}{keywords}: PDF document properties.
\newcommand{\cvmeta}[3]{%
  \hypersetup{
    pdfauthor   = {#1},
    pdftitle    = {#2},
    pdfsubject  = {Curriculum Vitae},
    pdfkeywords = {#3},
    pdflang     = {en-US},
  }%
}

% ---------------------------------------------------------------- Header
% \cvheader{Full Name}{Headline}{contact line}
\newcommand{\cvsep}{\ |\ }
\newcommand{\cvheader}[3]{%
  {%
    {\cvnamefont\fontsize{26pt}{30pt}\selectfont #1\par}\vspace{3pt}%
    {\color{cvaccent}\large #2\par}\vspace{3pt}%
    {\color{cvmuted}\small #3\par}%
  }%
  \vspace{2pt}%
}

% ---------------------------------------------------------------- Entries
% \cvsummary{text}
\newcommand{\cvsummary}[1]{#1\par}

% Entry headings are deliberately left-aligned on contiguous lines (no \hfill):
% layout-analyzing parsers (pdfminer and many ATS built on it) split text
% separated by large horizontal gaps into separate blocks, which detaches
% dates and locations from the job they belong to.

% \cventry{Organization}{Location}{Role}{Dates}
% Followed by an itemize block with the bullets.
% Needspace keeps an entry's heading on the same page as its first bullets.
\newcommand{\cventry}[4]{%
  \par\addvspace{6pt}%
  \Needspace{3.5\baselineskip}%
  {\bfseries #1}\cvsep{\color{cvaccent}#3}\par
  {\color{cvmuted}\small #4\cvsep#2\par}%
  \addvspace{1pt}%
}

% \cvproject{Name}{Tech stack}{link (use \url{})}
\newcommand{\cvproject}[3]{%
  \par\addvspace{6pt}%
  {\bfseries #1}\cvsep\textit{#2}\par
  {\color{cvmuted}\small #3\par}%
  \addvspace{1pt}%
}

% \cvskill{Category}{comma-separated list}
\newcommand{\cvskill}[2]{%
  {\bfseries #1:} #2\par\addvspace{1.5pt}%
}

\endinput
