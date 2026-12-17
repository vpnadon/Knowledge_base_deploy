# -*- coding: utf-8 -*-
"""P19b 验证：确认合并后 doc_aggs 带 doc_id，decorate_answer 访问不再 KeyError"""
import sys
sys.path.insert(0, "/ragflow")
from common import settings
settings.init_settings()
import api.db.services.dialog_service as m

# 模拟原生 retriever 输出的 doc_aggs（带 doc_id）
kb1 = {"total": 1, "chunks": [{"id": "c1", "similarity": 0.9, "doc_id": "docA", "content": "x"}],
       "doc_aggs": [{"doc_name": "d1", "doc_id": "docA", "count": 1}]}
kb2 = {"total": 1, "chunks": [{"id": "c2", "similarity": 0.8, "doc_id": "docB", "content": "y"}],
       "doc_aggs": [{"doc_name": "d2", "doc_id": "docB", "count": 1}]}

merged = m._merge_kbinfos_by_chunk_id([kb1, kb2])
print("合并后 doc_aggs:", merged["doc_aggs"])

# 关键断言：每个 doc_aggs 条目必须有 doc_id
for d in merged["doc_aggs"]:
    assert "doc_id" in d, f"doc_aggs 条目缺 doc_id: {d}"
    assert "doc_name" in d, f"doc_aggs 条目缺 doc_name: {d}"
    assert "count" in d, f"doc_aggs 条目缺 count: {d}"
print("[OK] 所有 doc_aggs 条目都含 doc_id / doc_name / count")

# 模拟 decorate_answer 的访问（之前就是这里 KeyError）
idx = {"docA"}
recall_docs = [d for d in merged["doc_aggs"] if d["doc_id"] in idx]
print(f"[OK] decorate_answer 式访问成功，recall_docs={recall_docs}")

# 边界：doc_id 为空字符串也不应崩
kb3 = {"total": 1, "chunks": [], "doc_aggs": [{"doc_name": "d3", "count": 2}]}  # 无 doc_id
merged3 = m._merge_kbinfos_by_chunk_id([kb3])
print("无 doc_id 输入 -> 输出:", merged3["doc_aggs"])
for d in merged3["doc_aggs"]:
    assert "doc_id" in d, f"即使输入无 doc_id，输出也应补空串: {d}"
print("[OK] 无 doc_id 输入也安全（补空串）")

print("\n[P19b-VERIFY] 全部通过 ✓")