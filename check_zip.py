#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验 ragflow-v0.22.1.zip 源码包完整性。
用法：
  python check_zip.py                    # 自动在脚本所在目录找 ragflow-v0.22.1.zip
  python check_zip.py <zip路径>          # 指定 zip 路径
"""
import os
import sys
import zipfile

# 自动定位：默认在脚本所在目录找 zip
_script_dir = os.path.dirname(os.path.abspath(__file__))
default_zip = os.path.join(_script_dir, "ragflow-v0.22.1.zip")

if len(sys.argv) > 1:
    p = sys.argv[1]
else:
    p = default_zip

if not os.path.exists(p):
    print(f"未找到 zip：{p}")
    print("请把 ragflow-v0.22.1.zip 放到本脚本同目录，或用参数指定路径：python check_zip.py <zip路径>")
    sys.exit(1)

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
    sys.exit(1)
