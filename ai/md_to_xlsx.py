# -*- coding: utf-8 -*-
"""把 Markdown 文件夹合成一个 Excel 工作簿：每个 .md 文件一个 sheet。

Markdown 是唯一源文件；需要 Excel 时运行：

    python ai/md_to_xlsx.py
    python ai/md_to_xlsx.py "ai/AI名称概念百科" -o "ai/AI名称概念百科.xlsx"

支持：
- 每篇 md 的第一个 `# ` 或 `> ` 作为 sheet 标题；
- 标准 Markdown 表格（含 `\\|` 转义与 `<br>` 换行）；
- `[文字](链接)` 与裸 URL 自动转成 Excel 超链接；
- 多表格页面（如 00-使用说明）按区块写入同一个 sheet；
- 自动跳过 `## 全表目录`，避免生成循环目录。
"""

from __future__ import annotations

import argparse
import math
import re
import sys
import unicodedata
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

HERE = Path(__file__).resolve().parent
DEFAULT_DIR = HERE / "AI名称概念百科"
DEFAULT_OUT = HERE / "AI名称概念百科.xlsx"

SKIP_SECTIONS = {"全表目录"}

TITLE_FILL = PatternFill("solid", fgColor="1F4E79")
HEADER_FILL = PatternFill("solid", fgColor="D9E2F3")
SECTION_FILL = PatternFill("solid", fgColor="EDEDED")
THIN = Side(style="thin", color="B7B7B7")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
LINK_RE = re.compile(r"^\[([^\]]+)\]\(([^)]+)\)$")
URL_RE = re.compile(r"^https?://\S+$")


def split_row(line: str) -> list[str]:
    """按未转义的 | 拆分表格行，保留 \\| 为字面量。"""
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|") and not text.endswith(r"\|"):
        text = text[:-1]

    cells: list[str] = []
    buf: list[str] = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text) and text[i + 1] == "|":
            buf.append("|")
            i += 2
            continue
        if ch == "|":
            cells.append("".join(buf))
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    cells.append("".join(buf))
    return [cell.strip() for cell in cells]


def is_separator(line: str) -> bool:
    text = line.strip()
    if not text.startswith("|") or not text.endswith("|"):
        return False
    inner = text.strip("|").strip()
    return bool(inner) and "-" in inner and all(ch in "|:- " for ch in inner)


def clean_cell(raw: str) -> str:
    text = raw.replace("<br />", "\n").replace("<br/>", "\n").replace("<br>", "\n")
    text = text.replace("**", "").replace("__", "").replace("`", "")
    return text.strip()


def parse_cell(raw: str) -> tuple[str, str | None]:
    text = clean_cell(raw)
    match = LINK_RE.match(text)
    if match:
        return match.group(1), match.group(2)
    return text, None


