"""yomkcli.cli command extension protocol: base classes for plugin authors.

yomkcli.cli 命令扩展协议：插件作者的继承面。两类扩展点与双层 entry_points
注册一一对应——一级命令注册到 yomkcli.command group（yomk <command>），
二级动词注册到 yomkcli.<command>.verb group（yomk <command> <verb>）。
两段式协作：add_arguments 注册参数/子命令（argparse 驱动），main 真正执行。
NAME 由分发器从 entry point 名自动注入，实现方无需关心。
"""


class CommandExtension:
    """First-level command extension point: yomk <command>.

    一级命令扩展点：实现 add_arguments（可选）与 main（必须），注册到
    yomkcli.command group 后即成为 yomk 的顶层命令。
    """

    EXTENSION_POINT_VERSION = "0.1"
    NAME = None  # 由 entry point 的名字自动填入

    def add_arguments(self, parser, cli_name, *, argv=None):
        """可选：给本命令注册参数 / 挂子命令。

        parser   : 本命令的 argparse.ArgumentParser
        cli_name : 命令名（entry point 名，如 "pkg"）
        argv     : 原始参数（可选，供需要窥视原始参数的命令使用）
        """
        pass

    def main(self, *, parser, args):
        """必须实现：真正执行命令。

        parser : 本命令的 parser（可用于 print_help）
        args   : 解析后的命名空间
        """
        raise NotImplementedError()


class VerbExtension:
    """Second-level verb extension point: yomk <command> <verb>.

    二级动词扩展点：实现 add_arguments（可选）与 main（必须），注册到
    yomkcli.<command>.verb group 后挂到对应命令之下。
    """

    EXTENSION_POINT_VERSION = "0.1"
    NAME = None  # 由 entry point 的名字自动填入

    def add_arguments(self, parser, cli_name):
        """可选：给本子命令注册参数。

        parser   : 本子命令的 argparse.ArgumentParser
        cli_name : 动词名（entry point 名，如 "check"）
        """
        pass

    def main(self, *, args):
        """必须实现：真正执行子命令。注意没有 parser。"""
        raise NotImplementedError()
