# -*- coding: utf-8 -*-
"""把 AI名称概念百科.xlsx 导出为一表一文件的 Markdown（供 GitHub 浏览）。"""
import os
import openpyxl

SRC = r"F:\Github\PythonProjects\ai\AI名称概念百科.xlsx"
OUT = r"F:\Github\PythonProjects\ai\AI名称概念百科"

wb = openpyxl.load_workbook(SRC)
SHEETS = wb.sheetnames


def cell(v):
    if v is None:
        return ""
    return str(v).replace("|", "\\|").replace("\n", "<br>").strip()


def table(header, rows):
    lines = ["| " + " | ".join(header) + " |",
             "|" + "|".join([" --- "] * len(header)) + "|"]
    for r in rows:
        lines.append("| " + " | ".join(cell(x) for x in r) + " |")
    return "\n".join(lines)


def fname(i, name):
    return "%02d-%s.md" % (i, name)


def nav(i):
    parts = []
    if i > 0:
        parts.append("[← %s](%s)" % (SHEETS[i - 1], fname(i - 1, SHEETS[i - 1])))
    parts.append("[索引](%s)" % fname(0, SHEETS[0]))
    if i < len(SHEETS) - 1:
        parts.append("[%s →](%s)" % (SHEETS[i + 1], fname(i + 1, SHEETS[i + 1])))
    return " · ".join(parts)


parsed = []
for i, ws in enumerate(wb.worksheets):
    name = ws.title
    title = ws["A1"].value or name
    if name == "使用说明":
        rows = [[ws.cell(r, 1).value, ws.cell(r, 2).value] for r in range(3, ws.max_row + 1)]
        rows = [r for r in rows if r[0]]
        blocks = [("使用说明", ["项目", "内容"], rows[:8]),
                  ("合并后的补充", ["项目", "内容"], rows[8:])]
        desc = "文件导航与阅读方式"
    else:
        header = [cell(c.value) for c in ws[2]]
        rows = [[c.value for c in row]
                for row in ws.iter_rows(min_row=3, max_row=ws.max_row)]
        blocks = [(None, header, rows)]
        desc = "%d 行 × %d 列" % (len(rows), len(header))
    parsed.append({"i": i, "name": name, "title": title,
                   "blocks": blocks, "desc": desc})

index_rows = [[str(p["i"]), "[%s](%s)" % (p["name"], fname(p["i"], p["name"])), p["desc"]]
              for p in parsed]
index_table = table(["#", "表", "内容"], index_rows)

os.makedirs(OUT, exist_ok=True)
written = []
for p in parsed:
    i, name = p["i"], p["name"]
    parts = ["# %s" % name, "",
             "> %s" % p["title"],
             "> 来源：`AI名称概念百科.xlsx` · 表 %d/%d" % (i + 1, len(SHEETS)), ""]
    if name == "使用说明":
        parts += ["## 全表目录", "", index_table, ""]
    for heading, header, rows in p["blocks"]:
        if heading:
            parts += ["## %s" % heading, ""]
        parts += [table(header, rows), ""]
    parts += ["---", "",
              nav(i) + "　·　数据源 `AI名称概念百科.xlsx`（改动请改 xlsx 后重新导出）", ""]
    path = os.path.join(OUT, fname(i, name))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(parts))
    written.append((fname(i, name), os.path.getsize(path)))

for w in written:
    print("%-28s %6d B" % w)
print("total", len(written), "files ->", OUT)
