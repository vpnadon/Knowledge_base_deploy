#!/usr/bin/env python3
"""诊断检索召回：模拟 RAGFlow 混合检索，看 KNN 得分分布和阈值过滤"""
import ollama, urllib.request, json, base64

KB = "934c1788f51011f1acb4ae28903bc84c"
IDX = "ragflow_e29f7774f46d11f1951fd6aa49ba24fd"
c = ollama.Client(host="http://host.docker.internal:11434")

def es_search(body):
    req = urllib.request.Request(
        f"http://es01:9200/{IDX}/_search",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": "Basic " + base64.b64encode(b"elastic:infini_rag_flow").decode()},
        method="POST")
    try:
        return json.load(urllib.request.urlopen(req))
    except urllib.error.HTTPError as e:
        print("ES ERROR:", e.read().decode()[:600])
        raise

queries = ["这个企业是否具有投标资格", "企业资质 营业执照", "【目标企业】", "投标人资格证明"]

for q in queries:
    qv = c.embeddings(prompt=q, model="bge-m3")["embedding"]
    body = {
        "size": 6,
        "knn": {"field": "q_1024_vec", "query_vector": qv,
                "k": 6, "num_candidates": 60,
                "filter": {"term": {"kb_id": KB}}},
        "_source": ["docnm_kwd"]
    }
    r = es_search(body)
    print(f"\n=== Q: {q}")
    for h in r["hits"]["hits"]:
        print(f"  score={h['_score']:.4f}  {h['_source'].get('docnm_kwd','')[:55]}")