# 补丁2d：mind_map_extractor.py _process_document 超时保护 + 超限减半重试
p = "/ragflow/graphrag/general/mind_map_extractor.py"
src = open(p, encoding="utf-8").read()
if "abandon_on_cancel" in src:
    print("P2d already-applied")
else:
    old = '''        async with chat_limiter:
            response = await trio.to_thread.run_sync(lambda: self._chat(text, [{"role": "user", "content": "Output:"}], {}))'''
    new = '''        async with chat_limiter:
            response = None
            _cur = text
            for _attempt in range(6):
                with trio.move_on_after(120) as cancel_scope:
                    try:
                        response = await trio.to_thread.run_sync(lambda _t=_cur: self._chat(_t, [{"role": "user", "content": "Output:"}], {}), abandon_on_cancel=True)
                        break
                    except Exception as _e:
                        if "exceeds the context" in str(_e) or "context length" in str(_e):
                            _newlen = len(_cur) // 2
                            if _newlen < 500:
                                logging.warning("[MINDMAP-DEBUG] context overflow, giving up after halving")
                                return ""
                            logging.warning(f"[MINDMAP-DEBUG] context overflow at tokens={num_tokens_from_string(_cur)}, halving to {_newlen} chars")
                            _cur = _cur[:_newlen]
                            continue
                        import traceback
                        logging.warning("[MINDMAP-DEBUG] _chat raised: " + repr(_e) + chr(10) + traceback.format_exc())
                        return ""
                if cancel_scope.cancelled_caught:
                    logging.warning("[MINDMAP-DEBUG] mind map request timed out after 120s, skipping this chunk")
                    return ""
            if response is None:
                return ""'''
    assert old in src, "P2d anchor not found"
    src = src.replace(old, new, 1)
    open(p, "w", encoding="utf-8").write(src)
    import ast
    ast.parse(src)
    print("P2d done")