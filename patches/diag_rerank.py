#!/usr/bin/env python3
"""诊断 rerank 模型调用是否挂起（P13 刚绑定的 gte-rerank）"""
import time, json, urllib.request, base64, sys

# 从容器内拿 rerank 配置
import pymysql, os
conn = pymysql.connect(host=os.environ.get("MYSQL_HOST", "mysql"), user="root",
                       password="infini_rag_flow", database="rag_flow", charset="utf8mb4")
cur = conn.cursor()
cur.execute("SELECT llm_name, api_base, api_key FROM tenant_llm WHERE model_type='rerank' AND status='1' LIMIT 1")
row = cur.fetchone()
conn.close()
if not row:
    print("no rerank model configured"); sys.exit(0)
name, base, key = row
print(f"rerank model: {name}\nbase: {base}\nkey len: {len(key or '')}")

# RAGFlow 的 rerank 调用格式（Jina/Cohere 兼容）
url = base.rstrip("/") + "/rerank"
body = {
    "model": name,
    "query": "这个企业是否具有投标资格",
    "documents": ["企业资质包括营业执照、3A诚信供应商认证", "招标投标法规定投标人应当具备承担招标项目的能力", "【目标企业简称】简介"],
    "top_n": 3
}
req = urllib.request.Request(url, data=json.dumps(body).encode(),
    headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"}, method="POST")
t0 = time.time()
print(f"[{t0:.1f}] 调用 rerank...")
try:
    r = urllib.request.urlopen(req, timeout=30)
    resp = json.load(r)
    print(f"[+{time.time()-t0:.1f}s] OK: {json.dumps(resp, ensure_ascii=False)[:300]}")
except Exception as e:
    err = ""
    if hasattr(e, "read"):
        err = e.read().decode()[:300]
    print(f"[FAIL +{time.time()-t0:.1f}s] {type(e).__name__}: {e}\n{err}")