#!/usr/bin/env python3
"""P18: 在 _chat_streamly 循环内加 chunk 级日志 + 全异常捕获，定位 60s 断流真因

之前 P17 在 chat_streamly 加捕获没抓到异常，说明断流发生在 _chat_streamly
的 for 循环里，且异常类型可能不是 Exception 子类，或生成器被外部取消。

本补丁：
1. _chat_streamly 循环内记录每个 chunk（前几个 + 每 50 个）
2. 循环外全异常捕获 + 堆栈
3. 记录流结束时的总 chunk 数和耗时
"""

path = "/ragflow/rag/llm/chat_model.py"
src = open(path, encoding="utf-8").read()

old = '''        try:
            for resp in response:
                if _wd_state["first"] is None:
                    _wd_state["first"] = time.time()
                    logging.info(f"[CHAT-WATCHDOG] first chunk received in {_wd_state['first']-_wd_state['start']:.1f}s")
                if not resp.choices:
                    continue'''

new = '''        _chunk_count = 0
        try:
            for resp in response:
                _chunk_count += 1
                if _wd_state["first"] is None:
                    _wd_state["first"] = time.time()
                    logging.info(f"[CHAT-WATCHDOG] first chunk received in {_wd_state['first']-_wd_state['start']:.1f}s")
                if _chunk_count <= 3 or _chunk_count % 50 == 0:
                    logging.info(f"[CHAT-TRACE] chunk#{_chunk_count} at +{time.time()-_wd_state['start']:.1f}s, finish_reason={getattr(resp.choices[0], 'finish_reason', None) if resp.choices else 'no-choices'}")
                if not resp.choices:
                    continue'''

assert old in src, "loop block not found"
src = src.replace(old, new, 1)

# 在 finally 后加流结束日志 + 全异常捕获
old2 = '''                yield ans, tol
        finally:
            _wd_state["done"] = True'''

new2 = '''                yield ans, tol
        except Exception as _e:
            logging.warning(f"[CHAT-TRACE] stream aborted after {_chunk_count} chunks at +{time.time()-_wd_state['start']:.1f}s: {type(_e).__name__}: {str(_e)[:200]}")
            logging.exception("stream abort traceback:")
            raise
        finally:
            _wd_state["done"] = True
            logging.info(f"[CHAT-TRACE] stream finished: {_chunk_count} chunks, total {time.time()-_wd_state['start']:.1f}s")'''

assert old2 in src, "finally block not found"
src = src.replace(old2, new2, 1)

open(path, "w", encoding="utf-8").write(src)
print("OK: P18 chunk trace added")