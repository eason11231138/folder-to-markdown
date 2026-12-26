# folder-to-markdown

Turn a folder's structure into Markdown, and view it as a diagram.

把資料夾的結構轉成 Markdown，並用樹狀圖或方塊圖顯示。

![Markdown tab, English, light theme](docs/05_en_light_markdown.png)

## Features

- Drag a folder onto the window, or click **Choose folder**. The preview updates whenever an option changes.
- Scanning runs in the background and can be cancelled, so the window stays responsive even for large folders or network drives.
- Read-only: the scanned folder is never modified.
- Two display modes: **Folders only** (default) or **Folders and files**.
- Options: show file sizes (files mode only), maximum depth (default 3, 0 = unlimited), and an exclude list with wildcards (`*`, `?`). Defaults: `.git`, `__pycache__`, `node_modules`, `.DS_Store`, `Thumbs.db`, `desktop.ini`.
- **Markdown** tab: a tree drawn with box-drawing characters inside a fenced code block, optionally followed by a Mermaid diagram (`graph LR` or `mindmap`). Save as `.md` (default name `<folder>_structure.md`) or copy to the clipboard.
- **Diagram** tab:
  - **Tree diagram**: left-to-right node-link diagram. Click a folder to collapse or expand it, scroll to zoom, drag to pan. Export as PNG or SVG.
  - **Treemap**: squarified treemap where block area represents disk usage. Hover for path and size, click a folder block to zoom in, use the breadcrumb to go back. Export as PNG.
- Folders that cannot be read (for example, permission denied) are skipped and counted in the status bar.
- Options are saved to `config.json` next to the app.
- **Languages:** 繁體中文, 简体中文, English, 日本語, Español. The default follows the system language; change it under **Language**. Switching applies immediately.
- **Appearance:** Dark (the original iron gray), Light, or Follow system. Tree diagram and treemap colors follow the theme.
- **Image export background:** match the current appearance, Dark, Light, or Transparent (PNG and SVG).
- **Color palette:** one palette for both the tree diagram and the treemap: Iron blue (default), Forest, Sunset, Morandi, or Distinct. Iron blue, Forest, and Sunset shade by level (level 1 is darkest, deeper levels are lighter). Morandi uses muted dusty pink, sage, and blue-grey, one hue per top-level folder. Distinct uses the colorblind-safe Okabe–Ito colors: each top-level folder gets its own color, and its subfolders keep that color, so treemap blocks group visually by top-level folder. Label colors are chosen automatically for readable contrast. The palette is saved and also used for PNG/SVG export.

| Tree diagram (English, dark) | Treemap (Traditional Chinese, light) |
| --- | --- |
| ![Tree diagram](docs/06_en_dark_tree.png) | ![Treemap](docs/07_zhTW_light_treemap.png) |

Treemap with the Distinct palette (light appearance):

![Treemap, Distinct palette, light](docs/08_treemap_distinct_light.png)

See [CHANGELOG.md](CHANGELOG.md) for version history.

## Example output

~~~markdown
# coastal-park-design

```text
coastal-park-design/
├── 01_site-analysis/
│   ├── photos/
│   └── survey/
├── 02_concept/
└── README.md
```
~~~

## Run on Windows

Requires Python 3.9 or later with PySide6, **or** a portable Python placed in a `runtime\` folder next to `app.py`.

1. If Python is installed on the computer, double-click `install.bat` once to install PySide6.
2. Double-click `start.bat` to start the app.
3. If the app does not start, double-click `debug.bat` to see the error message.

From a terminal:

```bash
pip install -r requirements.txt
python app.py
# or open a folder directly:
python app.py "C:\path\to\folder"
```

## Options

| Option | Default | Description |
| --- | --- | --- |
| Display mode | Folders only | Folders only, or folders and files |
| Show file sizes | Off | Human-readable sizes; available in folders-and-files mode |
| Maximum depth | 3 | Levels below the selected folder; 0 = unlimited |
| Exclude names | See above | One name or wildcard pattern per entry, case-insensitive |
| Append Mermaid diagram | Off | Adds a Mermaid block (`graph LR` or `mindmap`) after the tree |
| Language | Follow system | 繁體中文, 简体中文, English, 日本語, Español |
| Appearance | Follow system | Dark, Light, or Follow system |
| Image export background | Match current appearance | Match current appearance, Dark, Light, or Transparent |
| Color palette | Iron blue | Iron blue, Forest, Sunset, Morandi, or Distinct (tree diagram and treemap) |

## Project layout

- `app.py` — entry point
- `tree_core.py` — scanning, filtering, Markdown/Mermaid rendering, treemap layout (no Qt dependency)
- `gui/` — PySide6 interface (`main_window.py`, `views.py`, `theme.py`, `palettes.py`, `i18n.py`)
- `start.bat`, `install.bat`, `debug.bat` — Windows launchers (`_runtime_env.bat` is a helper used by them)
- `i18n/` — one translation file per language (`zh_TW.json`, `zh_CN.json`, `en.json`, `ja.json`, `es.json`)
- `tests/` — pytest tests

Run tests:

```bash
pip install pytest
QT_QPA_PLATFORM=offscreen pytest -q
```

## 繁體中文說明

**用途**：將資料夾拖曳到視窗中，或按「選擇資料夾」，即可產生資料夾結構的 Markdown 樹狀文字，並可切換到「圖像」分頁查看樹狀圖或方塊圖。程式只讀取資料夾，不會修改其中任何檔案。

**Windows 執行方式**：先雙擊 `install.bat` 安裝 PySide6（只需一次），之後雙擊 `start.bat` 即可開啟。若無法啟動，可雙擊 `debug.bat` 查看錯誤訊息。若資料夾內有 `runtime\` 可攜式 Python，會優先使用它。

**選項**：顯示模式（只列資料夾／資料夾＋檔案）、顯示檔案大小、最多往下幾層（預設 3，0 表示不限）、排除名稱（支援萬用字元）、附加 Mermaid 圖、語言（繁體中文／简体中文／English／日本語／Español，預設跟隨系統）、外觀（深色／淺色／跟隨系統）、匯出圖片背景（跟隨目前外觀／深色／淺色／透明）、配色（鐵灰藍／森林／暖陽／莫蘭迪／多彩高辨識，樹狀圖與方塊圖共用）。選項會儲存在程式旁的 `config.json`。

**輸出**：「另存 .md」預設檔名為 `<資料夾名稱>_結構.md`（依介面語言，例如英文為 `<資料夾名稱>_structure.md`）；「複製到剪貼簿」可直接貼到其他地方。樹狀圖可匯出 PNG 與 SVG，方塊圖可匯出 PNG。

## License

[MIT](LICENSE) © 2026 Eason Liu
