# 补丁10：给 document_app.py 补上 import logging
# 根因：P7c 在 upload_and_parse 的异常处理中调用了 logging.error，
# 但 document_app.py 原本没有 import logging → 异常处理自身抛 NameError，
# 掩盖了真实错误，前端只看到 "NameError('logging' is not defined)"。
p = "/ragflow/api/apps/document_app.py"
src = open(p, encoding="utf-8").read()

if "import logging" in src:
    print("P10 already-applied")
else:
    src = src.replace("import json\nimport os.path", "import json\nimport logging\nimport os.path", 1)
    open(p, "w", encoding="utf-8").write(src)
    import ast
    ast.parse(src)
    print("P10 done: import logging added")