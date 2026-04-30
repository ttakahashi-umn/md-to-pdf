from __future__ import annotations

import io
import tempfile
import zipfile
from pathlib import Path

from md_to_pdf.render import markdown_to_pdf

_MARKDOWN_SUFFIX = frozenset({".md", ".markdown", ".mdown", ".mkd"})

# ZIP 展開・バッチ変換の上限（zip bomb 対策とリソース保護）
_MAX_ZIP_ENTRIES = 2000
_MAX_UNCOMPRESSED_BYTES = 64 * 1024 * 1024
_MAX_MARKDOWN_FILES = 100


class ZipBundleError(ValueError):
    """ZIP の内容やサイズが許容範囲外のとき。"""


def _reject_unsafe_member(name: str) -> None:
    if not name or name.endswith("/"):
        return
    p = Path(name)
    if p.is_absolute():
        raise ZipBundleError("ZIP 内に不正な絶対パスが含まれています。")
    if ".." in p.parts:
        raise ZipBundleError("ZIP 内に不正なパス（..）が含まれています。")


def extract_uploaded_zip(zip_bytes: bytes, dest_dir: Path) -> None:
    """ZIP を ``dest_dir`` 以下にのみ展開する（Zip slip を拒否）。"""
    dest_dir = dest_dir.resolve()
    dest_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        infos = zf.infolist()
        if len(infos) > _MAX_ZIP_ENTRIES:
            raise ZipBundleError("ZIP 内のエントリ数が多すぎます。")

        total_plain = sum(i.file_size for i in infos if not i.is_dir() and not (i.filename or "").endswith("/"))
        if total_plain > _MAX_UNCOMPRESSED_BYTES:
            raise ZipBundleError("ZIP の展開後の合計サイズが大きすぎます。")

        for info in infos:
            name = info.filename
            if info.is_dir() or not name or name.endswith("/"):
                continue
            _reject_unsafe_member(name)
            target = (dest_dir / name).resolve()
            try:
                target.relative_to(dest_dir)
            except ValueError as exc:
                raise ZipBundleError("ZIP 内に安全でないパスが含まれています。") from exc
            zf.extract(info, dest_dir)


def _collect_markdown_files(root: Path) -> list[Path]:
    files = [p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in _MARKDOWN_SUFFIX]
    files.sort(key=lambda p: str(p).lower())
    return files


def zip_markdowns_to_pdf_archive(zip_bytes: bytes) -> tuple[bytes, list[str], int]:
    """ZIP 内の Markdown をすべて PDF にし、PDF だけを詰めた ZIP バイト列を返す。

    Returns:
        (出力 ZIP バイト列, 人向けエラーメッセージのリスト, 成功件数)
    """
    errors: list[str] = []
    out_buf = io.BytesIO()

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        extract_dir = root / "src"
        extract_uploaded_zip(zip_bytes, extract_dir)

        md_paths = _collect_markdown_files(extract_dir)
        if not md_paths:
            return b"", ["ZIP 内に Markdown ファイル（.md など）が見つかりませんでした。"], 0

        if len(md_paths) > _MAX_MARKDOWN_FILES:
            raise ZipBundleError(
                f"Markdown ファイルが多すぎます（{_MAX_MARKDOWN_FILES} 件まで）。"
            )

        success = 0
        with zipfile.ZipFile(out_buf, "w", compression=zipfile.ZIP_DEFLATED) as zout:
            for md_path in md_paths:
                rel = md_path.relative_to(extract_dir)
                arc_pdf = rel.with_suffix(".pdf").as_posix()
                try:
                    text = md_path.read_text(encoding="utf-8-sig")
                except UnicodeDecodeError:
                    errors.append(f"{rel.as_posix()}: UTF-8 ではありません。")
                    continue
                try:
                    pdf_bytes = markdown_to_pdf(text)
                except Exception:
                    errors.append(f"{rel.as_posix()}: PDF への変換に失敗しました。")
                    continue
                zout.writestr(arc_pdf, pdf_bytes)
                success += 1

    out_buf.seek(0)
    data = out_buf.getvalue()
    if success == 0:
        return b"", errors, 0
    return data, errors, success
