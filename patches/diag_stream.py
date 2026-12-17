#!/usr/bin/env python3
"""诊断：模拟 RAGFlow 流式聊天，看是否挂起、卡在哪"""
import time, json, sys
from openai import OpenAI

BASE = "https://dashscope.aliyuncs.com/compatible-mode/v1"
KEY = open("/tmp/qk.txt").read().strip()

client = OpenAI(api_key=KEY, base_url=BASE, timeout=90)

# 模拟 RAGFlow 的真实请求：system + 检索上下文 + 用户问题
system = "你是一个智能助手，请总结知识库的内容来回答问题。"
user_q = "根据以下企业资料，判断企业是否具有投标资格：\n" + ("企业资质包括营业执照、3A诚信供应商认证、ISO9001质量管理体系认证。" * 20)

t0 = time.time()
print(f"[{t0:.1f}] 发起流式请求...")
try:
    resp = client.chat.completions.create(
        model="qwen4-35b-a3b",
        messages=[{"role": "system", "content": system},
                  {"role": "user", "content": user_q}],
        stream=True,
        max_tokens=2000)
    chunks = 0
    first_chunk = None
    has_reasoning = False
    for r in resp:
        chunks += 1
        if first_chunk is None:
            first_chunk = time.time() - t0
            print(f"[+{first_chunk:.1f}s] 首个 chunk 到达")
        d = r.choices[0].delta if r.choices else None
        if d and hasattr(d, "reasoning_content") and d.reasoning_content:
            has_reasoning = True
        if chunks <= 3 or chunks % 20 == 0:
            print(f"[+{time.time()-t0:.1f}s] chunk#{chunks}", flush=True)
    print(f"\n完成: {chunks} chunks, 首chunk {first_chunk:.1f}s, 总耗时 {time.time()-t0:.1f}s, 含reasoning={has_reasoning}")
except Exception as e:
    print(f"\n[FAIL +{time.time()-t0:.1f}s] {type(e).__name__}: {e}")
    sys.exit(1)