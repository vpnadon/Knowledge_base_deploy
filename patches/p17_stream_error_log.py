#!/usr/bin/env python3
"""P17: 给 chat_streamly 加详细错误日志，看清流式中断的真因

现象：首 chunk 0.0s 到达，但流式生成几秒后就断（completion 状态码 "-"）
chat_streamly 只捕获 openai.APIError，其他异常（如看门狗 close() 引发的
httpx RuntimeError）会被吞掉，看不到真因。

修复：捕获所有异常并打印完整堆栈，同时记录已生成的内容长度
"""

path = "/ragflow/rag/llm/chat_model.py"
src = open(path, encoding="utf-8").read()

old = '''    def chat_streamly(self, system, history, gen_conf: dict = {}, **kwargs):
        if system and history and history[0].get("role") != "system":
            history.insert(0, {"role": "system", "content": system})
        gen_conf = self._clean_conf(gen_conf)
        ans = ""
        total_tokens = 0
        try:
            for delta_ans, tol in self._chat_streamly(history, gen_conf, **kwargs):
                yield delta_ans
                total_tokens += tol
        except openai.APIError as e:
            yield ans + "\\n**ERROR**: " + str(e)

        yield total_tokens'''

new = '''    def chat_streamly(self, system, history, gen_conf: dict = {}, **kwargs):
        if system and history and history[0].get("role") != "system":
            history.insert(0, {"role": "system", "content": system})
        gen_conf = self._clean_conf(gen_conf)
        ans = ""
        total_tokens = 0
        try:
            for delta_ans, tol in self._chat_streamly(history, gen_conf, **kwargs):
                yield delta_ans
                total_tokens += tol
        except openai.APIError as e:
            logging.warning(f"[CHAT-STREAM-ERR] APIError after {len(ans)} chars: {type(e).__name__}: {str(e)[:300]}")
            logging.exception("chat_streamly APIError traceback:")
            yield ans + "\\n**ERROR**: " + str(e)
        except Exception as e:
            logging.warning(f"[CHAT-STREAM-ERR] {type(e).__name__} after {len(ans)} chars: {str(e)[:300]}")
            logging.exception("chat_streamly unexpected exception traceback:")
            yield ans + "\\n**ERROR**: " + str(e)

        yield total_tokens'''

assert old in src, "chat_streamly block not found"
src = src.replace(old, new, 1)
open(path, "w", encoding="utf-8").write(src)
print("OK: P17 stream error logging added")