#!/usr/bin/env python3
"""P12: 修正检索参数，解决"资料在库里但检索不到"

根因诊断：
- content_ltks 是 whitespace 分词字段，口语化长句无法命中 → BM25 得分 0
- 混合得分 = (1-vec_w)*bm25_norm + vec_w*vec_score，vec_w=0.3 时
  0.3*0.88 = 0.264，勉强过 threshold=0.2；一旦 BM25 有噪声分或向量分偏低就被卡掉
- 实测：口语化 query BM25 召回 0 条，向量检索正常（0.85+）

修复：
1. similarity_threshold 0.2 → 0.05（几乎不过滤，让排序说话）
2. vector_similarity_weight 0.3 → 0.7（让可靠的向量检索主导）
3. top_n 8 → 16（多召回，给 LLM 足够上下文）
"""
import pymysql, os, json

conn = pymysql.connect(
    host=os.environ.get("MYSQL_HOST", "mysql"),
    user="root", password="infini_rag_flow",
    database="rag_flow", charset="utf8mb4")
cur = conn.cursor()

cur.execute("SELECT id, name, similarity_threshold, vector_similarity_weight, top_n FROM dialog")
rows = cur.fetchall()
print(f"found {len(rows)} dialog(s)")

for did, dname, st, vw, tn in rows:
    print(f"\n[BEFORE] {dname}: threshold={st} vec_w={vw} top_n={tn}")
    cur.execute(
        "UPDATE dialog SET similarity_threshold=%s, vector_similarity_weight=%s, top_n=%s WHERE id=%s",
        (0.05, 0.7, 16, did))
    print(f"[AFTER ] {dname}: threshold=0.05 vec_w=0.7 top_n=16")

conn.commit()
cur.execute("SELECT id, name, similarity_threshold, vector_similarity_weight, top_n FROM dialog")
for r in cur.fetchall():
    print("VERIFY:", r)
conn.close()
print("\nOK: retrieval params tuned. Restart ragflow to take effect.")