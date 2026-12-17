#!/usr/bin/env python3
"""验证 P16b 修复后 chat_model.py 能正常导入，看门狗代码在位"""
import ast, sys

path = "/ragflow/rag/llm/chat_model.py"
src = open(path, encoding="utf-8").read()

# 1. AST 解析
try:
    tree = ast.parse(src)
    print("[OK] ast.parse passed")
except SyntaxError as e:
    print(f"[FAIL] SyntaxError: {e}")
    sys.exit(1)

# 2. 检查 continue 是否都在循环内（遍历 AST）
class ContinueChecker(ast.NodeVisitor):
    def __init__(self):
        self.loop_depth = 0
        self.bad = []
    def visit_For(self, node):
        self.loop_depth += 1
        self.generic_visit(node)
        self.loop_depth -= 1
    def visit_While(self, node):
        self.loop_depth += 1
        self.generic_visit(node)
        self.loop_depth -= 1
    def visit_Continue(self, node):
        if self.loop_depth == 0:
            self.bad.append(node.lineno)

chk = ContinueChecker()
chk.visit(tree)
if chk.bad:
    print(f"[FAIL] continue outside loop at lines: {chk.bad}")
    sys.exit(1)
print("[OK] all continue statements are inside loops")

# 3. 真实导入模块
try:
    import rag.llm.chat_model as m
    print("[OK] module import passed")
except Exception as e:
    print(f"[FAIL] import error: {type(e).__name__}: {e}")
    sys.exit(1)

# 4. 看门狗代码在位
assert "CHAT-WATCHDOG" in src, "watchdog missing"
assert "import threading" in src, "threading import missing"
assert "_wd_thread.start()" in src, "watchdog not started"
print("[OK] watchdog code present")
print("\nALL CHECKS PASSED")