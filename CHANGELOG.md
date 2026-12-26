# Changelog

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
