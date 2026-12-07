import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import pymupdf

SOFFICE_CANDIDATES = (
    "soffice",
    "libreoffice",
    "/Applications/LibreOffice.app/Contents/MacOS/soffice",
)
CONVERSION_TIMEOUT_SECONDS = 120


class DocumentParseError(Exception):
    pass


class LibreOfficeNotFoundError(DocumentParseError):
    pass


@dataclass
class Page:
    number: int
    raw_text: str
    text: str


def normalize(text: str) -> str:
    text = re.sub(r"(\w)-[ \t]*\n\s*([a-z])", r"\1\2", text)
    return re.sub(r"\s+", " ", text).strip()


def _parse_page(number: int, page: pymupdf.Page) -> Page:
    raw_text = page.get_text("text")
    blocks = page.get_text("blocks", sort=True)
    paragraphs = [normalize(block[4]) for block in blocks if block[6] == 0]
    text = "\n\n".join(p for p in paragraphs if p)
    return Page(number=number, raw_text=raw_text, text=text)


def parse_pdf(path: Path) -> list[Page]:
    try:
        doc = pymupdf.open(path, filetype="pdf")
    except pymupdf.FileDataError as exc:
        raise DocumentParseError("The file is not a valid PDF.") from exc
    with doc:
        if doc.needs_pass:
            raise DocumentParseError("Password-protected PDFs are not supported.")
        return [_parse_page(index + 1, page) for index, page in enumerate(doc)]


def find_soffice() -> str:
    for candidate in SOFFICE_CANDIDATES:
        found = shutil.which(candidate)
        if found:
            return found
    raise LibreOfficeNotFoundError(
        "LibreOffice is required to process DOCX files but 'soffice' was not found. "
        "Install LibreOffice (macOS: 'brew install --cask libreoffice', "
        "Debian/Ubuntu: 'apt install libreoffice') and make sure 'soffice' is on PATH."
    )


def convert_docx_to_pdf(path: Path, target: Path) -> Path:
    soffice = find_soffice()
    with tempfile.TemporaryDirectory() as tmp:
        out_dir = Path(tmp)
        command = [
            soffice,
            f"-env:UserInstallation={(out_dir / 'profile').as_uri()}",
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            str(out_dir),
            str(path),
        ]
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=CONVERSION_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired as exc:
            raise DocumentParseError("DOCX to PDF conversion timed out.") from exc
        converted = out_dir / f"{path.stem}.pdf"
        if result.returncode != 0 or not converted.exists():
            details = (result.stderr or result.stdout).strip()
            raise DocumentParseError(f"DOCX to PDF conversion failed. {details}".strip())
        shutil.move(converted, target)
    return target


def ensure_pdf(path: Path) -> Path:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return path
    if suffix == ".docx":
        return convert_docx_to_pdf(path, path.with_suffix(".pdf"))
    raise DocumentParseError(f"Unsupported file type: {suffix}")
