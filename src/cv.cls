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
% Leave out of the Info dictionary the non-standard /PTEX.FullBanner key (1)
% and the engine's default /Creator, "TeX" (16): see \cvmeta for why the
% CV has no /Creator. /Producer still says what made the PDF.
\directlua{pdf.setsuppressoptionalinfo(1 + 16)}

\LoadClass[10pt]{article}

% ---------------------------------------------------------------- Page
\RequirePackage[a4paper, hmargin=1.4cm, vmargin=1.2cm]{geometry}
\pagestyle{empty}
% Fill every page but the last to the bottom margin: when a block that must
% stay together moves to the next page, the space it leaves is spread across
% the stretchable gaps above it (sections, entries, bullets, skills) instead
% of sitting as an empty band at the foot of the page.
\flushbottom
% LaTeX leaves the last page short (\clearpage adds \vfil). The CV is one
% page, so cancel that: its spare space, too, goes to the gaps. (Too much
% spare space shows as an Underfull \vbox warning, which check:log catches.)
\AddToHook{enddocument}{\par\vskip 0pt plus -1fil\relax}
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
\definecolor{cvlink}{HTML}{8A6410}
% The same color for l3color, which draws the link arrows (see \href).
\ExplSyntaxOn%
\color_set:nnn { cvlink } { HTML } { 8A6410 }
\ExplSyntaxOff%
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
% can't follow. Below the title: 5pt and a 0.6pt rule, as titlesec's
% \titlespacing* and \titlerule gave. Above it: 7pt (titlesec gave 9pt),
% which can stretch, see \flushbottom.
\newcounter{cvsection}
\RenewDocumentCommand{\section}{s m}{%
  \par\addpenalty{\@secpenalty}\addvspace{7pt plus 6pt}%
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
  itemsep    = 1pt plus 2pt,
  % No page break between an entry's heading and its first bullet.
  beginpenalty = 10000,
  parsep     = 0pt,
  partopsep  = 0pt,
}
% Nested items (a project's sub-points) take an en dash, set in from the
% parent's text, with less space around the nested list. A nested list never
% breaks across pages, and stays on the page of the item that introduces it.
\setlist[itemize,2]{
  label      = \textendash,
  leftmargin = 1.1em,
  labelsep   = 0.5em,
  labelwidth = 0.6em,
  topsep     = 1pt,
  itemsep    = 1.5pt,
  parsep     = 0pt,
  partopsep  = 0pt,
  beginpenalty = 10000,
  midpenalty   = 10000,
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
    item-vspace = 1pt plus 2pt,
    label-sep   = 0.5em,
    label-width = 0.6em,
  }%
}
% Never split a bullet across pages.
\AddToHook{env/itemize/begin}{\interlinepenalty=10000\relax}

