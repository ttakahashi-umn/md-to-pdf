from __future__ import annotations

import io
import os
import zipfile
from pathlib import Path

from flask import Flask, flash, redirect, render_template, request, send_file, url_for
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

from md_to_pdf.render import markdown_to_pdf
from md_to_pdf.zip_bundle import ZipBundleError, zip_markdowns_to_pdf_archive

_PKG = Path(__file__).resolve().parent

_ALLOWED_SUFFIX = frozenset({".md", ".markdown", ".mdown", ".mkd"})


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, template_folder=str(_PKG / "templates"))
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-change-in-production"),
        MAX_CONTENT_LENGTH=8 * 1024 * 1024,
    )
    if test_config is not None:
        app.config.update(test_config)

    @app.errorhandler(RequestEntityTooLarge)
    def _too_large(_e: RequestEntityTooLarge):
        flash("ファイルサイズが大きすぎます（8MB まで）。")
        return redirect(url_for("index"))

    @app.route("/")
    def index() -> str:
        return render_template("index.html")

    @app.post("/convert")
    def convert():
        upload = request.files.get("file")
        if upload is None or upload.filename == "":
            flash("ファイルを選択してください。")
            return redirect(url_for("index"))

        name = upload.filename
        suffix = Path(name).suffix.lower()
        raw = upload.read()
        if not raw:
            flash("空のファイルです。")
            return redirect(url_for("index"))

        if suffix == ".zip":
            try:
                out_zip, errs, ok_count = zip_markdowns_to_pdf_archive(raw)
            except ZipBundleError as e:
                flash(str(e))
                return redirect(url_for("index"))
            except zipfile.BadZipFile:
                flash("ZIP として読み取れないファイルです。")
                return redirect(url_for("index"))

            if ok_count == 0:
                if errs:
                    for msg in errs[:15]:
                        flash(msg)
                    if len(errs) > 15:
                        flash(f"…ほか {len(errs) - 15} 件のエラーがあります。")
                else:
                    flash("PDF を生成できませんでした。")
                return redirect(url_for("index"))

            if errs:
                joined = " ".join(errs[:8])
                extra = f" …ほか {len(errs) - 8} 件" if len(errs) > 8 else ""
                flash(f"{ok_count} 件の PDF を ZIP にまとめました。スキップ: {joined}{extra}")

            buf = io.BytesIO(out_zip)
            buf.seek(0)
            stem = Path(secure_filename(name)).stem or "archive"
            return send_file(
                buf,
                as_attachment=True,
                download_name=f"{stem}_pdfs.zip",
                mimetype="application/zip",
            )

        if suffix not in _ALLOWED_SUFFIX:
            flash("拡張子が .md または .zip のファイルを選んでください。")
            return redirect(url_for("index"))

        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            flash("UTF-8 で保存されたファイルを選んでください。")
            return redirect(url_for("index"))

        try:
            pdf_bytes = markdown_to_pdf(text)
        except Exception:
            app.logger.exception("PDF generation failed")
            flash("PDF の生成に失敗しました。Mermaid の構文やファイルサイズを確認してください。")
            return redirect(url_for("index"))

        stem = Path(secure_filename(name)).stem or "document"
        buf = io.BytesIO(pdf_bytes)
        buf.seek(0)
        return send_file(
            buf,
            as_attachment=True,
            download_name=f"{stem}.pdf",
            mimetype="application/pdf",
        )

    return app
