# Changelog

## v1.2 — 2026-12-26

- Added a **Color palette** option shared by the tree diagram and the treemap, with five palettes: Iron blue (default), Forest, Sunset, Morandi, and Distinct. Each palette has separate colors for the dark and light appearance, and label colors are chosen automatically to keep readable contrast (WCAG AA).
- Iron blue keeps the original blue look, now shaded by level: level 1 is darkest and deeper levels are lighter (up to level 5). Forest and Sunset work the same way in green and orange. Morandi uses muted dusty pink, sage, and blue-grey. Distinct uses the colorblind-safe Okabe–Ito colors, with one color per top-level folder that its subfolders inherit.
- Files in the tree diagram stay pill-shaped, in a neutral tone derived from the palette.
- The palette is saved in `config.json` and used for PNG/SVG export, together with the image export background option.
- Windows launchers renamed to English: `start.bat`, `install.bat`, `debug.bat` (formerly Chinese file names). If you made a shortcut to the old launcher, point it to `start.bat`.

## v1.1 — 2026-12-26

- Added languages: 繁體中文, 简体中文, English, 日本語, Español. Choose one under **語言 / Language**; the default follows the system language. Switching applies immediately, and the choice is saved.
- Added appearance options: Dark (original iron gray), Light, and Follow system. The tree diagram and treemap follow the theme.
- Added **Image export background**: match the current appearance, Dark, Light, or Transparent (PNG and SVG).
- Notes inside generated Markdown that come from the interface (the unreadable marker, the Mermaid truncation note) and the default `.md` file name now use the selected language. File and folder names are unchanged.
- Interface strings live in `i18n/<language>.json`, so another language can be added by adding one file.
- Improved contrast of the size labels in the treemap.

## v1.0 — 2026-12-26

- First release: turn a folder into a Markdown tree (folders only, or folders and files).
- Options: file sizes, maximum depth, exclude list with wildcards, optional Mermaid diagram.
- Diagram tab: tree diagram (collapse/expand, zoom, pan, export PNG/SVG) and treemap by disk usage (export PNG).
- Background scanning with cancel; the scanned folder is never modified.
