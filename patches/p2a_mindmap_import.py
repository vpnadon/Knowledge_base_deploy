# 补丁2a：mind_map_extractor.py import 加 truncate
p = "/ragflow/graphrag/general/mind_map_extractor.py"
lines = open(p, encoding="utf-8").read().split("\n")
changed = False
for i, ln in enumerate(lines):
    if ln.strip() == "from common.token_utils import num_tokens_from_string":
        lines[i] = "from common.token_utils import num_tokens_from_string, truncate"
        changed = True
        break
open(p, "w", encoding="utf-8").write("\n".join(lines))
import ast
ast.parse("\n".join(lines))
print("P2a done" if changed else "P2a already-applied")