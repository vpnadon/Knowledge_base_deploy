# 补丁3：embedding_model.py OllamaEmbed.encode 加按 token 截断（关键修复）
# bge-m3 对中文密集内容真实上限约 3000 token，截断到 2048 留安全余量
p = "/ragflow/rag/llm/embedding_model.py"
src = open(p, encoding="utf-8").read()
if "truncate(txt, 2048)" in src:
    print("P3 already-applied")
else:
    old = '''        arr = []
        tks_num = 0
        for txt in texts:
            # remove special tokens if they exist base on regex in one request
            for token in OllamaEmbed._special_tokens:
                txt = txt.replace(token, "")
            res = self.client.embeddings(prompt=txt, model=self.model_name, options={"use_mmap": True}, keep_alive=self.keep_alive)'''
    new = '''        arr = []
        tks_num = 0
        for txt in texts:
            # remove special tokens if they exist base on regex in one request
            for token in OllamaEmbed._special_tokens:
                txt = txt.replace(token, "")
            # bge-m3 on Ollama rejects inputs over ~3000 tokens for dense CJK content;
            # truncate by token count to avoid "input length exceeds the context length"
            txt = truncate(txt, 2048)
            res = self.client.embeddings(prompt=txt, model=self.model_name, options={"use_mmap": True}, keep_alive=self.keep_alive)'''
    assert old in src, "P3 anchor not found"
    src = src.replace(old, new, 1)
    open(p, "w", encoding="utf-8").write(src)
    import ast
    ast.parse(src)
    print("P3 done")