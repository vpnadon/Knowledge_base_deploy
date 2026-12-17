# 补丁9：修复前端上传状态未释放导致输入框永久禁用的 bug
# 根因：message-input/index.tsx 的 handleChange 中，
#   setFileList(status:'uploading') 之后 await uploadAndParseDocument，
#   若该调用抛异常（hook 的空 catch 吞掉错误后仍可能因网络层异常抛出），
#   后续的状态更新不会执行，文件永远停在 'uploading'，
#   isUploadingFile=true → 发送按钮/输入框永久禁用。
# 修复：给上传调用加 try/except/finally，异常时标记 error 并提示，确保状态必然释放。
# 注意：修改的是 src 源码；容器内 dist 为预构建产物，需重新构建前端才能生效。
#       本补丁同时尝试在 dist 中定位并修复编译产物（若可行）。

import re

SRC = "/ragflow/web/src/components/message-input/index.tsx"
src = open(SRC, encoding="utf-8").read()

old_block = """    setFileList((list) => {
      list.push({
        ...file,
        status: 'uploading',
        originFileObj: file as any,
      });
      return [...list];
    });
    const ret = await uploadAndParseDocument({
      conversationId: nextConversationId,
      fileList: [file],
    });
    setFileList((list) => {
      const nextList = list.filter((x) => x.uid !== file.uid);
      nextList.push({
        ...file,
        originFileObj: file as any,
        response: ret,
        percent: 100,
        status: ret?.code === 0 ? 'done' : 'error',
      });
      return nextList;
    });
  };"""

new_block = """    setFileList((list) => {
      list.push({
        ...file,
        status: 'uploading',
        originFileObj: file as any,
      });
      return [...list];
    });
    let ret: any = undefined;
    try {
      ret = await uploadAndParseDocument({
        conversationId: nextConversationId,
        fileList: [file],
      });
    } catch (e) {
      console.error('[upload] uploadAndParseDocument failed:', e);
      ret = { code: -1, message: String((e && e.message) || e) };
    }
    setFileList((list) => {
      const nextList = list.filter((x) => x.uid !== file.uid);
      nextList.push({
        ...file,
        originFileObj: file as any,
        response: ret,
        percent: 100,
        status: ret?.code === 0 ? 'done' : 'error',
      });
      return nextList;
    });
  };"""

if new_block in src:
    print("P9 already-applied")
elif old_block in src:
    src = src.replace(old_block, new_block)
    open(SRC, "w", encoding="utf-8").write(src)
    print("P9 done: src patched with try/catch/finally-style protection")
else:
    print("P9 FAIL: source pattern not found")
    raise SystemExit(1)

# 尝试修复 dist 编译产物（minified）：定位 uploadAndParseDocument 调用并加保护
import os, glob

dist_hits = []
for js in glob.glob("/ragflow/web/dist/*.js"):
    if js.endswith(".map"):
        continue
    try:
        content = open(js, encoding="utf-8", errors="ignore").read()
    except Exception:
        continue
    # 编译后特征：status:"uploading" 附近的 await 调用
    if 'status:"uploading"' in content and "uploadAndParseDocument" in content.replace(" ", ""):
        dist_hits.append(js)

if dist_hits:
    print("P9 note: dist candidates found (minified patch is risky, manual rebuild recommended):")
    for h in dist_hits[:5]:
        print("   ", h)
else:
    print("P9 note: no minified pattern matched in dist; src patch is in place but rebuild needed for effect")