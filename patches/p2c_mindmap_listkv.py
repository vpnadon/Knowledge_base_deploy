# 补丁2c：mind_map_extractor.py _list_to_kv unhashable 容错
p = "/ragflow/graphrag/general/mind_map_extractor.py"
src = open(p, encoding="utf-8").read()
if "isinstance(k, (list, dict))" in src:
    print("P2c already-applied")
else:
    old = """            elif isinstance(value, list):
                new_value = {}
                for i in range(len(value)):
                    if isinstance(value[i], list) and i > 0:
                        new_value[value[i - 1]] = value[i][0]
                data[key] = new_value"""
    new = """            elif isinstance(value, list):
                new_value = {}
                for i in range(len(value)):
                    if isinstance(value[i], list) and i > 0:
                        k = value[i - 1]
                        # model output may put a non-hashable value (list/dict) where a key is expected
                        if isinstance(k, (list, dict)):
                            k = str(k)
                        new_value[k] = value[i][0]
                data[key] = new_value"""
    assert old in src, "P2c anchor not found"
    src = src.replace(old, new, 1)
    open(p, "w", encoding="utf-8").write(src)
    import ast
    ast.parse(src)
    print("P2c done")