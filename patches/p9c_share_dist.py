# 补丁9c：修复 share 页面 dist 中上传状态未释放（变量名与主聊天页不同）
import re

f = '/ragflow/web/dist/p__chat__share__index.eba7e799.async.js'
c = open(f, encoding='utf-8', errors='ignore').read()

if 'UPLOAD-GUARD' in c:
    print("P9c already-applied")
    raise SystemExit(0)

pat = re.compile(r'(\w+)\.next=10,(\w+)\(\{conversationId:(\w+),fileList:\[(\w+)\]\}\);case 10:(\w+)=\w+\.sent')
m = pat.search(c)
if not m:
    print("P9c FAIL: pattern not found")
    raise SystemExit(1)

step, fn, cid, file, res = m.groups()
old = m.group(0)
new = (
    f'{step}.next=10,Promise.resolve().then((function(){{return {fn}({{conversationId:{cid},fileList:[{file}]}})}}))'
    f'.catch((function(_err){{console.error("[UPLOAD-GUARD] upload failed:",_err);return {{code:-1,message:String((_err&&_err.message)||_err)}}}}));'
    f'case 10:{res}=e.sent'
)
c2 = c.replace(old, new)
if c2 == c:
    print("P9c FAIL: replace produced no change")
    raise SystemExit(1)
open(f, 'w', encoding='utf-8').write(c2)
print("P9c done: share file patched")