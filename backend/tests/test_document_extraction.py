import os
import io
import pytest
import pypdf
import docx
import openpyxl
import pandas as pd

from app.services.document_extraction_service import (
    extract_document_text,
    extract_pdf_text,
    extract_docx_text,
    extract_spreadsheet_text,
    extract_plain_text,
    normalize_extracted_text
)


@pytest.fixture
def tmp_dir(tmp_path):
    return str(tmp_path)


def test_normalize_extracted_text():
    raw = "  Line 1   \n\n\n\n   Line 2\r\n\r\nLine 3 \u00a0 "
    res = normalize_extracted_text(raw)
    assert "Line 1" in res
    assert "Line 2" in res
    assert "Line 3" in res
    assert "\n\n\n" not in res


def test_extract_pdf_valid(tmp_dir):
    pdf_path = os.path.join(tmp_dir, "test.pdf")
    writer = pypdf.PdfWriter()
    page1 = writer.add_blank_page(width=200, height=200)
    # We can write text or create a valid minimal PDF
    with open(pdf_path, "wb") as f:
        writer.write(f)

    res = extract_document_text(pdf_path)
    assert res.is_supported is True
    assert res.file_type == "pdf"


def test_extract_docx_valid(tmp_dir):
    docx_path = os.path.join(tmp_dir, "test.docx")
    doc = docx.Document()
    doc.add_paragraph("Enterprise CRM proposal for Acme Corp.")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Tier"
    table.cell(0, 1).text = "Price"
    table.cell(1, 0).text = "Enterprise"
    table.cell(1, 1).text = "$45,000"
    doc.save(docx_path)

    res = extract_document_text(docx_path)
    assert res.is_supported is True
    assert res.file_type == "docx"
    assert "Acme Corp" in res.text
    assert "Enterprise | $45,000" in res.text
    assert res.is_empty is False


def test_extract_xlsx_valid(tmp_dir):
    xlsx_path = os.path.join(tmp_dir, "test.xlsx")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Pipeline"
    ws.append(["Company", "Deal Value", "Stage"])
    ws.append(["Apex Tech", 50000, "Qualified"])
    wb.save(xlsx_path)

    res = extract_document_text(xlsx_path)
    assert res.is_supported is True
    assert res.file_type == "xlsx"
    assert "Apex Tech" in res.text
    assert "50000" in res.text
    assert res.page_or_sheet_count == 1
    assert res.is_empty is False


def test_extract_csv_valid(tmp_dir):
    csv_path = os.path.join(tmp_dir, "test.csv")
    with open(csv_path, "w", encoding="utf-8") as f:
        f.write("Lead Name,Budget,Status\nJohn Doe,$30k,Interested\n")

    res = extract_document_text(csv_path)
    assert res.is_supported is True
    assert "John Doe" in res.text
    assert "$30k" in res.text


def test_extract_txt_valid(tmp_dir):
    txt_path = os.path.join(tmp_dir, "notes.txt")
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write("Client agreed to review SOC2 documentation by next Friday.")

    res = extract_document_text(txt_path)
    assert res.is_supported is True
    assert "SOC2 documentation" in res.text


def test_extract_empty_file(tmp_dir):
    empty_path = os.path.join(tmp_dir, "empty.pdf")
    with open(empty_path, "wb") as f:
        pass  # 0 bytes

    res = extract_document_text(empty_path)
    assert res.is_empty is True
    assert "empty" in res.error.lower()


def test_extract_corrupted_file(tmp_dir):
    corrupt_path = os.path.join(tmp_dir, "corrupt.docx")
    with open(corrupt_path, "wb") as f:
        f.write(b"not a valid zip docx binary content")

    res = extract_document_text(corrupt_path)
    assert res.is_empty is True
    assert "corrupt" in res.error.lower() or "unreadable" in res.error.lower()


def test_unsupported_file_type(tmp_dir):
    img_path = os.path.join(tmp_dir, "screenshot.png")
    with open(img_path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + b"\x00" * 20)

    res = extract_document_text(img_path)
    assert res.is_supported is False
    assert res.file_type == "image"
    assert "storage-only" in res.error.lower()


def test_nonexistent_file():
    res = extract_document_text("C:/nonexistent_file_path_xyz.pdf")
    assert res.is_empty is True
    assert res.is_supported is False
