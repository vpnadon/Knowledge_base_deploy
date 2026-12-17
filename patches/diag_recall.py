#!/usr/bin/env python3
"""诊断：为什么助手说"未找到"——测试各类关键词的检索召回"""
import urllib.request, json, base64

KB = "934c1788f51011f1acb4ae28903bc84c"
IDX = "ragflow_e29f7774f46d11f1951fd6aa49ba24fd"

def es(body):
    req = urllib.request.Request(f"http://es01:9200/{IDX}/_search",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": "Basic " + base64.b64encode(b"elastic:infini_rag_flow").decode()},
        method="POST")
    return json.load(urllib.request.urlopen(req))

queries = ["体系认证 质量 环境 职业健康安全", "同类项目业绩 合同", "项目团队 人员 社保", "企业信用 财务 净资产", "ISO9001 认证证书"]

for q in queries:
    body = {"size": 4,
            "query": {"bool": {"filter": [{"term": {"kb_id": KB}}],
                "must": [{"match": {"content_ltks": {"query": q}}}]}},
            "_source": ["docnm_kwd"]}
    r = es(body)
    print(f"\n=== Q: {q}  → {r['hits']['total']['value']} 条")
    seen = set()
    for h in r["hits"]["hits"]:
        n = h["_source"].get("docnm_kwd", "")
        if n not in seen:
            seen.add(n)
            print(f"   {n[:65]}")