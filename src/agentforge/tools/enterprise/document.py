"""Document processing tools - PDF, Excel, CSV."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

from agentforge.tools.base import ToolExecutionError
from agentforge.tools.registry import tool


@tool(name="read_pdf", category="enterprise", timeout=30)
async def read_pdf(path: str, pages: str = "") -> str:
    """Extract text from a PDF file.

    Args:
        path: Path to PDF file
        pages: Page range (e.g. '1-5', '1,3,5', empty for all)
    """
    try:
        import pymupdf
    except ImportError:
        raise ToolExecutionError("pymupdf not installed. Run: pip install agentforge[enterprise]")

    file_path = Path(path).expanduser().resolve()
    if not file_path.exists():
        raise ToolExecutionError(f"File not found: {path}")

    doc = pymupdf.open(str(file_path))
    text_parts = []

    if pages:
        # Parse page ranges
        page_nums = set()
        for part in pages.split(","):
            if "-" in part:
                start, end = part.split("-", 1)
                page_nums.update(range(int(start) - 1, int(end)))
            else:
                page_nums.add(int(part) - 1)
        target_pages = sorted(page_nums)
    else:
        target_pages = list(range(len(doc)))

    for page_num in target_pages:
        if 0 <= page_num < len(doc):
            page = doc[page_num]
            text_parts.append(f"--- Page {page_num + 1} ---\n{page.get_text()}")

    doc.close()
    return "\n\n".join(text_parts) if text_parts else "(no text extracted)"


@tool(name="read_excel", category="enterprise", timeout=30)
async def read_excel(path: str, sheet: str = "", max_rows: int = 100) -> str:
    """Read data from an Excel file.

    Args:
        path: Path to Excel file
        sheet: Sheet name (empty for first sheet)
        max_rows: Maximum rows to return
    """
    try:
        import openpyxl
    except ImportError:
        raise ToolExecutionError("openpyxl not installed. Run: pip install agentforge[enterprise]")

    file_path = Path(path).expanduser().resolve()
    if not file_path.exists():
        raise ToolExecutionError(f"File not found: {path}")

    wb = openpyxl.load_workbook(str(file_path), read_only=True, data_only=True)

    if sheet:
        ws = wb[sheet]
    else:
        ws = wb.active

    rows = []
    for i, row in enumerate(ws.iter_rows(values_only=True)):
        if i >= max_rows:
            rows.append(f"... ({ws.max_row - max_rows} more rows)")
            break
        rows.append("\t".join(str(cell) if cell is not None else "" for cell in row))

    wb.close()
    return f"Sheet: {ws.title} ({ws.max_row} rows x {ws.max_column} cols)\n\n" + "\n".join(rows)


@tool(name="read_csv", category="enterprise")
async def read_csv(path: str, delimiter: str = ",", max_rows: int = 100) -> str:
    """Read and display a CSV file.

    Args:
        path: Path to CSV file
        delimiter: Column delimiter
        max_rows: Maximum rows to return
    """
    file_path = Path(path).expanduser().resolve()
    if not file_path.exists():
        raise ToolExecutionError(f"File not found: {path}")

    rows = []
    with open(file_path, newline="", errors="replace") as f:
        reader = csv.reader(f, delimiter=delimiter)
        for i, row in enumerate(reader):
            if i >= max_rows:
                rows.append("... (truncated)")
                break
            rows.append(delimiter.join(row))

    return "\n".join(rows)


@tool(name="csv_to_json", category="enterprise")
async def csv_to_json(path: str, max_rows: int = 100) -> str:
    """Convert a CSV file to JSON format.

    Args:
        path: Path to CSV file
        max_rows: Maximum rows to convert
    """
    file_path = Path(path).expanduser().resolve()
    if not file_path.exists():
        raise ToolExecutionError(f"File not found: {path}")

    with open(file_path, newline="", errors="replace") as f:
        reader = csv.DictReader(f)
        records = []
        for i, row in enumerate(reader):
            if i >= max_rows:
                break
            records.append(dict(row))

    return json.dumps(records, indent=2)


@tool(name="generate_report", category="enterprise", requires_confirmation=True)
async def generate_report(
    data: str,
    output_path: str,
    title: str = "Report",
    format: str = "csv",
) -> str:
    """Generate a report file from structured data.

    Args:
        data: JSON array of records
        output_path: Output file path
        title: Report title
        format: Output format (csv, json)
    """
    records = json.loads(data)
    out_path = Path(output_path).expanduser().resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if format == "csv":
        if not records:
            out_path.write_text("")
            return f"Empty report written to {out_path}"
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)
        out_path.write_text(output.getvalue())
    elif format == "json":
        out_path.write_text(json.dumps({"title": title, "data": records}, indent=2))
    else:
        raise ToolExecutionError(f"Unsupported format: {format}")

    return f"Report '{title}' written to {out_path} ({len(records)} records)"
