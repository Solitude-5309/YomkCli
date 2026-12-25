"""yomk CLI entry: enumerate yomkcli.command and dispatch via argparse.

yomk 命令行主入口：从 yomkcli.command entry_points group 枚举一级命令
（统一注册面——框架本体零命令，命令域与用户插件同机制注册），逐命令
add_arguments 挂子解析器后交 argparse 分发；单插件加载失败警告跳过
（不弄瘫主入口与其它插件），group 枚举为空说明尚未安装任何命令插件
（独立框架常态，引导安装命令插件包，不视作安装面损坏）。
"""
import argparse
import sys
from importlib.metadata import entry_points

from yomkcli.cli.contract import CommandExtension


def setup_stdio() -> None:
    """stdout/stderr 统一 UTF-8（Windows 控制台默认代码页可能为 GBK）。"""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def _load_extensions(group: str, base: type) -> list:
    """Enumerate an entry_points group and load extension instances.

    枚举 entry_points group 并实例化扩展（注入 NAME = entry point 名）；
    单插件 import/实例化失败 → 警告跳过（降级守卫），返回 [(名字, 实例)]。
    """
    loaded = []
    for ep in entry_points(group=group):
        try:
            inst = ep.load()()
        except Exception as exc:  # 坏插件不弄瘫主入口与其它插件
            print(f"Warning: plugin {ep.name} ({group}) failed to load, "
                  f"skipped: {exc}", file=sys.stderr)
            continue
        inst.NAME = ep.name
        loaded.append((ep.name, inst))
    return loaded


def main(argv: list[str] | None = None) -> int:
    """yomk 命令行主入口（console_scripts 挂载点）。

    setup_stdio → 枚举 yomkcli.command → argparse 分发 → 选中命令 main；
    无命令参数时打印顶层 help。
    """
    setup_stdio()
    commands = _load_extensions("yomkcli.command", CommandExtension)
    parser = argparse.ArgumentParser(
        prog="yomk",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="YomkCli command line entry "
                    "(commands registered via yomkcli.command plugins, "
                    "broken plugins skipped)")
    if not commands:
        # 框架常态：注册表为空说明尚未安装命令插件包。顶层 help 不依赖
        # 命令插件，-h/--help 照常响应；其余调用报引导性错误
        probe = argv if argv is not None else sys.argv[1:]
        if any(a in ("-h", "--help") for a in probe):
            parser.print_help()
            return 0
        print("Error: no commands registered - yomkcli.command group is "
              "empty (install command plugin packages, e.g. the pkg "
              "command domain)",
              file=sys.stderr)
        return 1
    subparsers = parser.add_subparsers(dest="command")
    selected: dict = {}
    for name, inst in commands:
        sub = subparsers.add_parser(name)
        inst.add_arguments(sub, name, argv=argv)
        selected[name] = (sub, inst)
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    sub, inst = selected[args.command]
    return inst.main(parser=sub, args=args) or 0


if __name__ == "__main__":
    sys.exit(main())
