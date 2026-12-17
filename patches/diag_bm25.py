#!/usr/bin/env python3
"""对比：口语化 query vs 关键词 query 的 BM25 召回，验证融合得分被阈值卡掉的推断"""
import urllib.request, json, base64

KB = "934c1788f51011f1acb4ae28903bc84c"
IDX = "ragflow_e29f7774f46d11f1951fd6aa49ba24fd"

def es(body):
    req = urllib.request.Request(f"http://es01:9200/{IDX}/_search",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": "Basic " + base64.b64encode(b"elastic:infini_rag_flow").decode()},
        method="POST")
    try:
        return json.load(urllib.request.urlopen(req))
    except urllib.error.HTTPError as e:
        print("ERR:", e.read().decode()[:300]); return {"hits": {"hits": [], "total": {"value": 0}}}

# RAGFlow 用的关键词字段：content_ltks（空格分词后的中文）
qs = [
    "这个招标文件 你根据企业资料库判断一下企业是否具有投标资格 然后提取风险点",
    "企业 是否 具有 投标 资格",
    "投标 资格 营业执照 企业资质",
]
for q in qs:
    body = {"size": 5,
            "query": {"bool": {"filter": [{"term": {"kb_id": KB}}],
                               "must": [{"match": {"content_ltks": {"query": q}}}]}},
            "sort": [{"_score": "desc"}],
            "_source": ["docnm_kwd"]}
    r = es(body)
    print(f"\n=== BM25 Q: {q[:40]}...  total={r['hits']['total']['value']}")
    for h in r["hits"]["hits"]:
        print(f"  bm25={h['_score']:.2f}  {h['_source'].get('docnm_kwd','')[:55]}")