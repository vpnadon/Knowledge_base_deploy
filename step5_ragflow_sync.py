# -*- coding: utf-8 -*-
"""
step5_ragflow_sync.py — 元数据批量注入 + 文档清单同步

用法:
    python step5_ragflow_sync.py inject-meta          # 给库内文档注入 state / version_date / domain 元数据
    python step5_ragflow_sync.py inject-meta --dry-run # 只打印将要注入的内容，不实际写入
    python step5_ragflow_sync.py status               # 查看解析进度
    python step5_ragflow_sync.py failed               # 列出解析失败的文档
    python step5_ragflow_sync.py sync-delete          # 对比语料目录，列出语料中已删除但库内仍存在的文档（仅报告，不删除）

说明:
    - 元数据来源: D:\\RAG\\manifest.jsonl（936 条，按 corpus_path 匹配库内文档）
    - 注入字段: state(现行/历史), version_date(YYYYMMDD), domain(业务域名)
    - 值类型约束(RAGFlow 源码 task_executor.dict_update): 仅接受 str 或 list[str]
    - 检索时配合"元数据过滤 manual: state = 现行"即可排除历史文档
"""
import json
import os
import sys
import time
import urllib.request
import urllib.parse
from collections import Counter

BASE = "http://localhost:9380/api/v1"
KEY = "YOUR_RAGFLOW_API_KEY"
DS = "c5945f70f47011f1951fd6aa49ba24fd"          # 企业知识库
MANIFEST = r"D:\RAG\manifest.jsonl"
CORPUS_ROOT = r"D:\RAG\corpus"

# 重试参数
RETRY = 3
RETRY_WAIT = 5


def api(path, method="GET", body=None, params=None):
    url = BASE + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", "Bearer " + KEY)
    if data:
        req.add_header("Content-Type", "application/json")
    last_err = None
    for i in range(RETRY):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)
        except Exception as e:
            last_err = e
            if i < RETRY - 1:
                time.sleep(RETRY_WAIT * (i + 1))
    raise last_err


def list_all_docs():
    """分页拉取库内全部文档，返回 {规范化key: doc_dict}
    key = corpus_path（D:/RAG/corpus/01_xxx/file.ext），兼容两种 name 格式：
      - 批量上传脚本上传的: "D:/RAG/corpus/..."（完整路径）
      - Web UI 上传的:      "05_FA_xxx.docx"（裸文件名，回退到语料目录查找）
    """
    docs = {}
    page = 1
    while True:
        d = api("/datasets/%s/documents" % DS, params={"page": page, "page_size": 100})
        dd = d["data"]
        items = dd["docs"] if isinstance(dd, dict) else dd
        if not items:
            break
        for doc in items:
            docs[_doc_key(doc["name"])] = doc
        total = dd["total"] if isinstance(dd, dict) else len(docs)
        if page * 100 >= total:
            break
        page += 1
    return docs


_corpus_index = None  # {basename: [corpus_path,...]} 惰性构建


def _corpus_basename_index():
    global _corpus_index
    if _corpus_index is None:
        _corpus_index = {}
        for root, _, files in os.walk(CORPUS_ROOT):
            for fn in files:
                p = os.path.join(root, fn).replace("\\", "/")
                _corpus_index.setdefault(fn, []).append(p)
    return _corpus_index


def _doc_key(name):
    """把库内文档 name 规范化为 corpus_path 形式的 key"""
    n = name.replace("\\", "/")
    if n.startswith("D:/RAG/corpus/"):
        return n
    # 裸文件名：回退到语料目录按 basename 查找
    idx = _corpus_basename_index()
    base = n.rsplit("/", 1)[-1]
    hits = idx.get(base)
    if hits and len(hits) == 1:
        return hits[0]
    if hits:
        # 重名：取第一个并在上层提示
        return hits[0]
    return n  # 找不到就保留原名（会在 unmatched 中暴露）


def load_manifest():
    """读 manifest，返回 {corpus_path(规范化): record}"""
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
    return recs


def cmd_status():
    docs = list_all_docs()
    run = Counter(d["run"] for d in docs.values())
    prog_sum = sum(d.get("progress", 0) for d in docs.values())
    n = len(docs) or 1
    print("库内文档总数:", len(docs))
    print("解析状态分布:", dict(run))
    print("平均解析进度: %.1f%%" % (prog_sum / n * 100))
    # 进度最慢的 5 个
    slow = sorted(docs.values(), key=lambda d: d.get("progress", 0))[:5]
    print("\n进度最慢的 5 个:")
    for d in slow:
        print("  %.1f%% [%s] %s" % (d.get("progress", 0) * 100, d["run"], os.path.basename(d["name"])))


