# -*- coding: utf-8 -*-
"""P19 校验：真实 import + 辅助函数存在性 + continue 校验"""
import sys
sys.path.insert(0, "/ragflow")

# 1. 真实 import（P10/P16 教训：ast.parse 不够）
try:
    import api.db.services.dialog_service as m
    print("[P19-VERIFY] import OK")
except Exception as e:
    print("[P19-VERIFY] !!! import 失败:", e)
    import traceback
    traceback.print_exc()
    sys.exit(1)

# 2. 辅助函数存在性
for fn in ["_expand_qualification_queries", "_merge_kbinfos_by_chunk_id"]:
    ok = hasattr(m, fn)
    print(f"[P19-VERIFY] {fn}: {'OK' if ok else 'MISSING'}")
    if not ok:
        sys.exit(1)

# 3. 合并函数逻辑单测
test_kb1 = {"total": 2, "chunks": [
    {"id": "c1", "similarity": 0.9, "content": "a"},
    {"id": "c2", "similarity": 0.5, "content": "b"},
], "doc_aggs": [{"doc_name": "d1", "count": 2}]}
test_kb2 = {"total": 2, "chunks": [
    {"id": "c2", "similarity": 0.4, "content": "b-dup"},
    {"id": "c3", "similarity": 0.8, "content": "c"},
], "doc_aggs": [{"doc_name": "d2", "count": 1}, {"doc_name": "d1", "count": 1}]}
merged = m._merge_kbinfos_by_chunk_id([test_kb1, test_kb2])
ids = [c["id"] for c in merged["chunks"]]
print(f"[P19-VERIFY] merge 去重: ids={ids} (期望 c1,c3,c2 按sim降序)")
assert ids == ["c1", "c3", "c2"], f"去重/排序错误: {ids}"
assert merged["total"] == 3, f"total 错误: {merged['total']}"
print("[P19-VERIFY] merge 去重/排序 OK")

# 4. continue-outside-loop 校验
import ast, inspect
src = inspect.getsource(m)
class ContinueChecker(ast.NodeVisitor):
    def __init__(self):
        self.loop_depth = 0
        self.errors = []
    def visit_For(self, node):
        self.loop_depth += 1; self.generic_visit(node); self.loop_depth -= 1
    def visit_While(self, node):
        self.loop_depth += 1; self.generic_visit(node); self.loop_depth -= 1
    def visit_Continue(self, node):
        if self.loop_depth == 0:
            self.errors.append(f"line {node.lineno}")
cc = ContinueChecker()
cc.visit(ast.parse(src))
if cc.errors:
    print("[P19-VERIFY] !!! continue outside loop:", cc.errors)
    sys.exit(1)
print("[P19-VERIFY] continue 校验 OK")
print("[P19-VERIFY] 全部通过 ✓")