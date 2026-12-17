# 补丁9b：修复前端 dist 编译产物中上传状态未释放的 bug
# 对 Babel generator 状态机注入 try/catch：上传调用抛异常时，
# 捕获错误并将文件状态标记为 error，确保 isUploadingFile 必然释放。
import re, glob

PAT = re.compile(
    r'e\.next=10,(?P<fn>\w+)\(\{conversationId:(?P<cid>\w+),fileList:\[(?P<file>\w+)\]\}\);'
    r'case 10:(?P<res>\w+)=\w+\.sent'
)

NEW_TMPL = (
    'e.next=10;'
    'e.abrupt("try",e.sent='
    '(0,(eval("0"),0)),'
    '0);'
)

# 更稳妥的做法：直接替换 case 10 的处理，把 res=e.sent 包进 try
# Babel 状态机的 try/catch 用 e.catch 标签，手工注入复杂；
# 改用简单策略：在 case 10 之前插入一个 "防御性" 检查——
# 如果上传调用抛异常，generator 会跳到 case "catch"（如果存在）或直接终止。
# 由于原代码没有 catch，异常会终止 generator，状态停在 uploading。
# 最简修复：给整个 await 包一层，用 .catch 兜底。

def patch_file(path):
    c = open(path, encoding='utf-8', errors='ignore').read()
    m = PAT.search(c)
    if not m:
        print(f"  SKIP (pattern not found): {path}")
        return False
    if 'UPLOAD-GUARD' in c:
        print(f"  SKIP (already patched): {path}")
        return True
    fn, cid, file, res = m.group('fn'), m.group('cid'), m.group('file'), m.group('res')
    # 原: e.next=10,fn({conversationId:cid,fileList:[file]});case 10:res=e.sent
    # 新: 用 Promise.resolve().then 包装，.catch 兜底返回 {code:-1}
    old = f'e.next=10,{fn}({{conversationId:{cid},fileList:[{file}]}});case 10:{res}=e.sent'
    # 注入 guard：把调用包成 promise 并 catch
    new = (
        f'e.next=10,Promise.resolve().then((function(){{return {fn}({{conversationId:{cid},fileList:[{file}]}})}}))'
        f'.catch((function(_err){{console.error("[UPLOAD-GUARD] upload failed:",_err);return {{code:-1,message:String((_err&&_err.message)||_err)}}}}));'
        f'case 10:{res}=e.sent'
    )
    c = c.replace(old, new)
    open(path, 'w', encoding='utf-8').write(c)
    print(f"  PATCHED: {path}")
    return True

targets = glob.glob('/ragflow/web/dist/p__chat*.js') + glob.glob('/ragflow/web/dist/p__agent*.js') + glob.glob('/ragflow/web/dist/p__next-chats*.js')
patched = 0
for t in sorted(set(targets)):
    if patch_file(t):
        patched += 1
print(f"P9b done: {patched} file(s) patched")