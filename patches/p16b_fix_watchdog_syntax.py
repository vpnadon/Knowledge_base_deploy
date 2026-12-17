#!/usr/bin/env python3
"""P16b: 修复 P16 看门狗注入导致的 SyntaxError

P16 的错误：try/finally 把 for 循环截断了，循环体后续处理代码（含 continue）
落在了 finally 之后、循环之外 → 'continue' not properly in loop

正确结构：
    try:
        for resp in response:
            <首chunk记录>
            <原有全部循环体处理，含 continue>
            yield ans, tol
    finally:
        _wd_state["done"] = True
"""

path = "/ragflow/rag/llm/chat_model.py"
src = open(path, encoding="utf-8").read()

old = '''        try:
            for resp in response:
                if _wd_state["first"] is None:
                    _wd_state["first"] = time.time()
                    logging.info(f"[CHAT-WATCHDOG] first chunk received in {_wd_state['first']-_wd_state['start']:.1f}s")
        finally:
            _wd_state["done"] = True
            if not resp.choices:
                continue
            if not resp.choices[0].delta.content:
                resp.choices[0].delta.content = ""
            if kwargs.get("with_reasoning", True) and hasattr(resp.choices[0].delta, "reasoning_content") and resp.choices[0].delta.reasoning_content:
                ans = ""
                if not reasoning_start:
                    reasoning_start = True
                    ans = "<think>"
                ans += resp.choices[0].delta.reasoning_content + "</think>"
            else:
                reasoning_start = False
                ans = resp.choices[0].delta.content

            tol = total_token_count_from_response(resp)
            if not tol:
                tol = num_tokens_from_string(resp.choices[0].delta.content)

            if resp.choices[0].finish_reason == "length":
                if is_chinese(ans):
                    ans += LENGTH_NOTIFICATION_CN
                else:
                    ans += LENGTH_NOTIFICATION_EN
            yield ans, tol'''

new = '''        try:
            for resp in response:
                if _wd_state["first"] is None:
                    _wd_state["first"] = time.time()
                    logging.info(f"[CHAT-WATCHDOG] first chunk received in {_wd_state['first']-_wd_state['start']:.1f}s")
                if not resp.choices:
                    continue
                if not resp.choices[0].delta.content:
                    resp.choices[0].delta.content = ""
                if kwargs.get("with_reasoning", True) and hasattr(resp.choices[0].delta, "reasoning_content") and resp.choices[0].delta.reasoning_content:
                    ans = ""
                    if not reasoning_start:
                        reasoning_start = True
                        ans = "<think>"
                    ans += resp.choices[0].delta.reasoning_content + "</think>"
                else:
                    reasoning_start = False
                    ans = resp.choices[0].delta.content

                tol = total_token_count_from_response(resp)
                if not tol:
                    tol = num_tokens_from_string(resp.choices[0].delta.content)

                if resp.choices[0].finish_reason == "length":
                    if is_chinese(ans):
                        ans += LENGTH_NOTIFICATION_CN
                    else:
                        ans += LENGTH_NOTIFICATION_EN
                yield ans, tol
        finally:
            _wd_state["done"] = True'''

assert old in src, "broken P16 block not found"
src = src.replace(old, new, 1)
open(path, "w", encoding="utf-8").write(src)
print("OK: P16b fixed watchdog syntax")