% cv.cls - single-column CV class, built to parse cleanly in ATS tools.
%
% Design rules:
%   * One column, reading order = source order (no minipages, floats, tikz).
%   * Real text only: no skill bars, icons or images.
%   * Content is written in normal case; styling never rewrites the text layer.
%   * PDF metadata (title, author, keywords) is set via \cvmeta; the language
%     is set by \DocumentMetadata in cv.tex.
%   * Tagged PDF (PDF/UA-1): headings, paragraphs, lists and links are tagged
%     by LaTeX's own tagging code, enabled by \DocumentMetadata in cv.tex.
%
% Compile with LuaLaTeX; see latexmkrc. XeLaTeX can't produce a correctly
% tagged PDF (no real space characters in the text layer).

\NeedsTeXFormat{LaTeX2e}[2025/11/01]
\ProvidesClass{cv}[2026/12/06 Single-column ATS-friendly tagged CV]

\ifdefined\directlua\else
\ClassError{cv}{Compile with LuaLaTeX}{Tagging needs LuaLaTeX, see latexmkrc}
\fi
\IfDocumentMetadataF{%
  \ClassError{cv}{Missing \protect\DocumentMetadata}
  {Start cv.tex with \protect\DocumentMetadata{tagging=on}}%
}
% The CV has no math, so don't generate MathML for it. Don't embed the CSS
% files (for converting the PDF to HTML) that tagging attaches by default:
% a CV should have no attachments.
\tagpdfsetup{
  math/mathml/luamml/load = false,
  attach-css              = false,
  % LaTeX marks bullet lists /Unordered, a PDF 2.0 value; this is PDF 1.7,
  % where a bullet list is /Disc (ISO 32000-1, table 347).
  role/new-attribute      = {itemize}{/O /List /ListNumbering /Disc},
}
% Leave the non-standard /PTEX.FullBanner key out of the Info dictionary.
% (Producer and Creator still say what made the PDF.)
\directlua{pdf.setsuppressoptionalinfo(1)}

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
% some extractors. Lato 1.x extracts as plain ASCII "-" with correct spacing
% (scripts/ats_check.py checks for both).

% ---------------------------------------------------------------- Tagging
% Paragraphs are tagged P by default. \cvtagas{H1} makes the paragraphs of
% the current group headings instead, giving the hierarchy
% name (H1) > section (H2) > entry (H3).
\newcommand{\cvtagas}[1]{\tagpdfsetup{para/tag=#1}}

% ---------------------------------------------------------------- Sections
% \section{Title}: an H2 heading with a rule under it, and a bookmark.
% Defined here rather than with titlesec: LaTeX's tagging code reimplements
% \section (from the 2026-06-01 kernel, with templates) in ways titlesec
% can't follow. The spacing is what titlesec gave (\titlespacing* 9pt/5pt
% and a \titlerule[0.6pt] under the title).
\newcounter{cvsection}
\RenewDocumentCommand{\section}{s m}{%
  \par\addpenalty{\@secpenalty}\addvspace{9pt}%
  \stepcounter{cvsection}%
  \pdfbookmark[1]{#2}{cvsection.\arabic{cvsection}}%
  {%
    \cvtagas{H2}\raggedright\interlinepenalty\@M
    \color{cvaccent}\normalsize\bfseries\addfontfeature{LetterSpace=8}%
    #2\strut\par
  }%
  \nobreak%
  {\color{cvaccent}\hrule height 0.6pt}%
  % The penalty after the skip keeps it from merging with the \addvspace of
  % the next entry, as with titlesec.
  \nobreak\vskip 5pt\relax\nobreak%
  \@afterheading
}

% ---------------------------------------------------------------- Lists
% With tagging, LaTeX replaces enumitem with its own tagged lists. From the
% 2026-06-01 kernel they read these enumitem keys; older kernels ignore
% them, so the same values are set on their list templates below.
\RequirePackage{enumitem}
\RequirePackage{needspace}
\setlist[itemize]{
  label      = \textbullet,
  leftmargin = 1.1em,
  labelsep   = 0.5em,
  labelwidth = 0.6em, % leftmargin - labelsep: the bullet sits at the margin
  topsep     = 2pt,
  itemsep    = 1.5pt,
  parsep     = 0pt,
  partopsep  = 0pt,
}
% The 2026-06-01 kernel takes the space after a list from its default
% \topsep, not from topsep above, so set it to match.
\IfFormatAtLeastTF{2026/06/01}{%
  \EditInstance{block}{std-list-1}{
    end-vspace       = 2pt,
    end-extra-vspace = 0pt,
  }%
}{%
  \EditInstance{block}{listblock-1}{
    begin-vspace       = 2pt,
    begin-extra-vspace = 0pt,
    para-vspace        = 0pt,
    left-margin        = 1.1em,
  }%
  \EditInstance{list}{itemize-1}{
    item-vspace = 1.5pt,
    label-sep   = 0.5em,
    label-width = 0.6em,
  }%
}
% Never split a bullet across pages.
\AddToHook{env/itemize/begin}{\interlinepenalty=10000\relax}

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
    pdfcreator  = {LaTeX \fmtversion\space (LuaLaTeX) with cv.cls},
  }%
}

% ---------------------------------------------------------------- Header
% \cvheader{Full Name}{Headline}{contact line}
\newcommand{\cvsep}{\ |\ }
\newcommand{\cvheader}[3]{%
  {%
    {\cvtagas{H1}\cvnamefont\fontsize{26pt}{30pt}\selectfont #1\par}\vspace{3pt}%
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
  {\cvtagas{H3}{\bfseries #1}\cvsep{\color{cvaccent}#3}\par}
  {\color{cvmuted}\small #4\cvsep#2\par}%
  \addvspace{1pt}%
}

% \cvproject{Name}{Tech stack}{link (use \url{})}
\newcommand{\cvproject}[3]{%
  \par\addvspace{6pt}%
  {\cvtagas{H3}{\bfseries #1}\cvsep\textit{#2}\par}
  {\color{cvmuted}\small #3\par}%
  \addvspace{1pt}%
}

% \cvskill{Category}{comma-separated list}
\newcommand{\cvskill}[2]{%
  {\bfseries #1:} #2\par\addvspace{1.5pt}%
}

\endinput
