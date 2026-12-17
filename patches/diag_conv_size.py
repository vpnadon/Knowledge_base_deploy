#!/usr/bin/env python3
"""查对话消息的实际大小和 reference 数据量，判断前端为何加载异常"""
import pymysql, json

conn = pymysql.connect(host="mysql", user="root", password="infini_rag_flow",
                       database="rag_flow", charset="utf8mb4")
cur = conn.cursor()
cur.execute("SELECT id, message FROM conversation ORDER BY create_date DESC")
for cid, msg in cur.fetchall():
    raw_len = len(msg) if isinstance(msg, str) else len(json.dumps(msg, ensure_ascii=False))
    msgs = json.loads(msg) if isinstance(msg, str) else msg
    print(f"对话 {cid[:16]}... message 总大小: {raw_len/1024:.1f} KB, 消息数: {len(msgs)}")
    for i, m in enumerate(msgs):
        role = m.get("role", "?")
        keys = list(m.keys())
        ref = m.get("reference")
        ref_size = len(json.dumps(ref, ensure_ascii=False)) if ref else 0
        content_len = len(str(m.get("content", "")))
        print(f"  [{i}] {role}: content={content_len}字符, reference={ref_size/1024:.1f}KB, keys={keys}")
    print()
conn.close()