# 补丁6：给 doc_upload_and_parse 加详细错误日志，定位上传卡死根因
p = "/ragflow/api/db/services/document_service.py"
src = open(p, encoding="utf-8").read()

changed = False

# 1. embedding 调用加 try/except（如果还没有）
if "[UPLOAD-DEBUG] embedding" not in src:
    old_emb = '        vectors = embedding(doc_id, [c["content_with_weight"] for c in cks])'
    new_emb = """        try:
            vectors = embedding(doc_id, [c["content_with_weight"] for c in cks])
        except Exception as _emb_e:
            logging.error(f"[UPLOAD-DEBUG] embedding FAILED for doc {doc_id}: {_emb_e}")
            import traceback as _tb
            logging.error(f"[UPLOAD-DEBUG] embedding traceback: {_tb.format_exc()}")
            raise"""
    if old_emb in src:
        src = src.replace(old_emb, new_emb)
        changed = True
        print("P6a: embedding try/except added")
    else:
        print("P6a: embedding pattern not found")
else:
    print("P6a: already patched")

# 2. mindmap 错误处理加详细日志
if "[UPLOAD-DEBUG] mindmap" not in src:
    old_mm = '            except Exception:\n                logging.exception("Mind map generation error")'
    new_mm = """            except Exception as _mm_e:
                logging.error(f"[UPLOAD-DEBUG] mindmap error type={type(_mm_e).__name__}: {_mm_e}")
                import traceback as _tb2
                logging.error(f"[UPLOAD-DEBUG] mindmap traceback: {_tb2.format_exc()}")"""
    if old_mm in src:
        src = src.replace(old_mm, new_mm)
        changed = True
        print("P6b: mindmap error logging added")
    else:
        # 尝试用正则
        import re
        pattern = r'except Exception:\s*\n\s*logging\.exception\("Mind map generation error"\)'
        m = re.search(pattern, src)
        if m:
            src = src[:m.start()] + new_mm + src[m.end():]
            changed = True
            print("P6b: mindmap error logging added (regex)")
        else:
            print("P6b: mindmap pattern not found")
else:
    print("P6b: already patched")

# 3. 在整个 doc_upload_and_parse 外层加总超时保护
if "[UPLOAD-DEBUG] doc_upload total" not in src:
    # 找函数开头
    func_start = src.find("def doc_upload_and_parse(conversation_id, file_objs, user_id):")
    if func_start >= 0:
        # 在函数体第一行加日志
        line_end = src.find("\n", func_start)
        insert_pos = line_end + 1
        indent = "    "
        debug_line = f'{indent}import time as _time; _t0 = _time.time(); logging.info("[UPLOAD-DEBUG] doc_upload_and_parse started")\n'
        # 在 return 前加结束日志 - 找最后的 return
        ret_idx = src.find("\n    return [d[\"id\"] for d, _ in files]", func_start)
        if ret_idx >= 0:
            end_log = f'{indent}logging.info(f"[UPLOAD-DEBUG] doc_upload_and_parse completed in {{{{_time.time() - _t0:.1f}}}}s")\n'
            src = src[:ret_idx] + end_log + src[ret_idx:]
        src = src[:insert_pos] + debug_line + src[insert_pos:]
        changed = True
        print("P6c: total timing added")
    else:
        print("P6c: function start not found")
else:
    print("P6c: already patched")

if changed:
    open(p, "w", encoding="utf-8").write(src)
    import ast
    ast.parse(src)
    print("P6 done")
else:
    print("P6 already-applied")