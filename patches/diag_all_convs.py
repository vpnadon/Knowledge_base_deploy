#!/usr/bin/env python3
"""查所有对话，找用户最后的问题在哪个对话里"""
import pymysql, json

conn = pymysql.connect(host="mysql", user="root", password="infini_rag_flow",
                       database="rag_flow", charset="utf8mb4")
cur = conn.cursor()
cur.execute("SELECT id, dialog_id, message, create_date, update_date FROM conversation ORDER BY create_date DESC")
rows = cur.fetchall()
print(f"共 {len(rows)} 个对话\n")
for cid, did, msg, cd, ud in rows:
    msgs = json.loads(msg) if isinstance(msg, str) else msg
    # 找最后一条 user 消息
    last_user = None
    for m in msgs:
        if m.get("role") == "user":
            last_user = str(m.get("content", ""))[:60]
    print(f"对话 {cid[:16]}... created={cd} updated={ud}")
    print(f"  消息数={len(msgs)}  最后用户问题: {last_user}")
    print(f"  最后消息role: {msgs[-1].get('role')} len={len(str(msgs[-1].get('content','')))}")
    print()
conn.close()