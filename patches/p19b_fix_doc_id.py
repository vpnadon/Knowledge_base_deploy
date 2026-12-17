# -*- coding: utf-8 -*-
"""P19-FIX: 修复 _merge_kbinfos_by_chunk_id 丢失 doc_id 字段导致 decorate_answer KeyError"""
import ast

TARGET = "/ragflow/api/db/services/dialog_service.py"
with open(TARGET, "r", encoding="utf-8") as f:
    src = f.read()

OLD = '''    doc_aggs = {}
    for kbinfos in kbinfos_list:
        for ck in kbinfos.get("chunks", []):
            cid = ck.get("id") or ck.get("chunk_id")
            if cid and cid not in seen:
                seen[cid] = True
                merged_chunks.append(ck)
            elif not cid:
                merged_chunks.append(ck)
        for agg in kbinfos.get("doc_aggs", []):
            dn = agg.get("doc_name") or agg.get("docnm_kwd") or ""
            if dn:
                doc_aggs[dn] = doc_aggs.get(dn, 0) + agg.get("count", 1)
    # 按 similarity 降序
    merged_chunks.sort(key=lambda x: float(x.get("similarity", 0)), reverse=True)
    doc_aggs_list = [{"doc_name": k, "count": v} for k, v in
                     sorted(doc_aggs.items(), key=lambda x: x[1] * -1)]'''

NEW = '''    doc_aggs = {}  # doc_name -> {"doc_id": ..., "count": ...}
    for kbinfos in kbinfos_list:
        for ck in kbinfos.get("chunks", []):
            cid = ck.get("id") or ck.get("chunk_id")
            if cid and cid not in seen:
                seen[cid] = True
                merged_chunks.append(ck)
            elif not cid:
                merged_chunks.append(ck)
        for agg in kbinfos.get("doc_aggs", []):
            dn = agg.get("doc_name") or agg.get("docnm_kwd") or ""
            did = agg.get("doc_id") or agg.get("document_id") or ""
            if dn:
                if dn not in doc_aggs:
                    doc_aggs[dn] = {"doc_id": did, "count": 0}
                doc_aggs[dn]["count"] += agg.get("count", 1)
    # 按 similarity 降序
    merged_chunks.sort(key=lambda x: float(x.get("similarity", 0)), reverse=True)
    doc_aggs_list = [{"doc_name": k, "doc_id": v["doc_id"], "count": v["count"]} for k, v in
                     sorted(doc_aggs.items(), key=lambda x: x[1]["count"] * -1)]'''

if OLD not in src:
    print("[P19-FIX] !!! 找不到待替换的旧代码块（可能已修复）")
    if '"doc_id": v["doc_id"]' in src:
        print("[P19-FIX] 已修复过，跳过")
        raise SystemExit(0)
    raise SystemExit(1)

src = src.replace(OLD, NEW, 1)
with open(TARGET, "w", encoding="utf-8") as f:
    f.write(src)
print("[P19-FIX] doc_aggs 已补回 doc_id 字段")

ast.parse(src)
print("[P19-FIX] ast.parse 通过")