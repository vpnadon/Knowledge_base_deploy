# 补丁7：让 doc_upload_and_parse 对思维导图和 embedding 错误完全容错
# 确保上传附件永远不会卡死输入框
p = "/ragflow/api/db/services/document_service.py"
src = open(p, encoding="utf-8").read()

changed = False

# 1. 思维导图调用：确保任何异常都被捕获，不影响后续 embedding
# 当前代码已有 try/except，但我们要确保 logging 格式正确
old_mm_block = '''            except Exception as _mm_e:
                logging.error(f"[UPLOAD-DEBUG] mindmap error type={type(_mm_e).__name__}: {_mm_e}")
                import traceback as _tb2
                logging.error(f"[UPLOAD-DEBUG] mindmap traceback: {_tb2.format_exc()}")'''

# 如果已经是 p6 的版本，保持不变
if old_mm_block in src:
    print("P7a: mindmap error handling already in place (from p6)")
elif 'except Exception:\n                logging.exception("Mind map generation error")' in src:
    # 原始版本，替换它
    old_raw = '            except Exception:\n                logging.exception("Mind map generation error")'
    new_mm = '''            except Exception as _mm_e:
                logging.error(f"[UPLOAD-DEBUG] mindmap FAILED: {type(_mm_e).__name__}: {_mm_e}")
                import traceback as _tb_mm
                logging.error(f"[UPLOAD-DEBUG] mindmap trace: {_tb_mm.format_exc()}")'''
    src = src.replace(old_raw, new_mm)
    changed = True
    print("P7a: mindmap error handling upgraded")
else:
    print("P7a: mindmap pattern not found (may already be patched differently)")

# 2. embedding 调用：加 try/except 保护（如果 p6 没加的话）
if "[UPLOAD-DEBUG] embedding FAILED" not in src:
    old_emb = '        vectors = embedding(doc_id, [c["content_with_weight"] for c in cks])'
    new_emb = '''        try:
            vectors = embedding(doc_id, [c["content_with_weight"] for c in cks])
        except Exception as _emb_e:
            logging.error(f"[UPLOAD-DEBUG] embedding FAILED for doc {doc_id}: {_emb_e}")
            import traceback as _tb_emb
            logging.error(f"[UPLOAD-DEBUG] embedding trace: {_tb_emb.format_exc()}")
            # 不 raise，跳过 embedding 失败的文档，继续处理其他文档
            continue'''
    if old_emb in src:
        src = src.replace(old_emb, new_emb)
        changed = True
        print("P7b: embedding error protection added (skip on failure)")
    else:
        print("P7b: embedding pattern not found")
else:
    print("P7b: embedding already has error logging")

# 3. 在 API 层 upload_and_parse 路由加 try/except（防止 500 错误导致前端卡死）
api_path = "/ragflow/api/apps/document_app.py"
api_src = open(api_path, encoding="utf-8").read()

if "try:" not in api_src[api_src.find("async def upload_and_parse"):api_src.find("async def upload_and_parse")+500]:
    # 找 upload_and_parse 函数体
    func_marker = '    doc_ids = doc_upload_and_parse(form.get("conversation_id"), file_objs, current_user.id)\n    return get_json_result(data=doc_ids)'
    if func_marker in api_src:
        safe_version = '''    try:
        doc_ids = doc_upload_and_parse(form.get("conversation_id"), file_objs, current_user.id)
        return get_json_result(data=doc_ids)
    except Exception as _upload_e:
        logging.error(f"[UPLOAD-DEBUG] upload_and_parse FAILED: {_upload_e}")
        import traceback as _tb_up
        logging.error(f"[UPLOAD-DEBUG] upload trace: {_tb_up.format_exc()}")
        return get_json_result(data=False, message=f"Upload processing error: {str(_upload_e)[:200]}", code=RetCode.SERVER_ERROR)'''
        api_src = api_src.replace(func_marker, safe_version)
        open(api_path, "w", encoding="utf-8").write(api_src)
        import ast
        ast.parse(api_src)
        changed = True
        print("P7c: API layer error protection added")
    else:
        print("P7c: API pattern not found")
else:
    print("P7c: API already has try/except")

if changed:
    open(p, "w", encoding="utf-8").write(src)
    import ast
    ast.parse(src)
    print("P7 done - all syntax checks passed")
else:
    print("P7 already-applied")