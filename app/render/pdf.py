from __future__ import annotations

from typing import Optional


def html_to_pdf(html: str) -> Optional[bytes]:
    """Convert HTML to PDF bytes using WeasyPrint if available.
    Returns None if WeasyPrint is not installed.
    """
    try:
        from weasyprint import HTML  # type: ignore
    except Exception:
        return None

    pdf = HTML(string=html).write_pdf()  # bytes
    return pdf

