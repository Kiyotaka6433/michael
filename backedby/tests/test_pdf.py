import sys

import pytest

from backedby import load


def write_pdf(path, lines):
    """The smallest PDF with text in it, one line under another."""
    body = b"BT /F1 12 Tf 72 720 Td 14 TL " + b" ".join(f"({line}) Tj T*".encode() for line in lines) + b" ET"
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
               b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
               b"/Resources << /Font << /F1 5 0 R >> >> >>",
               b"<< /Length %d >>\nstream\n%s\nendstream" % (len(body), body),
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offsets = b"%PDF-1.4\n", []
    for number, content in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, content)
    table = b"".join(b"%010d 00000 n \n" % at for at in offsets)
    path.write_bytes(out + b"xref\n0 6\n0000000000 65535 f \n" + table
                     + b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % len(out))


def test_text_and_page_number(tmp_path):
    pytest.importorskip("pypdf")
    write_pdf(tmp_path / "paper.pdf", ["A heap is a tree that keeps its small-", "est key at the root."])
    passage, = load(tmp_path).passages
    assert "keeps its smallest key at the root." in passage.text and passage.where(0).endswith("paper.pdf p. 1")


def test_without_pypdf_it_says_what_to_install(tmp_path, monkeypatch):
    write_pdf(tmp_path / "paper.pdf", ["A heap is a tree."])
    monkeypatch.setitem(sys.modules, "pypdf", None)
    with pytest.raises(RuntimeError, match=r"backedby\[pdf\]"):
        load(tmp_path)
