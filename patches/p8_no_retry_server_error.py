# 补丁8：禁止 chat 模型对 SERVER_ERROR 自动重试
# 根因：context length 500 错误被分类为 ERROR_SERVER，触发 5 次重试，
# 每次重试都在 trio.to_thread 线程内同步执行，trio 的 cancel 无法中断，
# 导致上传请求耗时极长，前端输入框卡死。
# 修复：从 _retryable_errors 中移除 ERROR_SERVER，只保留 RATE_LIMIT 可重试。

p = "/ragflow/rag/llm/chat_model.py"
src = open(p, encoding="utf-8").read()

changed = False

# 1. 从 _retryable_errors 中移除 ERROR_SERVER
old_retry = """    def _retryable_errors(self) -> set[str]:
        return {
            LLMErrorCode.ERROR_RATE_LIMIT,
            LLMErrorCode.ERROR_SERVER,
        }"""
new_retry = """    def _retryable_errors(self) -> set[str]:
        return {
            LLMErrorCode.ERROR_RATE_LIMIT,
        }"""

if old_retry in src:
    src = src.replace(old_retry, new_retry)
    changed = True
    print("P8a: ERROR_SERVER removed from retryable errors")
elif "ERROR_SERVER" not in src[src.find("_retryable_errors"):src.find("_retryable_errors")+300]:
    print("P8a: already patched (ERROR_SERVER not in retryable)")
else:
    print("P8a: pattern not found")

# 2. 在 _exceptions 中加日志，记录每次重试
old_exc = '''    def _exceptions(self, e, attempt) -> str | None:
        logging.exception("OpenAI chat_with_tools")'''
new_exc = '''    def _exceptions(self, e, attempt) -> str | None:
        logging.warning(f"[LLM-RETRY] attempt {attempt+1}/{self.max_retries+1}, error={type(e).__name__}: {str(e)[:200]}")
        logging.exception("OpenAI chat_with_tools")'''

if old_exc in src:
    src = src.replace(old_exc, new_exc)
    changed = True
    print("P8b: retry logging added")
elif "[LLM-RETRY]" in src:
    print("P8b: already patched")
else:
    print("P8b: pattern not found")

if changed:
    open(p, "w", encoding="utf-8").write(src)
    import ast
    ast.parse(src)
    print("P8 done")
else:
    print("P8 already-applied")