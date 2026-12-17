# -*- coding: utf-8 -*-
# 创建敏感资料库，批量上传敏感件，触发解析，注入元数据
import json
import os
import time
import urllib.request

BASE = "http://localhost:9380/api/v1"
KEY = "YOUR_RAGFLOW_API_KEY"
CORPUS = r"D:\RAG\corpus"
MANIFEST = r"D:\RAG\manifest.jsonl"
LIST_FILE = r"D:\RAG\reports\upload_sensitive.txt"

# 敏感库不接外部 LLM 问答，解析配置从简：DeepDOC 版面识别，关闭 graphrag/raptor 省 CPU
KB_BODY = {
    "name": "敏感资料库",
    "chunk_method": "naive",
    "parser_config": {
        "chunk_token_num": 512,
        "delimiter": "\n",
        "layout_recognize": "DeepDOC",
        "html4excel": False,
        "auto_keywords": 0,
        "auto_questions": 0,
        "topn_tags": 3,
        "graphrag": {"use_graphrag": False},
        "raptor": {"use_raptor": False},
    },
    "embedding_model": "bge-m3@Ollama",
}


def api(path, method="GET", body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Authorization", "Bearer " + KEY)
    if data:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def multipart_upload(dataset_id, file_path):
    boundary = "----RagFlowBoundary7e2a"
    fname = file_path.split("\\")[-1]
    with open(file_path, "rb") as f:
        content = f.read()
    head = '--%s\r\nContent-Type: application/octet-stream\r\nContent-Disposition: form-data; name="file"; filename="%s"\r\n\r\n' % (boundary, fname)
    tail = '\r\n--%s--\r\n' % boundary
    body = head.encode("utf-8") + content + tail.encode("utf-8")
    req = urllib.request.Request(
        BASE + "/datasets/%s/documents" % dataset_id,
        data=body, method="POST",
        headers={"Authorization": "Bearer " + KEY, "Content-Type": "multipart/form-data; boundary=%s" % boundary},
    )
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.load(r)


def main():
    # 1) 创建知识库
    resp = api("/datasets", method="POST", body=KB_BODY)
    if resp.get("code") != 0:
        print("创建失败:", resp)
        return
    ds_id = resp["data"]["id"]
    print("敏感资料库创建成功, id =", ds_id)

    # 2) 读清单（相对路径），转绝对路径
    with open(LIST_FILE, encoding="utf-8") as f:
        rels = [l.strip() for l in f if l.strip()]
    paths = [os.path.join(CORPUS, r.replace("/", "\\")) for r in rels]
    print("待上传:", len(paths))

    # 3) 批量上传
    doc_ids = []
    fail = []
    t0 = time.time()
    for i, p in enumerate(paths, 1):
        try:
            r = multipart_upload(ds_id, p)
            if r.get("code") == 0 and r.get("data"):
                doc_ids.append(r["data"][0]["id"])
            else:
                fail.append((p, r.get("message")))
        except Exception as e:
            fail.append((p, str(e)))
        if i % 20 == 0:
            print("上传进度: %d/%d" % (i, len(paths)))
    print("上传完成: 成功 %d / 失败 %d | 耗时 %.0fs" % (len(doc_ids), len(fail), time.time() - t0))
    for p, msg in fail:
        print("  x 失败:", os.path.basename(p), "|", msg)

    # 4) 触发解析（50/批）
    print("触发解析...")
    for i in range(0, len(doc_ids), 50):
        batch = doc_ids[i:i + 50]
        r = api("/datasets/%s/chunks" % ds_id, method="POST", body={"document_ids": batch})
        print("  批次 %d-%d: %s" % (i + 1, i + len(batch), "OK" if r.get("code") == 0 else r))

    # 5) 注入元数据（state/version_date/domain/level）
    recs = {}
    with open(MANIFEST, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            p = rec.get("corpus_path", "")
            if p:
                recs[p.replace("\\", "/")] = rec

    docs = []
    page = 1
    while True:
        dd = api("/datasets/%s/documents?page=%d&page_size=100" % (ds_id, page))["data"]
        items = dd["docs"] if isinstance(dd, dict) else dd
        if not items:
            break
        docs.extend(items)
        if page * 100 >= dd["total"]:
            break
        page += 1
    print("库内文档:", len(docs))

    by_base = {}
    for d in docs:
        base = d["name"].replace("\\", "/").rsplit("/", 1)[-1]
        by_base[base] = d

    ok = 0
    for rel in rels:
        base = rel.replace("/", "\\").rsplit("\\", 1)[-1]
        doc = by_base.get(base)
        if not doc:
            continue
        abs_key = (CORPUS + "\\" + rel.replace("/", "\\")).replace("\\", "/")
        rec = recs.get(abs_key)
        if not rec:
            continue
        meta = {"state": str(rec.get("state", "敏感")), "domain": str(rec.get("domain_name", ""))}
        if rec.get("level"):
            meta["level"] = str(rec["level"])
        if rec.get("version_date"):
            meta["version_date"] = str(rec["version_date"])
        r = api("/datasets/%s/documents/%s" % (ds_id, doc["id"]), method="PUT", body={"meta_fields": meta})
        if r.get("code") == 0:
            ok += 1
    print("元数据注入: 成功 %d / %d" % (ok, len(rels)))
    print("敏感资料库就绪: id =", ds_id)


if __name__ == "__main__":
    main()