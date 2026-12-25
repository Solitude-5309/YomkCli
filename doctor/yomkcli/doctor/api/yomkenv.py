"""Install health introspection domain (plain functions, stdlib only).

框架安装体检采集域：对当前解释器环境执行 yomk 框架（YomkServerPy 分发）
的安装详情采集与健康度裁定——解释器/虚拟环境、安装面路径与分发版本、
七域 import 与版本一致性、运行时依赖、命令入口就位，产出结构化报告行
列表。纯 stdlib 内省，只读无副作用；普通 Python 函数面（无端点、无消息
类型、无 URL 登记），命令层取结果自行渲染与映射退出码。
"""
import importlib
import importlib.metadata
import os
import site
import sys
import sysconfig
from dataclasses import dataclass
from pathlib import Path

# 框架七域（纯内核口径；pkg_mgr/cli/env 已拆分独立分发，不在内核检查面）
DOMAINS = ("boot", "server", "ctx", "event_loop", "fn_pool", "log",
           "srv_info")
# 被检分发名与运行时依赖（YomkServerPy pyproject [project] 同口径）
DISTRIBUTION = "YomkServerPy"
REQUIRED_DEPS = ("readerwriterlock",)


@dataclass
class DoctorItem:
    """体检报告行：节名 + 行名 + 结论级 + 事实/问题描述。"""
    section: str
    name: str
    level: str  # "info" | "ok" | "warn" | "fail"
    detail: str


def doctor_items() -> list:
    """安装详情采集与健康度裁定（纯 stdlib 内省，产出报告行序列）。

    节序即报告呈现序：解释器 -> 安装面 -> 域一致性 -> 运行时依赖 ->
    命令入口。
    """
    items = []

    # 解释器节：解释器/Python 版本/虚拟环境
    in_venv = sys.prefix != sys.base_prefix
    items.append(DoctorItem("Interpreter", "Interpreter", "info",
                            sys.executable))
    items.append(DoctorItem("Interpreter", "Python version", "info",
                            sys.version.split()[0]))
    items.append(DoctorItem(
        "Interpreter", "Virtual env", "info",
        f"yes ({sys.prefix})" if in_venv else "no (system env)"))

    # 安装面节：site-packages/分发登记/加载源/框架版本锚点
    purelib = sysconfig.get_paths()["purelib"]
    items.append(DoctorItem("Install surface", "Site-packages", "info",
                            purelib))
    try:
        dist_version = importlib.metadata.version(DISTRIBUTION)
        items.append(DoctorItem(
            "Install surface", "Distribution", "info",
            f"{DISTRIBUTION} {dist_version}"))
    except importlib.metadata.PackageNotFoundError:
        problem = (f"pip does not register distribution {DISTRIBUTION} "
                   f"(non-standard install or corrupted)")
        items.append(DoctorItem("Install surface", "Distribution", "fail",
                                problem))
    anchor = None
    try:
        import yomk.server as _srv
        origin = Path(_srv.__file__)
        items.append(DoctorItem("Install surface", "Load origin", "info",
                                str(origin)))
        # 源码树遮蔽检测：体检应命中已安装 site-packages。系统 scheme
        # （purelib）与用户 scheme（~/.local/.../site-packages，pip install
        # --user 落点）均为合法安装面；用户 scheme 仅在解释器启用 user site
        # 时参与 sys.path，venv 中门控关闭
        user_purelib = (site.getusersitepackages()
                        if site.ENABLE_USER_SITE else "")
        if purelib not in str(origin) and not (user_purelib and
                                               user_purelib in str(origin)):
            problem = (f"yomk load origin misses installed site-packages"
                       f" (source tree shadowing suspected): {origin}")
            items.append(DoctorItem("Install surface", "Load origin",
                                    "fail", problem))
        anchor = getattr(_srv, "__version__", None)
        items.append(DoctorItem(
            "Install surface", "Framework version", "info",
            str(anchor)))
    except ImportError as exc:
        problem = f"cannot import yomk.server: {exc}"
        items.append(DoctorItem("Install surface", "Load origin", "fail",
                                str(exc)))

    # 域一致性节：十域 import + __version__ 与锚点比对
    for domain in DOMAINS:
        try:
            mod = importlib.import_module(f"yomk.{domain}")
        except ImportError as exc:
            problem = f"yomk.{domain} import failed: {exc}"
            items.append(DoctorItem("Domain consistency", f"yomk.{domain}",
                                    "fail", str(exc)))
            continue
        ver = getattr(mod, "__version__", "unknown")
        if ver == "unknown":
            problem = (f"yomk.{domain} version is unknown "
                       f"(build-time version injection missing?)")
            items.append(DoctorItem("Domain consistency", f"yomk.{domain}",
                                    "warn", ver))
        elif anchor is not None and ver != anchor:
            problem = (f"yomk.{domain} version {ver} differs from "
                       f"framework anchor {anchor}")
            items.append(DoctorItem(
                "Domain consistency", f"yomk.{domain}", "fail",
                f"expected {anchor}, found {ver}"))
        else:
            items.append(DoctorItem("Domain consistency", f"yomk.{domain}",
                                    "ok", ver))

    # 运行时依赖节：import 探测
    for dep in REQUIRED_DEPS:
        try:
            importlib.import_module(dep)
            items.append(DoctorItem("Runtime dependencies", dep, "ok",
                                    "available"))
        except ImportError as exc:
            problem = f"runtime dependency {dep} unavailable: {exc}"
            items.append(DoctorItem("Runtime dependencies", dep, "fail",
                                    str(exc)))

    # 命令入口节：scripts 目录实存检查（系统 scheme scripts + 启用 user
    # site 时的用户 scheme ~/.local/bin，覆盖 pip install --user 落点）
    exe = "yomk.exe" if os.name == "nt" else "yomk"
    candidates = []
    scripts_dir = sysconfig.get_path("scripts")
    if scripts_dir:
        candidates.append(Path(scripts_dir) / exe)
    if site.ENABLE_USER_SITE:
        candidates.append(Path(site.getuserbase()) / "bin" / exe)
    found = next((c for c in candidates if c.is_file()), None)
    if found is not None:
        items.append(DoctorItem("Command entrypoint", "yomk", "ok",
                                str(found)))
    else:
        problem = ("command entrypoint missing in scripts dirs: "
                   + ", ".join(str(c.parent) for c in candidates)
                   + " (PATH may not reach yomk directly)")
        items.append(DoctorItem("Command entrypoint", "yomk", "warn",
                                problem))
    return items
