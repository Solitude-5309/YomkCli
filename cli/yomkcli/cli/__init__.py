"""yomkcli.cli: command-line tool domain (plugin-style command dispatch).

yomkcli.cli 域：yomk 命令行工具（插件式命令分发）。命令与动词均经
entry_points 注册（yomkcli.command / yomkcli.<command>.verb），扩展作者
继承 contract 基类即可增加子命令；框架内置 doctor 安装体检命令（命令域
与用户插件同机制注册），其它命令域以独立插件分发。
"""
try:
    from ._version import __version__
except ImportError:
    __version__ = "unknown"

from yomkcli.cli.contract import CommandExtension, VerbExtension
from yomkcli.cli.main import main

__all__ = [
    "__version__",
    "main", "CommandExtension", "VerbExtension",
]
