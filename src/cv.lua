-- Lua helpers for cv.cls, loaded with \lua_load_module:n {cv}.

-- Prints (into TeX) the PDF drawing operators for the small north-east
-- arrow after a link:
-- a 0.30em square arrow, raised like a superscript (0.30em to 0.60em above
-- the baseline), 0.07em after the link. Its box (cv.cls) stays under 0.45em
-- wide: pdfminer, like some ATS parsers, splits a line at a wider gap after
-- a narrow letter such as the "i" ending "amir-ziaei".
-- The size comes from \l__cv_em_dim (the current font's em) and the stroke
-- color from \l__cv_rgb_tl (space-separated RGB), both set by cv.cls.
function cv_link_arrow()
  local em = tex.getdimen("l__cv_em_dim") / 65536 * 72 / 72.27 -- bp
  local rgb = token.get_macro("l__cv_rgb_tl")
  local function n(x)
    return string.format("%.3f", x * em)
  end
  tex.sprint(table.concat({
    "q 1 J 1 j", n(0.055), "w", rgb, "RG",
    n(0.07), n(0.30), "m", n(0.37), n(0.60), "l S",
    n(0.18), n(0.60), "m", n(0.37), n(0.60), "l",
    n(0.37), n(0.41), "l S Q",
  }, " "))
end
