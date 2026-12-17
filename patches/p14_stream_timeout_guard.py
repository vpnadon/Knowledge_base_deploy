#!/usr/bin/env python3
"""P14: 给流式聊天加总时长保护，防止单个卡死请求拖垮整个服务

根因：
- RAGFlow 单进程，chat() 同步生成器跑在事件循环里
- chat_streamly 的 httpx timeout=600s 是"每 chunk read timeout"，
  模型持续出 chunk 就永不超时 → 一个挂死请求阻塞所有后续请求
- 实测：11:42 一个 completion 挂死 60s 后，服务 1h50m 零响应

修复：
1. dialog_service.py chat() 流式循环加 CHAT_STREAM_MAX_SECONDS 总时长保护
   （默认 180s，可环境变量覆盖），超时中断并 yield 错误提示
2. chat_solo() 同样加保护
3. 降低默认 LM_TIMEOUT_SECONDS 600→180（ragflow_server.py）
"""
import re

# ============ 1. dialog_service.py: chat() 主流程流式循环加超时 ============
path = "/ragflow/api/db/services/dialog_service.py"
src = open(path, encoding="utf-8").read()

# 在文件头部 import 区加 time（确认已有）
if "import time" not in src:
    src = src.replace("import json\n", "import json\nimport time\n", 1)

# chat() 主流程的流式循环（带 thought 的那个）
old_main = '''    if stream:
        last_ans = ""
        answer = ""
        for ans in chat_mdl.chat_streamly(prompt + prompt4citation, msg[1:], gen_conf):
            if thought:
                ans = re.sub(r"^.*</think>", "", ans, flags=re.DOTALL)
            answer = ans
            delta_ans = ans[len(last_ans):]
            if num_tokens_from_string(delta_ans) < 16:
                continue
            last_ans = answer
            yield {"answer": thought + answer, "reference": {}, "audio_binary": tts(tts_mdl, delta_ans)}
        delta_ans = answer[len(last_ans):]
        if delta_ans:
            yield {"answer": thought + answer, "reference": {}, "audio_binary": tts(tts_mdl, delta_ans)}'''

new_main = '''    if stream:
        import os as _os
        _stream_max = int(_os.environ.get("CHAT_STREAM_MAX_SECONDS", 180))
        _stream_start = time.time()
        last_ans = ""
        answer = ""
        _timed_out = False
        for ans in chat_mdl.chat_streamly(prompt + prompt4citation, msg[1:], gen_conf):
            if time.time() - _stream_start > _stream_max:
                _timed_out = True
                logging.warning(f"[CHAT-STREAM] exceeded {_stream_max}s, aborting stream")
                break
            if thought:
                ans = re.sub(r"^.*</think>", "", ans, flags=re.DOTALL)
            answer = ans
            delta_ans = ans[len(last_ans):]
            if num_tokens_from_string(delta_ans) < 16:
                continue
            last_ans = answer
            yield {"answer": thought + answer, "reference": {}, "audio_binary": tts(tts_mdl, delta_ans)}
        if _timed_out:
            yield {"answer": (answer or "") + f"\\n\\n**ERROR**: 生成超时（超过 {_stream_max}s），已中断。请缩短问题或检查模型服务。", "reference": {}, "audio_binary": None}
        else:
            delta_ans = answer[len(last_ans):]
            if delta_ans:
                yield {"answer": thought + answer, "reference": {}, "audio_binary": tts(tts_mdl, delta_ans)}'''

assert old_main in src, "chat() main stream loop not found"
src = src.replace(old_main, new_main, 1)

# chat_solo() 的流式循环
old_solo = '''    if stream:
        last_ans = ""
        delta_ans = ""
        for ans in chat_mdl.chat_streamly(prompt_config.get("system", ""), msg, dialog.llm_setting):
            answer = ans
            delta_ans = ans[len(last_ans):]
            if num_tokens_from_string(delta_ans) < 16:
                continue
            last_ans = answer
            yield {"answer": answer, "reference": {}, "audio_binary": tts(tts_mdl, delta_ans), "prompt": "", "created_at": time.time()}
            delta_ans = ""
        if delta_ans:
            yield {"answer": answer, "reference": {}, "audio_binary": tts(tts_mdl, delta_ans), "prompt": "", "created_at": time.time()}'''

new_solo = '''    if stream:
        import os as _os
        _stream_max = int(_os.environ.get("CHAT_STREAM_MAX_SECONDS", 180))
        _stream_start = time.time()
        last_ans = ""
        delta_ans = ""
        _timed_out = False
        for ans in chat_mdl.chat_streamly(prompt_config.get("system", ""), msg, dialog.llm_setting):
            if time.time() - _stream_start > _stream_max:
                _timed_out = True
                logging.warning(f"[CHAT-STREAM-SOLO] exceeded {_stream_max}s, aborting stream")
                break
            answer = ans
            delta_ans = ans[len(last_ans):]
            if num_tokens_from_string(delta_ans) < 16:
                continue
            last_ans = answer
            yield {"answer": answer, "reference": {}, "audio_binary": tts(tts_mdl, delta_ans), "prompt": "", "created_at": time.time()}
            delta_ans = ""
        if _timed_out:
            yield {"answer": (answer or "") + f"\\n\\n**ERROR**: 生成超时（超过 {_stream_max}s），已中断。", "reference": {}, "audio_binary": None, "prompt": "", "created_at": time.time()}
        elif delta_ans:
            yield {"answer": answer, "reference": {}, "audio_binary": tts(tts_mdl, delta_ans), "prompt": "", "created_at": time.time()}'''

assert old_solo in src, "chat_solo() stream loop not found"
src = src.replace(old_solo, new_solo, 1)

open(path, "w", encoding="utf-8").write(src)
print("OK: dialog_service.py stream timeout guard added (chat + chat_solo)")

# ============ 2. ragflow_server.py: 降低默认 LM_TIMEOUT_SECONDS ============
path2 = "/ragflow/rag/llm/chat_model.py"
src2 = open(path2, encoding="utf-8").read()
old_t = 'timeout = int(os.environ.get("LM_TIMEOUT_SECONDS", 600))'
new_t = 'timeout = int(os.environ.get("LM_TIMEOUT_SECONDS", 180))'
assert old_t in src2, "LM_TIMEOUT line not found"
src2 = src2.replace(old_t, new_t, 1)
open(path2, "w", encoding="utf-8").write(src2)
print("OK: chat_model.py LM_TIMEOUT_SECONDS default 600 -> 180")