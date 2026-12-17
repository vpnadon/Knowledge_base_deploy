#!/usr/bin/env python3
"""用 150KB 大 prompt 实测流式请求，复现 11:42 的挂死"""
import time, json, sys
from openai import OpenAI

BASE = "https://dashscope.aliyuncs.com/compatible-mode/v1"
KEY = open("/tmp/qk.txt").read().strip()
client = OpenAI(api_key=KEY, base_url=BASE, timeout=120)

# 构造 ~150KB 的 system prompt（模拟检索注入的知识库内容）
block = "ID: 0\n├── Title: 01_ZS_【目标企业】_ISO9001质量管理体系认证证书_20230719_现行_内部.pdf\n├── state: 现行\n├── Content:\n\n【目标企业全称】质量管理体系认证证书，注册号XXXXXXXXX，认证范围：计算机应用软件开发、计算机软硬件运维服务。证书有效期至2026年07月18日。注：在证书有效期内，获证组织须定期接受年度监督审核，保持认证资格。\n\n------\n\n"
system = "你是一个智能助手，请总结知识库的内容来回答问题。\n以下是知识库：\n" + block * 400 + "\n以上是知识库。"
print(f"system prompt 大小: {len(system.encode('utf-8'))/1024:.1f} KB")

user_q = "根据以上企业资料，判断企业是否具有投标资格，并提取风险点。"

t0 = time.time()
print(f"[{t0:.1f}] 发起大 prompt 流式请求...")
try:
    resp = client.chat.completions.create(
        model="qwen4-35b-a3b",
        messages=[{"role": "system", "content": system},
                  {"role": "user", "content": user_q}],
        stream=True, max_tokens=4000)
    chunks = 0
    first = None
    for r in resp:
        chunks += 1
        if first is None:
            first = time.time() - t0
            print(f"[+{first:.1f}s] 首 chunk")
        if chunks % 50 == 0:
            print(f"[+{time.time()-t0:.1f}s] chunk#{chunks}", flush=True)
    print(f"\n完成: {chunks} chunks, 首chunk {first:.1f}s, 总耗时 {time.time()-t0:.1f}s")
except Exception as e:
    print(f"\n[FAIL +{time.time()-t0:.1f}s] {type(e).__name__}: {str(e)[:200]}")
    sys.exit(1)