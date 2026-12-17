#!/usr/bin/env python3
"""查最新对话的消息列表，判断用户最后的问题是否丢失"""
import pymysql, json

conn = pymysql.connect(host="mysql", user="root", password="infini_rag_flow",
                       database="rag_flow", charset="utf8mb4")
cur = conn.cursor()
cur.execute("SELECT id, message, create_date FROM conversation ORDER BY create_date DESC LIMIT 1")
cid, msg, cd = cur.fetchone()
msgs = json.loads(msg) if isinstance(msg, str) else msg
print("conversation:", cid, "created:", cd)
print("消息数:", len(msgs))
for i, m in enumerate(msgs):
    role = m.get("role", "?")
    content = str(m.get("content", ""))
    preview = content[:90].replace("\n", " ")
    print(f"[{i}] {role}: len={len(content)} | {preview}")

# 重点：最后一条是不是 user（说明 assistant 回复没存上）
last = msgs[-1]
print("\n=== 最后一条 ===")
print("role:", last.get("role"))
print("content 长度:", len(str(last.get("content", ""))))
conn.close()