import zipfile

p = r"D:\AI_knowledge_base\deploy\ragflow\ragflow-v0.22.1.zip"
try:
    z = zipfile.ZipFile(p)
    bad = z.testzip()
    names = z.namelist()
    print(f"条目总数: {len(names)}")
    print(f"testzip: {'损坏于 ' + bad if bad else '全部正常'}")
    docker = [n for n in names if "docker/docker-compose.yml" in n or n.endswith("docker/.env")]
    print("关键文件:", docker[:5])
    z.close()
except Exception as e:
    print(f"失败: {e}")