def cmd_failed():
    docs = list_all_docs()
    failed = [d for d in docs.values() if d["run"] in ("FAIL", "FAILED")]
    print("解析失败文档数:", len(failed))
    for d in failed:
        print("  -", d["name"], "|", d.get("progress"))
    if failed:
        out = r"D:\RAG\reports\parse_failed.txt"
        with open(out, "w", encoding="utf-8") as f:
            for d in failed:
                f.write(d["name"] + "\n")
        print("\n清单已写入:", out)


def cmd_sync_delete():
    """对比语料目录与库内文档，报告差异（只读，不删除）"""
    docs = list_all_docs()
    in_corpus = set()
    for root, _, files in os.walk(CORPUS_ROOT):
        for fn in files:
            p = os.path.join(root, fn).replace("\\", "/")
            in_corpus.add(p)
    in_kb = set(docs.keys())  # 已规范化为 corpus_path
    only_kb = in_kb - in_corpus   # 库里有、语料没有 → 候选删除
    only_corpus = in_corpus - in_kb  # 语料有、库里没有 → 候选补传
    print("语料文件数:", len(in_corpus), "| 库内文档数:", len(in_kb))
    print("\n语料已删除但库内仍存在 (%d):" % len(only_kb))
    for p in sorted(only_kb):
        print("  -", p)
    print("\n语料新增但库内缺失 (%d):" % len(only_corpus))
    for p in sorted(only_corpus):
        print("  +", p)
    if only_kb or only_corpus:
        print("\n（本命令只报告，不执行删除/补传。删除请到 Web UI 操作或另行确认。）")


def cmd_inject_meta(dry_run=False):
    docs = list_all_docs()
    recs = load_manifest()
    print("库内文档:", len(docs), "| manifest 记录:", len(recs))

    # 建立 corpus_path -> doc 映射（库内 name 就是上传时的路径）
    matched, unmatched = {}, []
    for name, doc in docs.items():
        key = name.replace("\\", "/")
        if key in recs:
            matched[key] = doc
        else:
            unmatched.append(name)

    print("manifest 匹配成功:", len(matched), "| 未匹配:", len(unmatched))
    for n in unmatched[:20]:
        print("  ! 未匹配:", n)
    if len(unmatched) > 20:
        print("  ... 其余 %d 个省略" % (len(unmatched) - 20))

    ok, fail, skip = 0, 0, 0
    for i, (key, doc) in enumerate(sorted(matched.items()), 1):
        rec = recs[key]
        meta = {
            "state": str(rec.get("state", "现行")),
            "version_date": str(rec.get("version_date", "")),
            "domain": str(rec.get("domain_name", "")),
        }
        meta = {k: v for k, v in meta.items() if v}  # 去掉空值
        if dry_run:
            if i <= 5:
                print("[dry-run] %s -> %s" % (os.path.basename(key), meta))
            continue
        try:
            r = api("/datasets/%s/documents/%s" % (DS, doc["id"]),
                    method="PUT", body={"meta_fields": meta})
            if r.get("code") == 0:
                ok += 1
            else:
                fail += 1
                print("  x 失败: %s | %s" % (os.path.basename(key), r.get("message")))
        except Exception as e:
            fail += 1
            print("  x 异常: %s | %s" % (os.path.basename(key), e))
        if i % 50 == 0:
            print("进度: %d/%d (成功 %d, 失败 %d)" % (i, len(matched), ok, fail))

    if dry_run:
        print("\n[dry-run] 完毕，未实际写入。去掉 --dry-run 执行真实注入。")
        return

    print("\n注入完成: 成功 %d / 失败 %d / 共 %d" % (ok, fail, len(matched)))
    if fail:
        print("有失败项，请检查上方日志后重跑（脚本幂等，重复注入无副作用）。")

    # 抽查 3 个验证
    print("\n抽查验证:")
    check = sorted(matched.items())[:3]
    docs2 = list_all_docs()
    for key, doc in check:
        mf = docs2.get(key, {}).get("meta_fields", {})
        print("  %s -> %s" % (os.path.basename(key), mf))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    cmd = sys.argv[1]
    if cmd == "status":
        cmd_status()
    elif cmd == "failed":
        cmd_failed()
    elif cmd == "sync-delete":
        cmd_sync_delete()
    elif cmd == "inject-meta":
        cmd_inject_meta(dry_run="--dry-run" in sys.argv)
    else:
        print("未知命令:", cmd)
        print(__doc__)


if __name__ == "__main__":
    main()