% ---------------------------------------------------------------- Links
% Links have their own color, a dark gold (cvlink), kept apart from the
% navy of headings and job titles (navy and gold); it prints as mid-grey in
% black and white.
% A small arrow after each link is the second cue, one that doesn't rely on
% color (WCAG 1.4.1), so it works in print too.
% The PDF opens on the page alone: no bookmarks panel, which only takes
% room on a one-page CV (the bookmarks are still there).
\RequirePackage[hidelinks]{hyperref}
\hypersetup{
  colorlinks  = true,
  allcolors   = cvlink,
  pdfpagemode = UseNone,
}
% \href is followed by a small north-east arrow, drawn with PDF path
% operators rather than typed as a character: an arrow glyph would show up
% in extracted text (ATS tools, copy and paste), and a drawing doesn't. It is
% tagged as an artifact (decoration), outside the Link structure element,
% so screen readers skip it too. A link and its arrow never break across
% lines.
% The arrow's drawing comes from cv_link_arrow in src/cv.lua.
\ExplSyntaxOn%
\lua_load_module:n {cv}
\tl_new:N \l__cv_rgb_tl
\dim_new:N \l__cv_em_dim
\cs_new_protected:Npn \__cv_link_arrow:n #1
{
  \color_export:nnN {cvlink} {space-sep-rgb} \l__cv_rgb_tl
  \dim_set:Nn \l__cv_em_dim {1em}
  \nobreak%
  \tag_mc_end_push:
  \tag_mc_begin:n {artifact}
  \hbox_to_wd:nn {#1}
  {\tex_pdfextension:D literal {\lua_now:n {cv_link_arrow{}}}\tex_hss:D}
  \tag_mc_end:
  \tag_mc_begin_pop:n {}
}
% Any gap between two characters reads as a space to text extractors
% (Poppler, used by many ATS tools, splits at 0.1em), so an arrow with its
% own width would turn "speed-up)." into "speed-up )." Before a period or a
% comma the arrow takes no width and hangs over it instead: the arrow is
% raised and the punctuation is low, so they don't touch. A closing
% parenthesis right after the link is set first, and the arrow follows it.
% ")", made from its character code to keep chktex from pairing it.
\tl_const:Ne \c__cv_rparen_tl { \char_generate:nn {41} {12} }
\cs_new_protected:Npn \__cv_arrow_after_link:
{
  \exp_after:wN \peek_charcode_remove:NTF \c__cv_rparen_tl
  { \c__cv_rparen_tl \__cv_arrow_before_punct: }
  { \__cv_arrow_before_punct: }
}
\cs_new_protected:Npn \__cv_arrow_before_punct:
{
  \peek_charcode:NTF . % chktex 26
  { \__cv_link_arrow:n {0pt} }
  {
    \peek_charcode:NTF , % chktex 26
    { \__cv_link_arrow:n {0pt} }
    { \__cv_link_arrow:n {0.42em} }
  }
}
\AtBeginDocument{%
  \NewCommandCopy\cv@orighref\href%
  \RenewDocumentCommand\href{O{}mm}
  {\mode_leave_vertical:\hbox:n{\cv@orighref[#1]{#2}{#3}}\__cv_arrow_after_link:}
}
\ExplSyntaxOff%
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
% No Info /Creator: macOS (Spotlight's PDF importer, which Finder's Get Info
% and Preview's Inspector read) shows a PDF's /Creator as its author,
% ignoring /Author. The tool stays named in XMP xmp:CreatorTool (set by
% pdfcreator above) and in /Producer; scripts/pdf_check.py checks both.
\ExplSyntaxOn%
\AddToHook{enddocument}{\pdfmanagement_remove:nn {Info} {Creator}}
\ExplSyntaxOff%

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
  \par\addvspace{4pt plus 4pt}%
  \Needspace{3.5\baselineskip}%
  {\cvtagas{H3}{\bfseries #1}\cvsep{\color{cvaccent}#3}\par}
  {\color{cvmuted}\small #4\cvsep#2\par}%
  \addvspace{1pt}%
}

% \cvroles{\cvrole{Title}{dates}\cvdot\cvrole{Title}{dates}}: the roles held
% at one employer, e.g. before and after a promotion, on a line under the
% entry's dates. The \cventry role is the latest one, so parsers that read
% "Organization | Role" still find a title.
\newcommand{\cvroles}[1]{%
  {\color{cvmuted}\small #1\par}%
  \addvspace{1pt}%
}
\newcommand{\cvrole}[2]{{\color{cvaccent}#1} (#2)}
\newcommand{\cvdot}{\ \textperiodcentered\ }

% \cvproject{Name}{Tech stack}{link (use \url{})}
\newcommand{\cvproject}[3]{%
  \par\addvspace{6pt}%
  {\cvtagas{H3}{\bfseries #1}\cvsep\textit{#2}\par}
  {\color{cvmuted}\small #3\par}%
  \addvspace{1pt}%
}

% \cvskill{Category}{comma-separated list}
\newcommand{\cvskill}[2]{%
  {\bfseries #1:} #2\par\addvspace{0.5pt plus 2pt}%
}

\endinput
