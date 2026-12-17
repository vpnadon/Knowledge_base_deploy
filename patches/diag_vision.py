#!/usr/bin/env python3
"""验证视觉模型配置真的可用（不只写库，要实际调通）"""
import sys
sys.path.insert(0, "/ragflow")
from api.db.services.llm_service import LLMBundle
from api.db.services.user_service import TenantService
from common.constants import LLMType

TID = "6532396637373734663436643131663139353166643661613439626132346664"
t = TenantService.get_by_id(TID)
if isinstance(t, tuple):
    t = t[0]
print("tenant img2txt_id =", getattr(t, "img2txt_id", "?"))
print("tenant rerank_id  =", getattr(t, "rerank_id", "?"))

# picture.py 的实际调用路径
try:
    b = LLMBundle(TID, llm_type=LLMType.IMAGE2TEXT, lang="Chinese")
    print("[OK] LLMBundle(IMAGE2TEXT) -> model =", b.model_name)
except Exception as e:
    print("[FAIL] IMAGE2TEXT:", type(e).__name__, e)

try:
    b2 = LLMBundle(TID, llm_type=LLMType.RERANK, lang="Chinese")
    print("[OK] LLMBundle(RERANK)     -> model =", b2.model_name)
except Exception as e:
    print("[FAIL] RERANK:", type(e).__name__, e)

try:
    b3 = LLMBundle(TID, llm_type=LLMType.EMBEDDING, lang="Chinese")
    print("[OK] LLMBundle(EMBEDDING)  -> model =", b3.model_name)
except Exception as e:
    print("[FAIL] EMBEDDING:", type(e).__name__, e)