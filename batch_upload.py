"""RAGFlow 批量上传 + 触发解析。
用法: python batch_upload.py <manifest_txt> <dataset_id> [--parse]
manifest_txt: 每行一个文件绝对路径
"""
import sys, os, time, json, urllib.request, urllib.error, mimetypes

BASE = "http://localhost:9380/api/v1"
KEY = "YOUR_RAGFLOW_API_KEY"


def multipart_upload(dataset_id, file_path):
    """上传单个文件到 dataset，返回 (ok, resp_dict)"""
    boundary = "----RagFlowBatchBoundary7e2f1a"
    fname = os.path.basename(file_path)
    ctype = mimetypes.guess_type(fname)[0] or "application/octet-stream"
    with open(file_path, "rb") as f:
        data = f.read()
    body = b""
    body += f"--{boundary}\r\n".encode()
    body += f'Content-Disposition: form-data; name="file"; filename="{fname}"\r\n'.encode("utf-8")
    body += f"Content-Type: {ctype}\r\n\r\n".encode()
    body += data
    body += f"\r\n--{boundary}--\r\n".encode()

    req = urllib.request.Request(
        f"{BASE}/datasets/{dataset_id}/documents",
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {KEY}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return True, json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return False, {"http": e.code, "body": e.read().decode()[:300]}
    except Exception as e:
        return False, {"err": str(e)[:300]}


def parse_documents(dataset_id, doc_ids):
    """触发解析"""
    payload = json.dumps({"document_ids": doc_ids}).encode()
    req = urllib.request.Request(
        f"{BASE}/datasets/{dataset_id}/chunks",
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {KEY}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return True, json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return False, {"http": e.code, "body": e.read().decode()[:300]}
    except Exception as e:
        return False, {"err": str(e)[:300]}


def main():
    manifest = sys.argv[1]
    dataset_id = sys.argv[2]
    do_parse = "--parse" in sys.argv

    files = [l.strip() for l in open(manifest, encoding="utf-8") if l.strip()]
    files = [f for f in files if os.path.isfile(f)]
    print(f"待上传: {len(files)} 个文件 | dataset={dataset_id} | parse={do_parse}")

    ok, fail = 0, 0
    doc_ids = []
    t0 = time.time()
    for i, fp in enumerate(files, 1):
        success, resp = multipart_upload(dataset_id, fp)
        if success:
            ok += 1
            # 收集 doc id 用于后续解析
            data = resp.get("data", [])
            if isinstance(data, list):
                for d in data:
                    if isinstance(d, dict) and d.get("id"):
                        doc_ids.append(d["id"])
            elif isinstance(data, dict) and data.get("id"):
                doc_ids.append(data["id"])
        else:
            fail += 1
            print(f"  [FAIL] {os.path.basename(fp)}: {resp}")
        if i % 50 == 0:
            elapsed = time.time() - t0
            print(f"  进度 {i}/{len(files)} | 成功 {ok} 失败 {fail} | {elapsed:.0f}s")

    elapsed = time.time() - t0
    print(f"\n上传完成: 成功 {ok} / 失败 {fail} / 共 {len(files)} | 耗时 {elapsed:.0f}s")

    if do_parse and doc_ids:
        print(f"触发解析: {len(doc_ids)} 个文档...")
        # 分批触发（避免单次请求过大）
        batch = 50
        for i in range(0, len(doc_ids), batch):
            chunk = doc_ids[i:i + batch]
            success, resp = parse_documents(dataset_id, chunk)
            print(f"  解析批次 {i//batch+1}: {'OK' if success else 'FAIL ' + str(resp)}")
            time.sleep(1)
        print("解析已触发")
    elif do_parse:
        print("警告: 没有收集到 doc_id，无法触发解析")


if __name__ == "__main__":
    main()