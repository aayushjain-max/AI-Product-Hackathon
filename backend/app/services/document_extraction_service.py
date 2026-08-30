import os
import re
import logging
from dataclasses import dataclass
from typing import Optional, Dict, Any, List

logger = logging.getLogger("nexus.document_extraction")


@dataclass
class DocumentExtractionResult:
    text: str
    page_or_sheet_count: int
    extracted_chars: int
    file_type: str
    is_empty: bool
    is_supported: bool
    error: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


def normalize_extracted_text(raw_text: str) -> str:
    """
    Normalizes whitespace and cleans up raw extracted document text.
    Preserves meaningful paragraph breaks while collapsing excessive blank lines.
    """
    if not raw_text:
        return ""
    # Normalize unicode spaces and non-breaking spaces
    text = raw_text.replace("\u00a0", " ").replace("\r\n", "\n").replace("\r", "\n")
    # Collapse multiple consecutive blank lines to at most 2
    text = re.sub(r"\n{3,}", "\n\n", text)
    # Strip trailing and leading line whitespace
    lines = [line.strip() for line in text.split("\n")]
    text = "\n".join(lines)
    return text.strip()


def extract_pdf_text(file_path: str) -> DocumentExtractionResult:
    """
    Extracts text from PDF files using pypdf across all available pages.
    """
    try:
        from pypdf import PdfReader

        reader = PdfReader(file_path)
        if reader.is_encrypted:
            try:
                # Try decrypting with empty password if standard permissions allow
                reader.decrypt("")
            except Exception as dec_err:
                logger.warning("Encrypted PDF could not be decrypted: %s (%s)", file_path, dec_err)
                return DocumentExtractionResult(
                    text="",
                    page_or_sheet_count=0,
                    extracted_chars=0,
                    file_type="pdf",
                    is_empty=True,
                    is_supported=True,
                    error="PDF is password protected and cannot be extracted."
                )

        page_texts: List[str] = []
        page_count = len(reader.pages)

        for idx, page in enumerate(reader.pages):
            try:
                extracted = page.extract_text() or ""
                if extracted.strip():
                    page_texts.append(f"--- Page {idx + 1} ---\n{extracted.strip()}")
            except Exception as page_err:
                logger.warning("Error extracting page %d in %s: %s", idx + 1, file_path, page_err)

        full_text = normalize_extracted_text("\n\n".join(page_texts))
        is_empty = len(full_text) == 0

        return DocumentExtractionResult(
            text=full_text,
            page_or_sheet_count=page_count,
            extracted_chars=len(full_text),
            file_type="pdf",
            is_empty=is_empty,
            is_supported=True,
            metadata={"page_count": page_count}
        )

    except Exception as e:
        logger.error("PDF extraction failed for %s: %s", file_path, e, exc_info=True)
        return DocumentExtractionResult(
            text="",
            page_or_sheet_count=0,
            extracted_chars=0,
            file_type="pdf",
            is_empty=True,
            is_supported=True,
            error=f"Corrupt or unreadable PDF: {str(e)}"
        )


def extract_docx_text(file_path: str) -> DocumentExtractionResult:
    """
    Extracts text from DOCX files using python-docx, including paragraphs and tables.
    """
    try:
        import docx

        doc = docx.Document(file_path)
        sections_text: List[str] = []

        # 1. Paragraphs
        for para in doc.paragraphs:
            p_text = para.text.strip()
            if p_text:
                sections_text.append(p_text)

        # 2. Tables
        table_count = len(doc.tables)
        for t_idx, table in enumerate(doc.tables):
            table_rows: List[str] = []
            for row in table.rows:
                row_cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
                # Avoid duplicate cell text from merged cells
                cleaned_cells = []
                for cell_val in row_cells:
                    if not cleaned_cells or cell_val != cleaned_cells[-1]:
                        cleaned_cells.append(cell_val)
                if any(cleaned_cells):
                    table_rows.append(" | ".join(cleaned_cells))
            if table_rows:
                sections_text.append(f"--- Table {t_idx + 1} ---\n" + "\n".join(table_rows))

        full_text = normalize_extracted_text("\n\n".join(sections_text))
        is_empty = len(full_text) == 0

        return DocumentExtractionResult(
            text=full_text,
            page_or_sheet_count=1,
            extracted_chars=len(full_text),
            file_type="docx",
            is_empty=is_empty,
            is_supported=True,
            metadata={"paragraph_count": len(doc.paragraphs), "table_count": table_count}
        )

    except Exception as e:
        logger.error("DOCX extraction failed for %s: %s", file_path, e, exc_info=True)
        return DocumentExtractionResult(
            text="",
            page_or_sheet_count=0,
            extracted_chars=0,
            file_type="docx",
            is_empty=True,
            is_supported=True,
            error=f"Corrupt or unreadable DOCX: {str(e)}"
        )


