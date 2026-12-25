"""yomkcli-doctor 打包薄 hook（setuptools 命令面均配置在 setup.cfg）。

唯一职责：保证 setup.cfg 指向的隔离目录 build/doctor/ 先于 egg_info
存在——setuptools 的 egg_info 不自动创建 egg_base，目录缺失会直接报错
"'../build/doctor' does not exist or is not a directory"。仓库根 build/
为多项目共享根，本项目的 build 中间树与 egg-info 统一收敛到 build/doctor/
子目录（build_base / egg_base 均在 setup.cfg 配置）。
"""
from pathlib import Path

from setuptools import setup

Path(__file__).resolve().parent.parent.joinpath("build", "doctor").mkdir(
    parents=True, exist_ok=True)

setup()
