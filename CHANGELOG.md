# Changelog

## v1.3.1 — 2026-12-26

- Fixed a crash when **Apply .gitignore** was on and a `.gitignore` file contained an invalid pattern such as `[z-a]`. Invalid patterns are skipped and match nothing.
- Invalid or wrong-typed `config.json` values (window geometry, `mermaid_max_nodes`, palette, language, and every other key) now fall back to the default for that key. A bad config no longer stops startup or refresh.
- The display-mode segmented control sizes to its labels and stacks when needed, so Japanese and Spanish **Folders and files** text is no longer clipped at 1280×800.
- Folder sizes now follow the same rule in statistics, JSON, the treemap, tooltips, and the status bar: only files that pass the active exclude list and filters are counted.
- JSON in **Folders only** mode still reports `file_count` as the number of files underneath after filtering, and now sets `files_hidden: true` on directory nodes because file entries are omitted from `children`.
- Application version is `1.3.1` (`--version`, window title). The release workflow reads CHANGELOG headings `## v1.3.1`, `## 1.3.1`, and `## [1.3.1]`, and still runs on `v*` tags.
- README screenshots updated to the current interface. Added a GitHub Actions workflow that runs `pytest` on push and pull request.

## v1.3 — 2026-12-26

- Interface accent color now follows the selected color palette: the selected display-mode segment, the primary Save button, checked checkboxes, focus borders, selection highlight, the selected tab underline, and scrollbar/spin-box hover. Dark appearance uses a bright accent with dark text; light appearance uses a deeper accent with white text (contrast at least 4.5:1).
- Fixed the exclude-name list, which was only tall enough for one row and clipped the next item. It now shows at least five rows, sized from the font height, with a scrollbar when needed.
- Added an application icon (concept A, folder with a tree diagram) for the window and taskbar: `assets/icon.svg`, `assets/icon.ico` (16-256 px), `assets/icon.png`.
- Brighter color palettes: Iron blue is now a vivid royal blue, Forest a fresh green, Sunset goes from bright orange to golden, and Distinct uses the original vivid Okabe–Ito colors. Depth shading is kept. Morandi stays soft and is slightly brighter. Label colors are still chosen automatically for WCAG AA contrast.
- Added **Show statistics** (off by default): per-folder file counts and total size in the tree, plus a statistics panel above the output.
- Added **List the 10 largest files** (off by default).
- Added output formats: plain text (.txt), JSON (.json, schema `folder-to-markdown/1`), and collapsible self-contained HTML (.html). The format selector defaults to Markdown.
- Added filters, all off by default: **Apply .gitignore**, **Only include extensions**, **Hide empty folders**.
- Added **Color by file type** for the treemap, with a legend (off by default).
- All new options are saved in `config.json` and translated into all five languages. With every new option off, the Markdown output is identical to v1.2.
- Windows executable: download `folder-to-markdown-v1.3-windows.zip` from GitHub Releases, unzip, and run `folder-to-markdown.exe`. Settings are stored next to the exe, or in `%APPDATA%\folder-to-markdown` if that folder is not writable.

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
