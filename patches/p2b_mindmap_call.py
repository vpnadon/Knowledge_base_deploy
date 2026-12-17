# 补丁2b：mind_map_extractor.py __call__ 单段超长截断
p = "/ragflow/graphrag/general/mind_map_extractor.py"
src = open(p, encoding="utf-8").read()
old = """            for i in range(len(sections)):
                section_cnt = num_tokens_from_string(sections[i])
                if cnt + section_cnt >= token_count and texts:"""
new = """            for i in range(len(sections)):
                section_cnt = num_tokens_from_string(sections[i])
                if section_cnt > token_count:
                    # single section exceeds model context: truncate it, then flush current batch
                    if texts:
                        nursery.start_soon(self._process_document, "".join(texts), prompt_variables, res)
                        texts = []
                        cnt = 0
                    nursery.start_soon(self._process_document, truncate(sections[i], int(token_count)), prompt_variables, res)
                    continue
                if cnt + section_cnt >= token_count and texts:"""
if "truncate(sections[i], int(token_count))" in src:
    print("P2b already-applied")
else:
    assert old in src, "P2b anchor not found"
    src = src.replace(old, new, 1)
    open(p, "w", encoding="utf-8").write(src)
    import ast
    ast.parse(src)
    print("P2b done")