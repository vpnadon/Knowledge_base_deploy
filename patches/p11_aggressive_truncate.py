#!/usr/bin/env python3
"""P11: 大幅降低 OllamaEmbed 截断阈值 + 超限自动降级重试
1. truncate 从 2048 降到 1024（tiktoken token，对 bge-m3 更安全）
2. embeddings 调用失败时，自动把文本减半重试（最多3次），彻底兜底
"""
src = open("/ragflow/rag/llm/embedding_model.py", encoding="utf-8").read()

old = '''    def encode(self, texts: list):
        arr = []
        tks_num = 0
        for txt in texts:
            # remove special tokens if they exist base on regex in one request
            for token in OllamaEmbed._special_tokens:
                txt = txt.replace(token, "")
            # bge-m3 on Ollama rejects inputs over ~3000 tokens for dense CJK content;
            # truncate by token count to avoid "input length exceeds the context length"
            txt = truncate(txt, 2048)
            res = self.client.embeddings(prompt=txt, model=self.model_name, options={"use_mmap": True}, keep_alive=self.keep_alive)
            try:
                arr.append(res["embedding"])
            except Exception as _e:
                log_exception(_e, res)
            tks_num += 128
        return np.array(arr), tks_num'''

new = '''    def encode(self, texts: list):
        arr = []
        tks_num = 0
        for txt in texts:
            # remove special tokens if they exist base on regex in one request
            for token in OllamaEmbed._special_tokens:
                txt = txt.replace(token, "")
            # bge-m3 on Ollama rejects dense CJK input well below tiktoken limits;
            # truncate aggressively then retry with halving on failure
            txt = truncate(txt, 1024)
            emb = None
            for attempt, cand in enumerate([txt, truncate(txt, 512), truncate(txt, 256)]):
                try:
                    res = self.client.embeddings(prompt=cand, model=self.model_name, options={"use_mmap": True}, keep_alive=self.keep_alive)
                    emb = res["embedding"]
                    break
                except Exception as _e:
                    print(f"[OLLAMA-EMBED] attempt {attempt} failed ({_e}), halving...", flush=True)
            if emb is None:
                raise RuntimeError(f"OllamaEmbed: all attempts failed for a {len(txt)}-char text")
            arr.append(emb)
            tks_num += 128
        return np.array(arr), tks_num'''

assert old in src, "encode block not found"
src = src.replace(old, new, 1)
open("/ragflow/rag/llm/embedding_model.py", "w", encoding="utf-8").write(src)
print("OK: OllamaEmbed truncate=1024 + halving retry")