#!/usr/bin/env python3
"""P16: 流式聊天看门狗（真正修复卡死）

P14 的漏洞：超时检查在 for 循环体内部，模型卡在"不吐第一个 chunk"时
循环体一次都不执行，检查永远跑不到 → 生成器阻塞事件循环 60s → 页面卡死

P16 正确修法：
1. _chat_streamly 里启动独立看门狗线程：
   - 首 chunk 超时（默认 45s）：模型连第一个字都不吐 → 关闭连接中断
   - 总时长超时（默认 180s）：生成太长 → 关闭连接中断
2. 看门狗通过 client.close() 强制断开 httpx 连接，for 循环立刻抛异常
3. chat_streamly 已有 try/except openai.APIError，会优雅返回错误
"""

path = "/ragflow/rag/llm/chat_model.py"
src = open(path, encoding="utf-8").read()

# 1. 确保 import threading（文件头）
if "import threading" not in src:
    src = src.replace("import os\n", "import os\nimport threading\n", 1)
    # 若没有 import os 行，退而在第一个 import 后加
    if "import threading" not in src:
        src = src.replace("import json\n", "import json\nimport threading\n", 1)

# 2. 替换 _chat_streamly 的响应获取部分，加看门狗
old = '''    def _chat_streamly(self, history, gen_conf, **kwargs):
        logging.info("[HISTORY STREAMLY]" + json.dumps(history, ensure_ascii=False, indent=4))
        reasoning_start = False

        if kwargs.get("stop") or "stop" in gen_conf:
            response = self.client.chat.completions.create(model=self.model_name, messages=history, stream=True, **gen_conf, stop=kwargs.get("stop"))
        else:
            response = self.client.chat.completions.create(model=self.model_name, messages=history, stream=True, **gen_conf)

        for resp in response:'''

new = '''    def _chat_streamly(self, history, gen_conf, **kwargs):
        logging.info("[HISTORY STREAMLY]" + json.dumps(history, ensure_ascii=False, indent=4))
        reasoning_start = False

        if kwargs.get("stop") or "stop" in gen_conf:
            response = self.client.chat.completions.create(model=self.model_name, messages=history, stream=True, **gen_conf, stop=kwargs.get("stop"))
        else:
            response = self.client.chat.completions.create(model=self.model_name, messages=history, stream=True, **gen_conf)

        # === P16 看门狗：独立线程，首chunk/总时长超时即强制断开 ===
        _first_chunk_timeout = int(os.environ.get("CHAT_FIRST_CHUNK_TIMEOUT", 45))
        _total_timeout = int(os.environ.get("CHAT_STREAM_MAX_SECONDS", 180))
        _wd_state = {"first": None, "start": time.time(), "done": False}

        def _watchdog():
            while not _wd_state["done"]:
                elapsed = time.time() - _wd_state["start"]
                if _wd_state["first"] is None and elapsed > _first_chunk_timeout:
                    logging.warning(f"[CHAT-WATCHDOG] first chunk not received in {_first_chunk_timeout}s, closing connection")
                    try:
                        self.client.close()
                    except Exception:
                        pass
                    return
                if elapsed > _total_timeout:
                    logging.warning(f"[CHAT-WATCHDOG] total {_total_timeout}s exceeded, closing connection")
                    try:
                        self.client.close()
                    except Exception:
                        pass
                    return
                time.sleep(1)

        _wd_thread = threading.Thread(target=_watchdog, daemon=True)
        _wd_thread.start()

        try:
            for resp in response:
                if _wd_state["first"] is None:
                    _wd_state["first"] = time.time()
                    logging.info(f"[CHAT-WATCHDOG] first chunk received in {_wd_state['first']-_wd_state['start']:.1f}s")
        finally:
            _wd_state["done"] = True'''

assert old in src, "_chat_streamly response block not found"
src = src.replace(old, new, 1)

# 3. 确保 import time（chat_model.py 顶部）
if "\nimport time\n" not in src and not src.startswith("import time"):
    # 在 import os 后加
    if "import os\n" in src and "import time\n" not in src:
        src = src.replace("import os\n", "import os\nimport time\n", 1)

open(path, "w", encoding="utf-8").write(src)
print("OK: P16 watchdog added to _chat_streamly")