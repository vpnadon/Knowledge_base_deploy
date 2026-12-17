# 补丁1：document_app.py 附件上传 request.file → request.files（v0.22.1 Quart bug）
p = "/ragflow/api/apps/document_app.py"
lines = open(p, encoding="utf-8").read().split("\n")
# 找到 upload_and_parse 里的 request.file（单数）改为 request.files（复数）
changed = False
for i, ln in enumerate(lines):
    if "files = await request.file" in ln and "request.files" not in ln:
        lines[i] = ln.replace("request.file", "request.files")
        changed = True
open(p, "w", encoding="utf-8").write("\n".join(lines))
import ast
ast.parse("\n".join(lines))
print("P1 done" if changed else "P1 already-applied")