def extract_spreadsheet_text(file_path: str, ext: str) -> DocumentExtractionResult:
    """
    Extracts cell data from spreadsheets (XLSX, XLS, CSV) and converts to structured text.
    """
    try:
        if ext == ".csv":
            try:
                import pandas as pd
                df = pd.read_csv(file_path, nrows=500, encoding_errors="ignore")
                text = df.to_string(index=False)
                full_text = normalize_extracted_text(text)
                return DocumentExtractionResult(
                    text=full_text,
                    page_or_sheet_count=1,
                    extracted_chars=len(full_text),
                    file_type="csv",
                    is_empty=len(full_text) == 0,
                    is_supported=True,
                    metadata={"row_count": len(df), "columns": list(df.columns)}
                )
            except Exception:
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read(50000)
                full_text = normalize_extracted_text(content)
                return DocumentExtractionResult(
                    text=full_text,
                    page_or_sheet_count=1,
                    extracted_chars=len(full_text),
                    file_type="csv",
                    is_empty=len(full_text) == 0,
                    is_supported=True
                )

        # Excel spreadsheets (.xlsx, .xls)
        import openpyxl

        wb = openpyxl.load_workbook(file_path, data_only=True, read_only=True)
        sheet_texts: List[str] = []
        sheet_count = len(wb.sheetnames)

        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            sheet_rows: List[str] = []
            row_idx = 0
            for row in ws.iter_rows(values_only=True):
                row_idx += 1
                if row_idx > 500:  # Bound processing per sheet to prevent OOM
                    sheet_rows.append("... [Additional rows truncated for performance]")
                    break
                row_vals = [str(v).strip() for v in row if v is not None and str(v).strip() != ""]
                if row_vals:
                    sheet_rows.append(" | ".join(row_vals))

            if sheet_rows:
                sheet_texts.append(f"--- Sheet: {sheet_name} ---\n" + "\n".join(sheet_rows))

        wb.close()
        full_text = normalize_extracted_text("\n\n".join(sheet_texts))
        is_empty = len(full_text) == 0

        return DocumentExtractionResult(
            text=full_text,
            page_or_sheet_count=sheet_count,
            extracted_chars=len(full_text),
            file_type="xlsx",
            is_empty=is_empty,
            is_supported=True,
            metadata={"sheet_names": wb.sheetnames, "sheet_count": sheet_count}
        )

    except Exception as e:
        logger.error("Spreadsheet extraction failed for %s: %s", file_path, e, exc_info=True)
        return DocumentExtractionResult(
            text="",
            page_or_sheet_count=0,
            extracted_chars=0,
            file_type="spreadsheet",
            is_empty=True,
            is_supported=True,
            error=f"Corrupt or unreadable spreadsheet: {str(e)}"
        )


def extract_plain_text(file_path: str) -> DocumentExtractionResult:
    """
    Extracts text from plain text files (.txt, .md, .log, etc.).
    """
    try:
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read(100000)
        except UnicodeDecodeError:
            with open(file_path, "r", encoding="latin-1", errors="ignore") as f:
                content = f.read(100000)

        full_text = normalize_extracted_text(content)
        return DocumentExtractionResult(
            text=full_text,
            page_or_sheet_count=1,
            extracted_chars=len(full_text),
            file_type="text",
            is_empty=len(full_text) == 0,
            is_supported=True
        )
    except Exception as e:
        logger.error("Plain text extraction failed for %s: %s", file_path, e)
        return DocumentExtractionResult(
            text="",
            page_or_sheet_count=0,
            extracted_chars=0,
            file_type="text",
            is_empty=True,
            is_supported=True,
            error=f"Could not read text file: {str(e)}"
        )


def extract_document_text(
    file_path: str,
    content_type: Optional[str] = None,
    file_name: Optional[str] = None
) -> DocumentExtractionResult:
    """
    Clean unified document text extraction layer.
    Safely identifies document type, extracts text with appropriate library,
    normalizes whitespace, handles errors, and flags unsupported formats.
    """
    if not file_path or not os.path.exists(file_path):
        return DocumentExtractionResult(
            text="",
            page_or_sheet_count=0,
            extracted_chars=0,
            file_type="unknown",
            is_empty=True,
            is_supported=False,
            error="File path does not exist on disk."
        )

    # Check file size (empty file check)
    try:
        file_size = os.path.getsize(file_path)
        if file_size == 0:
            return DocumentExtractionResult(
                text="",
                page_or_sheet_count=0,
                extracted_chars=0,
                file_type="empty",
                is_empty=True,
                is_supported=True,
                error="Uploaded file is empty (0 bytes)."
            )
    except Exception as err:
        return DocumentExtractionResult(
            text="",
            page_or_sheet_count=0,
            extracted_chars=0,
            file_type="unknown",
            is_empty=True,
            is_supported=False,
            error=f"Could not access file size: {err}"
        )

    effective_name = file_name or os.path.basename(file_path)
    ext = os.path.splitext(effective_name)[1].lower()

    # Route based on extension
    if ext == ".pdf":
        return extract_pdf_text(file_path)
    elif ext in [".docx", ".doc"]:
        if ext == ".doc":
            # Old binary doc format - attempt plain text or mark cleanly
            return DocumentExtractionResult(
                text="",
                page_or_sheet_count=0,
                extracted_chars=0,
                file_type="doc",
                is_empty=True,
                is_supported=False,
                error="Legacy .doc format requires conversion to .docx for structured extraction."
            )
        return extract_docx_text(file_path)
    elif ext in [".xlsx", ".xls", ".csv", ".tsv"]:
        return extract_spreadsheet_text(file_path, ext)
    elif ext in [".txt", ".md", ".log", ".json", ".rtf"]:
        return extract_plain_text(file_path)
    elif ext in [".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".svg"]:
        return DocumentExtractionResult(
            text="",
            page_or_sheet_count=1,
            extracted_chars=0,
            file_type="image",
            is_empty=True,
            is_supported=False,
            error="Image files are preserved as storage-only visual assets."
        )
    else:
        return DocumentExtractionResult(
            text="",
            page_or_sheet_count=0,
            extracted_chars=0,
            file_type="unsupported",
            is_empty=True,
            is_supported=False,
            error=f"File extension '{ext}' is not supported for structured text extraction."
        )