def parse_markdown(path: Path) -> tuple[str, list[tuple[str | None, list[str], list[list[tuple[str, str | None]]]]]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    title = ""
    quotes: list[str] = []
    for line in lines:
        if line.startswith("# ") and not title:
            title = line[2:].strip()
        if line.startswith("> "):
            quotes.append(line[2:].strip())
    if quotes:
        title = quotes[0] or title

    blocks: list[tuple[str | None, list[str], list[list[tuple[str, str | None]]]]] = []
    heading: str | None = None
    skip_next_table = False
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith("## "):
            current = line[3:].strip()
            if current in SKIP_SECTIONS:
                heading = None
                skip_next_table = True
            else:
                heading = current
                skip_next_table = False
            i += 1
            continue

        if line.startswith("|") and i + 1 < len(lines) and is_separator(lines[i + 1]):
            header = [parse_cell(cell)[0] for cell in split_row(line)]
            rows: list[list[tuple[str, str | None]]] = []
            j = i + 2
            while j < len(lines) and lines[j].strip().startswith("|"):
                if is_separator(lines[j]):
                    j += 1
                    continue
                rows.append([parse_cell(cell) for cell in split_row(lines[j])])
                j += 1
            if not skip_next_table:
                blocks.append((heading, header, rows))
            heading = None
            skip_next_table = False
            i = j
            continue

        i += 1

    return title or path.stem, blocks


def display_width(text: object) -> int:
    total = 0
    for ch in str(text):
        total += 2 if unicodedata.east_asian_width(ch) in "WF" else 1
    return total


def estimate_lines(text: object, width: int) -> int:
    count = 0
    for part in str(text).split("\n"):
        count += max(1, math.ceil(display_width(part) / max(1, width - 2)))
    return count


def column_widths(blocks: list[tuple[str | None, list[str], list[list[tuple[str, str | None]]]]], max_cols: int) -> list[int]:
    values: list[list[str]] = [[] for _ in range(max_cols)]
    for _heading, header, rows in blocks:
        for index, value in enumerate(header):
            values[index].append(value)
        for row in rows:
            for index, (value, _url) in enumerate(row):
                values[index].append(value)
    widths: list[int] = []
    for column in values:
        content = max((display_width(value) for value in column), default=8)
        widths.append(max(10, min(60, content + 2)))
    return widths


def set_cell_value(cell, value: str) -> None:
    # 避免以 = 开头的文本被 Excel 当成公式。
    cell.value = "'" + value if value.startswith("=") else value


def write_sheet(ws: Worksheet, title: str, blocks: list[tuple[str | None, list[str], list[list[tuple[str, str | None]]]]]) -> int:
    if not blocks:
        ws.merge_cells("A1:B1")
        cell = ws.cell(1, 1, title)
        cell.font = Font(bold=True, size=14, color="FFFFFF")
        cell.fill = TITLE_FILL
        cell.alignment = Alignment(vertical="center")
        ws.cell(3, 1, "（未找到 Markdown 表格）")
        return 0

    max_cols = 1
    for _heading, header, rows in blocks:
        max_cols = max(max_cols, len(header), *(len(row) for row in rows))
    widths = column_widths(blocks, max_cols)

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_cols)
    title_cell = ws.cell(1, 1, title)
    title_cell.font = Font(bold=True, size=14, color="FFFFFF")
    title_cell.fill = TITLE_FILL
    title_cell.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 26

    single_table = len(blocks) == 1 and blocks[0][0] is None
    row = 2
    header_row = 0
    last_data_row = 0
    for heading, header, rows in blocks:
        if heading:
            ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=max_cols)
            section = ws.cell(row, 1, heading)
            section.font = Font(bold=True, size=11, color="1F4E79")
            section.fill = SECTION_FILL
            section.alignment = Alignment(vertical="center")
            ws.row_dimensions[row].height = 22
            row += 1

        header_row = row
        header_lines = 1
        for col in range(1, max_cols + 1):
            value = header[col - 1] if col - 1 < len(header) else ""
            cell = ws.cell(row, col, value)
            cell.font = Font(bold=True)
            cell.fill = HEADER_FILL
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = BORDER
            header_lines = max(header_lines, estimate_lines(value, widths[col - 1]))
        ws.row_dimensions[row].height = min(60, max(22, 15 * header_lines))
        row += 1

        for data in rows:
            max_lines = 1
            for col in range(1, max_cols + 1):
                value, url = data[col - 1] if col - 1 < len(data) else ("", None)
                cell = ws.cell(row, col)
                set_cell_value(cell, value)
                cell.alignment = Alignment(vertical="top", wrap_text=True)
                cell.border = BORDER
                if url:
                    cell.hyperlink = url
                    cell.font = Font(color="0563C1", underline="single")
                elif URL_RE.match(value):
                    cell.hyperlink = value
                    cell.font = Font(color="0563C1", underline="single")
                max_lines = max(max_lines, estimate_lines(value, widths[col - 1]))
            ws.row_dimensions[row].height = min(120, max(18, 15 * max_lines))
            last_data_row = row
            row += 1

        row += 1  # 表格之间留空行

    for index, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(index)].width = width

    if single_table and header_row:
        ws.freeze_panes = f"B{header_row + 1}"
        ws.auto_filter.ref = f"A{header_row}:{get_column_letter(max_cols)}{last_data_row}"

    return sum(len(rows) for _heading, _header, rows in blocks)


def unique_sheet_name(path: Path, used: set[str]) -> str:
    name = re.sub(r"^\d+[-_ ]*", "", path.stem)
    name = re.sub(r"[\[\]:*?/\\]", "-", name).strip() or "Sheet"
    candidate = name[:31]
    index = 2
    while candidate.lower() in used:
        suffix = f"-{index}"
        candidate = (name[: 31 - len(suffix)] + suffix)[:31]
        index += 1
    used.add(candidate.lower())
    return candidate


def build(folder: Path, output: Path) -> int:
    if not folder.is_dir():
        print(f"目录不存在: {folder}", file=sys.stderr)
        return 1
    files = sorted(folder.glob("*.md"))
    if not files:
        print(f"目录里没有 .md 文件: {folder}", file=sys.stderr)
        return 1

    workbook = Workbook()
    workbook.remove(workbook.active)
    used: set[str] = set()
    total_rows = 0

    for path in files:
        title, blocks = parse_markdown(path)
        sheet = workbook.create_sheet(unique_sheet_name(path, used))
        rows = write_sheet(sheet, title, blocks)
        total_rows += rows
        print(f"  {path.name:24s} -> {sheet.title:20s} {rows:4d} 行")

    workbook.properties.title = "AI 名称概念百科"
    workbook.properties.creator = "md_to_xlsx.py"
    output.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(output)
    print(f"\n已生成 {output}（{len(files)} 个 sheet，{total_rows} 行）")
    return 0


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    parser = argparse.ArgumentParser(description="把 Markdown 文件夹合成一个 Excel 工作簿，每个 md 一个 sheet。")
    parser.add_argument("folder", nargs="?", default=str(DEFAULT_DIR), help=f"Markdown 目录，默认 {DEFAULT_DIR}")
    parser.add_argument("-o", "--output", default=str(DEFAULT_OUT), help=f"输出 xlsx，默认 {DEFAULT_OUT}")
    args = parser.parse_args()
    return build(Path(args.folder), Path(args.output))


if __name__ == "__main__":
    raise SystemExit(main())
