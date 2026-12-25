#!/usr/bin/env python3
"""YomkCli whl 打包脚本（纯 Python 面，pip 生态唯一分发形态）。

用法:
  python3 build_whl.py              仅构建 whl（产物 dist/，不安装）
  python3 build_whl.py --install    构建 + 标准 pip install 装进当前环境（装完即止）
说明:
  - 本仓为多项目仓（cli 宿主 / doctor 插件），逐项目构建独立分发：
    打包面三件套（pyproject.toml / setup.cfg / setup.py）在各项目目录内，
    setuptools 中间产物（build 中间树、egg-info）经各项目 setup.cfg 隔离
    到仓库根 build/<项目>/ 子目录（build/ 为多项目共享根，一项目一子目录）
  - 各项目版本号唯一来源为其包内 _version.py 的 __version__ 常量
  - 产物: dist/<分发名>-<ver>-py3-none-any.whl（wheel 文件名按 PEP 503
    规范化为小写）
  - --install 采用主流 pip 模型: 对当前激活解释器 sys.executable 执行
    `python -m pip install <whl>...`，装进其所在环境 site-packages——
    虚拟环境完全由用户管理（本脚本不建 venv、不探测/不激活、不指定
    --target）; 当前是哪个环境就装到哪，与常规第三方库安装一致
  - 升级/卸载交给 pip（`pip install -U` / `pip uninstall <分发名>`），
    标准安装面自带 dist-info 版本管理，无残留清理负担
功能:
  1. 逐项目版本解析（各包内 _version.py 的 __version__ 常量）
  2. python -m build --wheel 构建（需构建工具 build；缺失时 `python -m
     build` 直接报错并提示 `pip install build`，本脚本不代装、不改用户环境）
  3. 产物校验（whl 存在且含版本号；抽查 wheel 内 _version.py、py.typed
     打包面与无模板混入）
  4. --install 时对当前环境标准 pip install（全部 whl 一次装齐），装完
     即止；缺省仅构建不安装——本脚本只做打包与安装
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
DIST_DIR = REPO_DIR / "dist"

# 与各项目包内 _version.py 同源: __version__ 常量解析（版本唯一来源）
VERSION_RE = re.compile(r'^__version__ = "(\d+\.\d+\.\d+)"$', re.MULTILINE)

# 逐项目构建配置：dir = 项目目录（打包面三件套所在），name = 分发名，
# package = 包内隔离子路径（产物校验用）
PROJECTS = (
    {"dir": "cli", "name": "YomkCli", "package": "yomkcli/cli"},
    {"dir": "doctor", "name": "yomkcli-doctor", "package": "yomkcli/doctor"},
)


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


def project_version(proj: dict) -> str:
    """版本解析（与项目包内 _version.py 同源逻辑: __version__ 常量）。"""
    src = REPO_DIR / proj["dir"] / proj["package"] / "_version.py"
    match = VERSION_RE.search(src.read_text(encoding="utf-8"))
    if match is None:
        fail(f"无法从 {src} 解析 __version__——版本唯一来源缺失")
    return match.group(1)


def wheel_stem(name: str) -> str:
    # wheel 文件名的分发名段：PEP 503 规范化（小写、[-_.] 连段转 _）
    return re.sub(r"[-_.]+", "_", name.lower())


def build_wheel(proj: dict, version: str) -> Path:
    print(f"-- [{proj['dir']}] 开始构建 whl...")
    # 中间产物隔离面（各项目 setup.cfg [build] build_base 指向
    # build/<项目>/ 子目录；只清本项目子目录，不触碰其它项目的构建产物）
    shutil.rmtree(REPO_DIR / "build" / proj["dir"], ignore_errors=True)
    try:
        subprocess.run(
            [sys.executable, "-m", "build", "--wheel",
                "--outdir", str(DIST_DIR), "."],
            cwd=str(REPO_DIR / proj["dir"]),
            check=True,
        )
    except subprocess.CalledProcessError:
        fail("whl 构建失败（若终端提示 No module named build，先执行 "
             f"{sys.executable} -m pip install build 再重试）")
    whl_path = (DIST_DIR /
                f"{wheel_stem(proj['name'])}-{version}-py3-none-any.whl")
    if not whl_path.is_file():
        actual = " ".join(p.name for p in sorted(DIST_DIR.glob("*")))
        fail(f"未找到预期产物 {whl_path}（实际产物: {actual}）")
    return whl_path


def verify_wheel(whl_path: Path, proj: dict, version: str) -> None:
    """产物校验: _version.py 版本一致 + py.typed 打包面 + 无模板混入。"""
    with zipfile.ZipFile(whl_path) as archive:
        names = archive.namelist()
        name = f"{proj['package']}/_version.py"
        assert name in names, f"缺失 {name}"
        content = archive.read(name).decode("utf-8")
        assert f'__version__ = "{version}"' in content, f"{name} 版本不符"
        assert f"{proj['package']}/py.typed" in names, \
            f"缺失 {proj['package']}/py.typed"
        stray = [n for n in names if n.endswith(".py.in")]
        assert not stray, f"混入模板文件: {stray}"
    print(f"-- [{proj['dir']}] wheel 内容校验通过: "
          f"_version.py 版本一致，py.typed 在包，无模板混入")


def pip_install(whl_paths: list) -> None:
    # 装进当前激活解释器环境，单步强装覆盖:
    #   --force-reinstall --no-deps: 强制覆盖全部分发。pip 默认按版本号判定
    #   是否重装，版本号未变时会 "already satisfied" 直接跳过、site-packages
    #   停留旧代码。多 whl 一次装齐：插件对宿主的依赖由同批 whl 满足。
    #   --no-deps 避免连带重装第三方依赖；各分发自身零/已知运行时依赖。
    #   将来若声明了外部运行时依赖，再在此追加常规 pip install 步骤补齐
    cmd = [sys.executable, "-m", "pip", "install",
           "--force-reinstall", "--no-deps"]
    cmd.extend(str(p) for p in whl_paths)
    try:
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError:
        fail("pip 安装失败")


def main() -> int:
    setup_stdio()
    args = parse_args()

    # 1-3. 逐项目: 版本解析 -> whl 构建 -> 产物校验
    whl_paths = []
    for proj in PROJECTS:
        version = project_version(proj)
        print(f"-- [{proj['dir']}] 版本来源: {proj['package']}/_version.py "
              f"__version__ {version}")
        whl_path = build_wheel(proj, version)
        verify_wheel(whl_path, proj, version)
        whl_paths.append(whl_path)

    # 4. 完成提示（--install 时含标准安装，装完即止）
    print()
    print("===========================================")
    print(" YomkCli whl 构建成功!")
    print("-------------------------------------------")
    for whl_path in whl_paths:
        print(f" 产物: {whl_path}")
    if not args.install:
        # 仅构建: 自定义安装由用户 pip 自行完成
        print(
            f" 安装到当前环境: {Path(sys.executable).stem} -m pip install "
            + " ".join(str(p) for p in whl_paths))
        print("===========================================")
        return 0
    # --install: 标准 pip install 装当前激活环境（虚拟环境归用户管理）
    print(f"-- 安装到当前解释器环境: {sys.executable}")
    pip_install(whl_paths)
    return 0


if __name__ == "__main__":
    sys.exit(main())
