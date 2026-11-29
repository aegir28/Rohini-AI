"""Tiny dependency-free PDF writer for tests (Latin text only, Helvetica)."""
from __future__ import annotations


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def make_pdf(pages: list[list[str]], title: str | None = None, subject: str | None = None) -> bytes:
    """pages: list of pages, each a list of text lines. An empty list makes a page with no text layer."""
    objs: list[bytes] = []

    def add(b: str | bytes) -> int:
        objs.append(b.encode("latin-1") if isinstance(b, str) else b)
        return len(objs)

    add("<< /Type /Catalog /Pages 2 0 R >>")
    add("")  # pages placeholder (obj 2)
    font = add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    page_ids = []
    for lines in pages:
        content = "BT /F1 11 Tf 14 TL 50 780 Td\n" + "\n".join(f"({_esc(l)}) Tj T*" for l in lines) + "\nET" if lines else ""
        cid = add(f"<< /Length {len(content)} >>\nstream\n{content}\nendstream")
        pid = add(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents {cid} 0 R "
                  f"/Resources << /Font << /F1 {font} 0 R >> >> >>")
        page_ids.append(pid)
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(f'{p} 0 R' for p in page_ids)}] /Count {len(page_ids)} >>".encode()
    info = ""
    if title or subject:
        info = "<< " + (f"/Title ({_esc(title)}) " if title else "") + (f"/Subject ({_esc(subject)}) " if subject else "") + ">>"
        info_id = add(info)
    out = b"%PDF-1.4\n"
    offsets = []
    for i, o in enumerate(objs, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    trailer = f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R" + (f" /Info {info_id} 0 R" if info else "") + " >>\n"
    out += trailer.encode() + f"startxref\n{xref}\n%%EOF\n".encode()
    return out
