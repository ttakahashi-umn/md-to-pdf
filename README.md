# md-to-pdf

## English

### Overview

**md-to-pdf** is a small [Flask](https://flask.palletsprojects.com/) web app that turns Markdown into PDF.

- **Single file:** Upload a `.md` file and download one PDF.
- **ZIP batch:** Upload a `.zip` archive. The server extracts it safely, **recursively** finds every **`.md`** file under any subdirectory, converts each to PDF, and returns a **ZIP of PDFs** with the **same relative paths** (e.g. `docs/guide.md` → `docs/guide.pdf` in the output archive).
- **Mermaid:** Fenced blocks with the `mermaid` language are rendered in the PDF. Rendering uses [Mistune](https://mistune.lepture.com/) for Markdown → HTML, then [Playwright](https://playwright.dev/python/) (Chromium) loads the page, runs [Mermaid](https://mermaid.js.org/) from a CDN, waits until diagrams are drawn, and prints to PDF.

Project layout (high level):

| Piece | Role |
|--------|------|
| `md_to_pdf/app.py` | Flask routes: form, `/convert` for uploads |
| `md_to_pdf/render.py` | Markdown → HTML → PDF (Playwright) |
| `md_to_pdf/zip_bundle.py` | Safe ZIP extract, recursive Markdown discovery, output ZIP |
| `main.py` | Dev entrypoint (`FLASK_HOST`, `FLASK_PORT`, `FLASK_DEBUG` via env) |
| `Dockerfile` / `docker-compose.yml` | Container image and Compose service |
| `Makefile` | Common `make` targets |

**Limits (important):** HTTP upload size is capped at **8 MB** (`MAX_CONTENT_LENGTH`). ZIP handling adds: at most **2000** archive entries, **64 MiB** total uncompressed payload, and at most **100** Markdown files per ZIP. PDF generation needs **outbound HTTPS** (jsDelivr) to load Mermaid.

### Start and stop

#### Local (uv)

1. Install dependencies and Chromium for Playwright:

   ```bash
   make install
   ```

   Equivalent: `uv sync` then `uv run playwright install chromium`.

2. Start the dev server (defaults: `127.0.0.1:5000`, debug on unless `FLASK_DEBUG=0`):

   ```bash
   make run
   ```

   Stop: press `Ctrl+C` in that terminal.

   Optional environment variables: `FLASK_HOST`, `FLASK_PORT`, `FLASK_DEBUG`, `SECRET_KEY`.

#### Docker Compose

Build and start (foreground; rebuilds image if needed):

```bash
make docker-up
```

Or: `docker compose up --build`.

- Mapped port: host **5001** → container **5000** (see `docker-compose.yml`).
- Open `http://127.0.0.1:5001` in your browser.

Stop and remove containers:

```bash
make docker-down
```

Or: `docker compose down`.

Build only:

```bash
make docker-build
```

#### Makefile reference

Run `make` or `make help` for a short list of targets. Override tools if needed, e.g. `make UV=uv COMPOSE="docker compose" run`.

### How ZIP traversal / scanning works

1. The uploaded ZIP is validated (entry count and uncompressed size limits).
2. Each member path is checked for **Zip slip**: absolute paths, `..` segments, or resolved paths outside the extract root are rejected.
3. Files are extracted under a temporary directory.
4. Markdown files are collected with `pathlib.Path.rglob("*")`, keeping only **regular files** whose suffix is `.md`.
5. Paths are sorted case-insensitively for stable ordering.
6. Each file is read as **UTF-8** (with BOM strip). On success, `markdown_to_pdf` runs; failures are recorded and skipped while other files still produce PDFs when possible.
7. Output ZIP stores each PDF under the **same relative path** as the source Markdown, with the extension changed to `.pdf`.

---

## 日本語

### 概要

**md-to-pdf** は、Markdown を PDF に変換する [Flask](https://flask.palletsprojects.com/) の小さな Web アプリです。

- **単体ファイル:** 拡張子 `.md` のファイルをアップロードすると、1 本の PDF をダウンロードできます。
- **ZIP 一括:** `.zip` をアップロードすると、サーバが安全に展開し、**サブディレクトリを含めて再帰的に**拡張子 `.md` のファイルだけを探し、それぞれ PDF にしたうえで、**元の相対パスを保った PDF だけ**を詰めた ZIP（例: `docs/guide.md` → `docs/guide.pdf`）を返します。
- **Mermaid:** フェンスで言語が `mermaid` のブロックは PDF 内で描画されます。流れは [Mistune](https://mistune.lepture.com/) で Markdown→HTML、[Playwright](https://playwright.dev/python/)（Chromium）でページを開き、[Mermaid](https://mermaid.js.org/)（CDN）を実行して描画完了を待ってから PDF 化します。

構成の目安:

| ファイル | 役割 |
|----------|------|
| `md_to_pdf/app.py` | フォームとアップロード処理 `/convert` |
| `md_to_pdf/render.py` | Markdown→HTML→PDF（Playwright） |
| `md_to_pdf/zip_bundle.py` | ZIP の安全な展開、再帰走査、出力 ZIP の組み立て |
| `main.py` | 開発用エントリ（`FLASK_HOST` など環境変数） |
| `Dockerfile` / `docker-compose.yml` | コンテナと Compose |
| `Makefile` | よく使う `make` ターゲット |

**制限:** HTTP のアップロードは **8MB** まで（`MAX_CONTENT_LENGTH`）。ZIP ではエントリ **2000 件まで**、展開後の合計 **64MB まで**、Markdown は **100 ファイルまで**。PDF 生成時に **HTTPS で CDN**（jsDelivr）へアクセスします。

### 起動・停止

#### ローカル（uv）

1. 依存関係と Playwright 用 Chromium:

   ```bash
   make install
   ```

   相当: `uv sync` のあと `uv run playwright install chromium`。

2. 開発サーバー起動（既定: `127.0.0.1:5000`、デバッグは `FLASK_DEBUG=0` でオフ）:

   ```bash
   make run
   ```

   停止: そのターミナルで `Ctrl+C`。

   環境変数の例: `FLASK_HOST`, `FLASK_PORT`, `FLASK_DEBUG`, `SECRET_KEY`。

#### Docker Compose

ビルド付きで起動（フォアグラウンド）:

```bash
make docker-up
```

または `docker compose up --build`。

- ポート: ホスト **5001** → コンテナ内 **5000**（`docker-compose.yml` のとおり）。
- ブラウザで `http://127.0.0.1:5001` を開きます。

停止してコンテナを削除:

```bash
make docker-down
```

または `docker compose down`。

イメージだけビルド:

```bash
make docker-build
```

#### Makefile

`make` または `make help` でターゲット一覧が表示されます。`make UV=uv COMPOSE="docker compose" run` のように変数で上書き可能です。

### 走査（ZIP 内の Markdown の探し方）

1. アップロードされた ZIP を検査します（エントリ数・展開後サイズの上限）。
2. 各メンバのパスで **Zip slip** を防ぎます（絶対パス、`..`、展開先ルートの外に解決されるパスは拒否）。
3. 一時ディレクトリに展開します。
4. `pathlib.Path.rglob("*")` で**すべての階層**を走査し、**通常ファイル**かつ拡張子が `.md` のものだけを Markdown として集めます。
5. パスは安定のため、大文字小文字を区別しない文字列でソートします。
6. 各ファイルは **UTF-8**（BOM 除去）で読みます。PDF 化に失敗したファイルは記録してスキップし、他に成功があればそれらだけを出力 ZIP に含めます（全部失敗なら ZIP は返しません）。
7. 出力 ZIP では、元の Markdown と**同じ相対パス**で拡張子だけ `.pdf` に変えて格納します。
