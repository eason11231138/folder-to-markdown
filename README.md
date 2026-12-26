# folder-to-markdown

![Tests](https://github.com/eason11231138/folder-to-markdown/actions/workflows/tests.yml/badge.svg)

Turn a folder's structure into Markdown, and view it as a diagram.

把資料夾的結構轉成 Markdown，並用樹狀圖或方塊圖顯示。

## Download

Windows: download `folder-to-markdown-v1.3.1-windows.zip` from the [Releases](https://github.com/eason11231138/folder-to-markdown/releases) page, unzip it, and run `folder-to-markdown.exe`. Python is not required.

Windows SmartScreen may warn that the app is unsigned. Click **More info**, then **Run anyway**.

You can also run the app from source; see [Run on Windows](#run-on-windows).

## 下載

Windows：到 [Releases](https://github.com/eason11231138/folder-to-markdown/releases) 下載 `folder-to-markdown-v1.3.1-windows.zip`，解壓縮後執行 `folder-to-markdown.exe`，不必另外安裝 Python。

Windows SmartScreen 可能提示這是未簽署的程式。請按「其他資訊」，再按「仍要執行」。

也可以從原始碼執行，見下方「Windows 執行方式」。

![Markdown tab, English, light theme](docs/05_en_light_markdown.png)

## Features

- Drag a folder onto the window, or click **Choose folder**. The preview updates whenever an option changes.
- Scanning runs in the background and can be cancelled, so the window stays responsive even for large folders or network drives.
- Read-only: the scanned folder is never modified.
- Two display modes: **Folders only** (default) or **Folders and files**.
- Options: show file sizes (files mode only), maximum depth (default 3, 0 = unlimited), and an exclude list with wildcards (`*`, `?`). Defaults: `.git`, `__pycache__`, `node_modules`, `.DS_Store`, `Thumbs.db`, `desktop.ini`.
- Folder sizes use one rule everywhere (statistics, JSON, treemap, tooltips, and the status bar): only files that pass the active exclude list and filters are counted. Maximum depth limits how many levels are listed; it does not change those totals.
- **Markdown** tab: a tree drawn with box-drawing characters inside a fenced code block, optionally followed by a Mermaid diagram (`graph LR` or `mindmap`). Save as `.md` (default name `<folder>_structure.md`) or copy to the clipboard.
- **Diagram** tab:
  - **Tree diagram**: left-to-right node-link diagram. Click a folder to collapse or expand it, scroll to zoom, drag to pan. Export as PNG or SVG.
  - **Treemap**: squarified treemap where block area represents disk usage. Hover for path and size, click a folder block to zoom in, use the breadcrumb to go back. Export as PNG.
- Folders that cannot be read (for example, permission denied) are skipped and counted in the status bar.
- Options are saved to `config.json` next to the app. The Windows executable stores settings next to the exe, or in `%APPDATA%\folder-to-markdown` if that folder is not writable.
- **Languages:** 繁體中文, 简体中文, English, 日本語, Español. The default follows the system language; change it under **Language**. Switching applies immediately.
- **Appearance:** Dark (the original iron gray), Light, or Follow system. Tree diagram and treemap colors follow the theme. The interface accent color follows the selected palette.
- **Image export background:** match the current appearance, Dark, Light, or Transparent (PNG and SVG).
- **Color palette:** one palette for both the tree diagram and the treemap: Iron blue (default), Forest, Sunset, Morandi, or Distinct. Iron blue, Forest, and Sunset shade by level (level 1 is darkest, deeper levels are lighter). Morandi uses muted dusty pink, sage, and blue-grey, one hue per top-level folder. Distinct uses the colorblind-safe Okabe–Ito colors: each top-level folder gets its own color, and its subfolders keep that color, so treemap blocks group visually by top-level folder. Label colors are chosen automatically for readable contrast. The palette is saved and also used for PNG/SVG export.
- **v1.3 extras (all off by default):** show statistics, list the 10 largest files, apply `.gitignore`, include only listed extensions, hide empty folders, color the treemap by file type, and choose an output format (Markdown, plain text, JSON, or HTML).

| Tree diagram (English, dark) | Treemap (Traditional Chinese, light) |
| --- | --- |
| ![Tree diagram](docs/06_en_dark_tree.png) | ![Treemap](docs/07_zhTW_light_treemap.png) |

Treemap with the Distinct palette (light appearance):

![Treemap, Distinct palette, light](docs/08_treemap_distinct_light.png)

See [CHANGELOG.md](CHANGELOG.md) for version history.

## What's new in v1.3.1

- Invalid `.gitignore` patterns are skipped and no longer crash the scan.
- A damaged or wrong-typed `config.json` falls back to defaults one key at a time and no longer stops startup.
- The display-mode buttons size to their labels, so Japanese and Spanish text is fully visible.
- Folder sizes follow the active excludes and filters in every view.
- JSON in **Folders only** mode keeps `file_count` as the number of files underneath and adds `files_hidden: true` on directories.

## What's new in v1.3

- **Brighter color palettes.** Iron blue is now a vivid royal blue, Forest a fresh green, and Sunset goes from bright orange to golden. Distinct uses the original vivid Okabe–Ito colors. Depth shading is kept (level 1 is the most saturated, deeper levels are lighter). Morandi stays soft and is slightly brighter. Label contrast still meets WCAG AA.
- The interface accent color follows the selected palette.
- New features are **off by default**, so the app behaves like v1.2 until they are turned on. Each choice is saved in `config.json`.
  - **Show statistics:** each folder in the tree shows its file count and total size, e.g. `docs/ (12 files, 34 MB)`, counted recursively and honoring all filters. A small statistics panel (folders, files, total size) appears above the output.
  - **List the 10 largest files:** adds a "Largest 10 files" section (path and size) after the tree.
  - **Apply .gitignore:** reads `.gitignore` files in the scanned tree, including nested ones, `!` negation, directory-only rules (`build/`), anchored rules (`/file`) and `**`.
  - **Only include extensions:** a checkbox plus a comma-separated list, e.g. `pdf, dwg, jpg`.
  - **Hide empty folders:** hides folders that contain no files after filtering.
  - **Color by file type** (treemap): file blocks are colored by category (video, image, document, archive, code, audio, other) with a legend.
- **Output format** selector: Markdown (default), plain text (`.txt`, tree only), JSON (`.json`), or collapsible HTML (`.html`, a single self-contained file that follows the browser's light/dark setting). Copy and Save use the selected format.

### JSON schema (`folder-to-markdown/1`)

```json
{
  "schema": "folder-to-markdown/1",
  "generator": "folder-to-markdown 1.3.1",
  "root": {
    "name": "project",
    "type": "directory",
    "size": 12345,
    "file_count": 12,
    "children": [
      {"name": "readme.md", "type": "file", "size": 1200, "file_count": 0, "children": []}
    ]
  },
  "stats": {"folders": 3, "files": 12, "size": 12345},
  "largest_files": [{"path": "clip.mp4", "size": 90000}]
}
```

- `type` is `directory` or `file`. `size` is in bytes; for a folder it is the total size of the files inside after the active exclude list and filters. `file_count` is the number of files underneath a folder after filtering (0 for files), including files omitted from `children` by the depth limit or by **Folders only** mode.
- In **Folders only** mode, directory nodes include `"files_hidden": true` because file entries are left out of `children`. `file_count` still counts those files. In **Folders and files** mode the field is omitted.
- `children` is always present and empty for files and for folders not expanded because of the depth limit.
- `stats` is included only when **Show statistics** is on; `largest_files` only when **List the 10 largest files** is on.

![Treemap colored by file type, light appearance](docs/09_treemap_file_types_light.png)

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
| Show statistics | Off | Per-folder file counts and total size, plus a statistics panel |
| List the 10 largest files | Off | Adds a largest-files section after the tree |
| Apply .gitignore | Off | Honors `.gitignore` files in the scanned tree |
| Only include extensions | Off | Keep only files whose extension is in the list |
| Hide empty folders | Off | Hide folders with no files after filtering |
| Color by file type | Off | Color treemap file blocks by category, with a legend |
| Output format | Markdown | Markdown, plain text, JSON, or HTML |

## Project layout

- `app.py` — entry point
- `tree_core.py` — scanning, filtering, Markdown/Mermaid rendering, treemap layout (no Qt dependency)
- `extra.py` — v1.3 filters, statistics, and txt/json/html output (no Qt dependency)
- `paths.py` — resource and config paths for source runs and the frozen Windows executable
- `gui/` — PySide6 interface (`main_window.py`, `views.py`, `theme.py`, `palettes.py`, `i18n.py`)
- `start.bat`, `install.bat`, `debug.bat` — Windows launchers (`_runtime_env.bat` is a helper used by them)
- `i18n/` — one translation file per language (`zh_TW.json`, `zh_CN.json`, `en.json`, `ja.json`, `es.json`)
- `assets/` — application icon (`icon.svg`, `icon.ico`, `icon.png`)
- `tests/` — pytest tests

Run tests:

```bash
pip install pytest
QT_QPA_PLATFORM=offscreen pytest -q
```

## 繁體中文說明

**用途**：將資料夾拖曳到視窗中，或按「選擇資料夾」，即可產生資料夾結構的 Markdown 樹狀文字，並可切換到「圖像」分頁查看樹狀圖或方塊圖。程式只讀取資料夾，不會修改其中任何檔案。

**Windows 執行方式**：可先從上方「下載」取得 Windows 執行檔。若從原始碼執行：先雙擊 `install.bat` 安裝 PySide6（只需一次），之後雙擊 `start.bat` 即可開啟。若無法啟動，可雙擊 `debug.bat` 查看錯誤訊息。若資料夾內有 `runtime\` 可攜式 Python，會優先使用它。

**選項**：顯示模式（只列資料夾／資料夾＋檔案）、顯示檔案大小、最多往下幾層（預設 3，0 表示不限）、排除名稱（支援萬用字元）、附加 Mermaid 圖、語言（繁體中文／简体中文／English／日本語／Español，預設跟隨系統）、外觀（深色／淺色／跟隨系統）、匯出圖片背景（跟隨目前外觀／深色／淺色／透明）、配色（鐵灰藍／森林／暖陽／莫蘭迪／多彩高辨識，樹狀圖與方塊圖共用）。選項會儲存在程式旁的 `config.json`。Windows 執行檔會把設定存在 exe 旁邊；若該資料夾無法寫入，則改存到 `%APPDATA%\folder-to-markdown`。若 `config.json` 損壞或某個欄位型別不正確，該欄位會改回預設值，程式仍可啟動。

**大小計算**：統計、JSON、方塊圖、提示與狀態列使用同一規則，只計算通過目前排除名稱與篩選條件的檔案。最多往下幾層只限制列出的層數，不會改變這些合計。

**輸出**：「另存」預設檔名為 `<資料夾名稱>_結構.md`（依介面語言，例如英文為 `<資料夾名稱>_structure.md`）；「複製到剪貼簿」可直接貼到其他地方。樹狀圖可匯出 PNG 與 SVG，方塊圖可匯出 PNG。v1.3 也可輸出純文字、JSON 或 HTML。

### v1.3.1 更新

- `.gitignore` 若含無效規則（例如錯誤的字元範圍），會略過該規則，不再讓掃描中斷。
- `config.json` 若損壞或欄位型別錯誤，會逐項改回預設值，不再阻止啟動或重新整理。
- 顯示模式按鈕會依文字調整大小，日文與西班牙文的「資料夾＋檔案」不再被裁切。
- 資料夾大小在統計、JSON、方塊圖與狀態列使用相同規則，會套用目前的排除與篩選。
- 「只列資料夾」模式的 JSON 仍以 `file_count` 表示底下通過篩選的檔案數，並在資料夾節點加上 `files_hidden: true`，表示 `children` 不含檔案。

### JSON 格式（`folder-to-markdown/1`）

- `type` 為 `directory` 或 `file`。`size` 單位為位元組；資料夾的大小是通過排除與篩選後，底下檔案的總和。`file_count` 是資料夾底下通過篩選的檔案數（檔案本身為 0），包含因深度限制或「只列資料夾」而未出現在 `children` 的檔案。
- 「只列資料夾」模式時，資料夾節點會有 `"files_hidden": true`。「資料夾＋檔案」模式則省略此欄位。
- `stats` 只在開啟「顯示統計」時出現；`largest_files` 只在開啟「列出最大的 10 個檔案」時出現。

### v1.3 更新

- **配色調亮**：鐵灰藍改為鮮豔寶藍，森林改為鮮綠，暖陽由亮橘漸變到金黃，多彩高辨識使用 Okabe–Ito 原色；仍依層級由深到淺。莫蘭迪維持柔和並稍微提亮。介面強調色會跟著所選配色。
- 新功能**預設全部關閉**，不開啟時行為與 v1.2 相同；設定會存到 `config.json`：顯示統計（每個資料夾顯示檔案數與總大小，並在輸出上方顯示統計列）、列出最大的 10 個檔案、套用 .gitignore（含巢狀檔案、! 反向規則、只限資料夾的規則）、只包含副檔名（勾選框＋清單）、隱藏空資料夾、方塊圖依檔案類型上色（附圖例）。
- **輸出格式**：Markdown（預設）、純文字 .txt、JSON .json、可收合的 HTML .html。「複製」與「另存」會使用目前選擇的格式。

## License

[MIT](LICENSE) © 2026 Eason Liu
