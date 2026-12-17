#!/usr/bin/env python3
"""直接验证 tenant_llm_service 的鉴权路径（picture.py 报错的那条路）"""
import sys
sys.path.insert(0, "/ragflow")
from api.db.services.tenant_llm_service import TenantLLMService
from common.constants import LLMType

TID = "6532396637373734663436643131663139353166643661613439626132346664"

for lt, label in [(LLMType.IMAGE2TEXT, "IMAGE2TEXT"), (LLMType.RERANK, "RERANK"), (LLMType.EMBEDDING, "EMBEDDING")]:
    try:
        cfg = TenantLLMService.get_llm_bundle(TID, lt.value) if hasattr(TenantLLMService, "get_llm_bundle") else None
        print(f"[OK?] {label}: {cfg}")
    except Exception as e:
        print(f"[{label}] {type(e).__name__}: {e}")

# 直接测 get_api_key（报错源头）
for mdl in ["qwen-vl-plus", "gte-rerank", "bge-m3@Ollama"]:
    try:
        r = TenantLLMService.get_api_key(TID, mdl)
        print(f"get_api_key({mdl}) ->", "FOUND" if r else "NONE")
    except Exception as e:
        print(f"get_api_key({mdl}) -> {type(e).__name__}: {e}")