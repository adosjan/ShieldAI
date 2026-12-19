import re
from io import BytesIO

from pypdf import PdfReader


MAX_BYTES = 4 * 1024 * 1024
MAX_PAGES = 40
MAX_CHARS = 24_000


class DocumentError(ValueError):
    pass


def extract_text(data, kind):
    if not data or len(data) > MAX_BYTES:
        raise DocumentError("Choose a non-empty file of up to 4 MB.")
    if kind == "pdf":
        if not data.startswith(b"%PDF-"):
            raise DocumentError("The file does not have a valid PDF header.")
        try:
            reader = PdfReader(BytesIO(data))
            if reader.is_encrypted:
                raise DocumentError("Export an unlocked copy of the PDF first.")
            if len(reader.pages) > MAX_PAGES:
                raise DocumentError("PDFs can contain up to 40 pages.")
            parts = []
            size = 0
            for page in reader.pages:
                part = page.extract_text().strip()
                size += len(part) + 2
                if size > MAX_CHARS:
                    raise DocumentError("Select an excerpt of up to 24,000 characters.")
                if part:
                    parts.append(part)
            content = "\n\n".join(parts)
        except DocumentError:
            raise
        except Exception:
            raise DocumentError("This PDF could not be read. Try exporting it as text.") from None
    elif kind == "txt":
        try:
            content = data.decode("utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig")
        except UnicodeError:
            raise DocumentError("Save the TXT file as UTF-8 and try again.") from None
        if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", content):
            raise DocumentError("The TXT file contains binary data.")
    else:
        raise DocumentError("ShieldAI accepts PDF and TXT files.")
    content = content.strip()
    if not content:
        raise DocumentError("No readable text found. Scanned pages need OCR before upload.")
    if len(content) > MAX_CHARS:
        raise DocumentError("Select an excerpt of up to 24,000 characters.")
    return content
