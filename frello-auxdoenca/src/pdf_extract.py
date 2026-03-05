import io
import os
import re
import shutil
from dataclasses import dataclass
from typing import Any, Dict, List

try:
    import pdfplumber
except Exception:  # pragma: no cover - depende de pacote opcional
    pdfplumber = None

try:
    import fitz  # PyMuPDF
except Exception:
    fitz = None

try:
    import pytesseract
    from PIL import Image
except Exception:
    pytesseract = None
    Image = None


def clean_text(t: str) -> str:
    t = t.replace("\x00", " ")
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


@dataclass
class PageText:
    doc_name: str
    page: int
    text: str
    source: str


def extract_with_pdfplumber(path: str) -> List[PageText]:
    if pdfplumber is None:
        return []
    out: List[PageText] = []
    doc_name = os.path.basename(path)
    with pdfplumber.open(path) as pdf:
        for i, page in enumerate(pdf.pages):
            txt = page.extract_text() or ""
            out.append(PageText(doc_name=doc_name, page=i + 1, text=clean_text(txt), source="pdfplumber"))
    return out


def extract_with_pymupdf(path: str) -> List[PageText]:
    if fitz is None:
        return []
    out: List[PageText] = []
    doc_name = os.path.basename(path)
    doc = fitz.open(path)
    for i in range(len(doc)):
        page = doc.load_page(i)
        txt = page.get_text("text") or ""
        out.append(PageText(doc_name=doc_name, page=i + 1, text=clean_text(txt), source="pymupdf"))
    return out


def tesseract_available() -> bool:
    return pytesseract is not None and Image is not None and shutil.which("tesseract") is not None


def extract_with_ocr(path: str, lang: str = "por+eng") -> List[PageText]:
    if fitz is None or not tesseract_available():
        return []

    out: List[PageText] = []
    doc_name = os.path.basename(path)
    doc = fitz.open(path)
    for i in range(len(doc)):
        page = doc.load_page(i)
        pix = page.get_pixmap(dpi=220)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        txt = pytesseract.image_to_string(img, lang=lang)
        out.append(PageText(doc_name=doc_name, page=i + 1, text=clean_text(txt), source="ocr"))
    return out


def extract_pdf_text(path: str) -> List[PageText]:
    p1 = extract_with_pdfplumber(path)
    if sum(1 for p in p1 if p.text) > 0:
        return p1

    p2 = extract_with_pymupdf(path)
    if sum(1 for p in p2 if p.text) > 0:
        return p2

    p3 = extract_with_ocr(path)
    return p3 if p3 else p1


def bundle_documents(pdf_dir: str) -> Dict[str, Any]:
    bundle = {"documents": [], "ocr_status": "enabled" if tesseract_available() else "unavailable"}
    for fn in sorted(os.listdir(pdf_dir)):
        if not fn.lower().endswith(".pdf"):
            continue
        path = os.path.join(pdf_dir, fn)
        pages = extract_pdf_text(path)
        bundle["documents"].append(
            {
                "file": fn,
                "pages": [
                    {
                        "page": p.page,
                        "text": p.text,
                        "source": p.source,
                        "possibly_image_only": not bool(p.text),
                    }
                    for p in pages
                ],
            }
        )
    return bundle
