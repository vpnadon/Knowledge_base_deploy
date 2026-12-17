# 补丁9d：扫描 dist 中所有含上传状态机但未补丁的文件
import glob, re

# 用字符串匹配避免正则转义问题
pat = re.compile(r'\w+\.next=10,\w+\(\{conversationId:\w+,fileList:\[\w+\]\}\);case 10:\w+=\w+\.sent')

unpatched = []
for f in glob.glob('/ragflow/web/dist/*.js'):
    if f.endswith('.map'):
        continue
    c = open(f, encoding='utf-8', errors='ignore').read()
    if pat.search(c) and 'UPLOAD-GUARD' not in c:
        unpatched.append(f)

if unpatched:
    print("UNPATCHED files found:")
    for u in unpatched:
        print("  ", u.split('/')[-1])
else:
    print("scan complete: no unpatched upload-state files remain")