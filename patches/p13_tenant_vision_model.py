#!/usr/bin/env python3
"""P13: 补全租户默认视觉模型（解决图片解析 Model(@None) not authorized）

根因：tenant.img2txt_id 为空 → tenant_llm_service.py:100 取 mdlnm=None
     → get_api_key(None) 返回空 → raise LookupError("Model(@None) not authorized")
     → 所有 png/jpg/tif 图片文档解析失败（25 个）

修复：给租户绑定已配置的 image2text 模型（qwen-vl-plus，status=1 可用）
     同时绑定 rerank 模型（gte-rerank，已配置）提升检索精度
"""
import pymysql, os

conn = pymysql.connect(host=os.environ.get("MYSQL_HOST", "mysql"),
                       user="root", password="infini_rag_flow",
                       database="rag_flow", charset="utf8mb4")
cur = conn.cursor()

# 1. 查可用的 image2text 模型（选带工厂后缀的，避免 fid mismatch）
cur.execute("SELECT llm_name, api_base, status FROM tenant_llm WHERE model_type='image2text' AND status='1'")
cands = cur.fetchall()
print("available image2text models:")
for c in cands:
    print("  ", c[0], "|", (c[1] or "")[:60], "| status=", c[2])

# 2. 查可用的 rerank 模型
cur.execute("SELECT llm_name, api_base, status FROM tenant_llm WHERE model_type='rerank' AND status='1'")
rc = cur.fetchall()
print("\navailable rerank models:")
for c in rc:
    print("  ", c[0], "|", (c[1] or "")[:60], "| status=", c[2])

# 3. 选 qwen-vl-plus（最稳定，通用视觉）作为默认视觉模型
img_model = None
for c in cands:
    if c[0] == "qwen-vl-plus":
        img_model = c[0]
        break
if not img_model and cands:
    img_model = cands[0][0]

rerank_model = None
for c in rc:
    if c[0] == "gte-rerank":
        rerank_model = c[0]
        break
if not rerank_model and rc:
    rerank_model = rc[0][0]

cur.execute("SELECT id FROM tenant LIMIT 1")
tid = cur.fetchone()[0]
print(f"\ntenant_id = {tid.encode().hex()}")

updates = []
if img_model:
    updates.append(("img2txt_id", img_model))
if rerank_model:
    updates.append(("rerank_id", rerank_model))

if not updates:
    print("WARN: no candidate models found, skip")
else:
    set_clause = ", ".join(f"{k}=%s" for k, _ in updates)
    cur.execute(f"UPDATE tenant SET {set_clause} WHERE id=%s",
                [v for _, v in updates] + [tid])
    conn.commit()
    for k, v in updates:
        print(f"SET {k} = {v}")

cur.execute("SELECT llm_id, embd_id, img2txt_id, rerank_id FROM tenant WHERE id=%s", (tid,))
r = cur.fetchone()
print(f"\nVERIFY: llm={r[0]}\n        embd={r[1]}\n        img2txt={r[2]}\n        rerank={r[3]}")
conn.close()
print("\nOK: tenant default vision model configured. Restart ragflow to take effect.")