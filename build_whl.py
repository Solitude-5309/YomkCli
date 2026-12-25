#!/usr/bin/env python3
"""YomkCli whl 打包脚本（纯 Python 面，pip 生态唯一分发形态）。

用法:
  python3 build_whl.py              仅构建 whl（产物 dist/，不安装）
  python3 build_whl.py --install    构建 + 标准 pip install 装进当前环境（装完即止）
说明:
  - 直接消费 cli/yomkcli/ 源码树（打包面三件套：pyproject.toml / setup.cfg /
    setup.py）；setuptools 中间产物（build 中间树、YomkCli.egg-info）经
    cli/setup.cfg 隔离到仓库根 build/cli/ 子目录（build/ 为多项目共享根，
    各插件包一包一子目录）；版本号唯一来源为 cli/yomkcli/cli/_version.py
  - 产物: dist/yomkcli-<ver>-py3-none-any.whl（wheel 文件名按 PEP 503 规范化为小写）
  - --install 采用主流 pip 模型: 对当前激活解释器 sys.executable 执行
    `python -m pip install <whl>`，装进其所在环境 site-packages——
    虚拟环境完全由用户管理（本脚本不建 venv、不探测/不激活、不指定 --target）;
    当前是哪个环境就装到哪，与常规第三方库安装一致
  - 框架本体零运行时依赖，无需依赖解析
  - 升级/卸载交给 pip（`pip install -U` / `pip uninstall YomkCli`），
    标准安装面自带 dist-info 版本管理，无残留清理负担
功能:
  1. 版本解析（cli/yomkcli/cli/_version.py 的 __version__ 常量）
  2. python -m build --wheel 构建（需构建工具 build；缺失时 `python -m build`
     直接报错并提示 `pip install build`，本脚本不代装、不改用户环境）
  3. 产物校验（whl 存在且含版本号；抽查 wheel 内 _version.py、py.typed
     打包面与无模板混入）
  4. --install 时对当前环境标准 pip install（自动带依赖），装完即止；
     缺省仅构建不安装——本脚本只做打包与安装
跨平台: Windows 直接 python build_whl.py（当前激活环境即安装目标）
"""
import argparse
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parent
CLI_DIR = REPO_DIR / "cli"
DIST_DIR = REPO_DIR / "dist"

# 与 cli/yomkcli/cli/_version.py 同源: __version__ 常量解析（版本唯一来源）
VERSION_RE = re.compile(r'^__version__ = "(\d+\.\d+\.\d+)"$', re.MULTILINE)


def setup_stdio() -> None:
    """stdout/stderr 统一 UTF-8（Windows 控制台默认代码页可能为 GBK）。"""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def fail(msg: str) -> None:
    print(f"错误: {msg}", file=sys.stderr)
    sys.exit(1)


def parse_args():
    parser = argparse.ArgumentParser(
        prog="build_whl.py",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=__doc__,
    )
    parser.add_argument(
        "--install", action="store_true",
        help="构建后对当前激活环境执行标准 pip install（缺省仅构建不安装）",
    )
    return parser.parse_args()


def project_version() -> str:
    """版本解析（与 cli/yomkcli/cli/_version.py 同源逻辑: __version__ 常量）。"""
    text = (CLI_DIR / "yomkcli" / "cli" / "_version.py").read_text(
        encoding="utf-8")
    match = VERSION_RE.search(text)
    if match is None:
        fail("无法从 cli/yomkcli/cli/_version.py 解析 __version__——"
             "版本唯一来源缺失")
    return match.group(1)


def build_wheel(version: str) -> Path:
    print("-- 开始构建 whl...")
    # 中间产物隔离面（cli/setup.cfg [build] build_base 指向 build/cli/ 子目录；
    # 只清本项目子目录，不触碰 build/ 下其它插件包的构建产物）
    shutil.rmtree(REPO_DIR / "build" / "cli", ignore_errors=True)
    try:
        subprocess.run(
            [sys.executable, "-m", "build", "--wheel",
                "--outdir", str(DIST_DIR), "."],
            cwd=str(CLI_DIR),
            check=True,
        )
    except subprocess.CalledProcessError:
        fail("whl 构建失败（若终端提示 No module named build，先执行 "
             f"{sys.executable} -m pip install build 再重试）")
    whl_path = DIST_DIR / f"yomkcli-{version}-py3-none-any.whl"
    if not whl_path.is_file():
        actual = " ".join(p.name for p in sorted(DIST_DIR.glob("*")))
        fail(f"未找到预期产物 {whl_path}（实际产物: {actual}）")
    return whl_path


def verify_wheel(whl_path: Path, version: str) -> None:
    """产物校验: _version.py 版本一致 + py.typed 打包面 + 无模板混入。"""
    with zipfile.ZipFile(whl_path) as archive:
        names = archive.namelist()
        name = "yomkcli/cli/_version.py"
        assert name in names, f"缺失 {name}"
        content = archive.read(name).decode("utf-8")
        assert f'__version__ = "{version}"' in content, f"{name} 版本不符"
        assert "yomkcli/cli/py.typed" in names, "缺失 yomkcli/cli/py.typed"
        stray = [n for n in names if n.endswith(".py.in")]
        assert not stray, f"混入模板文件: {stray}"
    print("wheel 内容校验通过: _version.py 版本一致，py.typed 在包，无模板混入")


def pip_install(whl_path: Path) -> None:
    # 装进当前激活解释器环境，单步强装覆盖:
    #   --force-reinstall --no-deps: 强制覆盖框架本身。pip 默认按版本号判定是否
    #   重装，版本号未变时会 "already satisfied" 直接跳过、site-packages 停留旧代码。
    #   框架本体零运行时依赖（pyproject dependencies = []），无需"常规 install
    #   补依赖"第二步——加了也必然打出 already installed 提示（第一步刚装好）。
    #   将来若声明了运行时依赖，再在此追加常规 pip install 步骤补齐依赖
    cmd_force = [sys.executable, "-m", "pip", "install",
                 "--force-reinstall", "--no-deps", str(whl_path)]
    try:
        subprocess.run(cmd_force, check=True)
    except subprocess.CalledProcessError:
        fail("pip 安装失败")


def main() -> int:
    setup_stdio()
    args = parse_args()

    # 1. 版本解析（与 _version.py 同源）
    version = project_version()
    print(f"-- 版本来源: cli/yomkcli/cli/_version.py __version__ {version}")
    # 2. whl 构建
    whl_path = build_wheel(version)
    # 3. 产物校验
    verify_wheel(whl_path, version)
    # 4. 完成提示（--install 时含标准安装，装完即止）
    print()
    print("===========================================")
    print(" YomkCli whl 构建成功!")
    print("-------------------------------------------")
    print(f" 产物: {whl_path}")
    if not args.install:
        # 仅构建: 自定义安装由用户 pip 自行完成
        print(
            f" 安装到当前环境: {Path(sys.executable).stem} -m pip install {whl_path}")
        print("===========================================")
        return 0
    # --install: 标准 pip install 装当前激活环境（虚拟环境归用户管理）
    print(f"-- 安装到当前解释器环境: {sys.executable}")
    pip_install(whl_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
