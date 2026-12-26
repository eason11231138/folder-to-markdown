# folder-to-markdown

Turn a folder's structure into Markdown, and view it as a diagram.

把資料夾的結構轉成 Markdown，並用樹狀圖或方塊圖顯示。

![Markdown tab](docs/02_markdown_files.png)

## Features

- Drag a folder onto the window, or click **選擇資料夾** (Choose folder). The preview updates whenever an option changes.
- Scanning runs in the background and can be cancelled, so the window stays responsive even for large folders or network drives.
- Read-only: the scanned folder is never modified.
- Two display modes: **只列資料夾** (folders only, default) or **資料夾＋檔案** (folders and files).
- Options: show file sizes (files mode only), maximum depth (default 3, 0 = unlimited), and an exclude list with wildcards (`*`, `?`). Defaults: `.git`, `__pycache__`, `node_modules`, `.DS_Store`, `Thumbs.db`, `desktop.ini`.
- **Markdown** tab: a tree drawn with box-drawing characters inside a fenced code block, optionally followed by a Mermaid diagram (`graph LR` or `mindmap`). Save as `.md` (default name `<folder>_結構.md`) or copy to the clipboard.
- **圖像** (Diagram) tab:
  - **樹狀圖** (tree diagram): left-to-right node-link diagram. Click a folder to collapse or expand it, scroll to zoom, drag to pan. Export as PNG or SVG.
  - **方塊圖** (treemap): squarified treemap where block area represents disk usage. Hover for path and size, click a folder block to zoom in, use the breadcrumb to go back. Export as PNG.
- Folders that cannot be read (for example, permission denied) are skipped and counted in the status bar.
- Options are saved to `config.json` next to the app.

| Tree diagram | Treemap |
| --- | --- |
| ![Tree diagram](docs/03_tree_diagram.png) | ![Treemap](docs/04_treemap.png) |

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

1. If Python is installed on the computer, double-click `安裝套件.bat` once to install PySide6.
2. Double-click `啟動資料夾結構工具.bat` to start the app.
3. If the app does not start, double-click `除錯啟動.bat` to see the error message.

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

## Project layout

- `app.py` — entry point
- `tree_core.py` — scanning, filtering, Markdown/Mermaid rendering, treemap layout (no Qt dependency)
- `gui/` — PySide6 interface (`main_window.py`, `views.py`, `theme.py`)
- `tests/` — pytest tests

Run tests:

```bash
pip install pytest
QT_QPA_PLATFORM=offscreen pytest -q
```

## 繁體中文說明

**用途**：將資料夾拖曳到視窗中，或按「選擇資料夾」，即可產生資料夾結構的 Markdown 樹狀文字，並可切換到「圖像」分頁查看樹狀圖或方塊圖。程式只讀取資料夾，不會修改其中任何檔案。

**Windows 執行方式**：先雙擊「安裝套件.bat」安裝 PySide6（只需一次），之後雙擊「啟動資料夾結構工具.bat」即可開啟。若資料夾內有 `runtime\` 可攜式 Python，會優先使用它。

**選項**：顯示模式（只列資料夾／資料夾＋檔案）、顯示檔案大小、最多往下幾層（預設 3，0 表示不限）、排除名稱（支援萬用字元）、附加 Mermaid 圖。選項會儲存在程式旁的 `config.json`。

**輸出**：「另存 .md」預設檔名為 `<資料夾名稱>_結構.md`；「複製到剪貼簿」可直接貼到其他地方。樹狀圖可匯出 PNG 與 SVG，方塊圖可匯出 PNG。

## License

[MIT](LICENSE) © 2026 Eason Liu
