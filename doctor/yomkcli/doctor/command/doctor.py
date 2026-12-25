"""doctor command extension: render the install health report from yomkenv.

doctor 命令扩展：调用本插件采集域 api/yomkenv.doctor_items() 普通函数获取
yomk 框架（YomkServerPy 分发）安装体检报告行（解释器/虚拟环境、安装面
路径与分发版本、七域 import 与版本一致性、运行时依赖、命令入口就位——
采集与裁定全部在采集域闭环），本命令只负责排版渲染与退出码映射。三种
视图：默认严格折叠（健康时只有标题+计数+Verdict，异常时只列 WARN/FAIL
明细与修复建议）、--report 全部展开、--report-fail 显式异常视图（健康时
给出占位说明）。呈现层约定：全英文措辞、只在 TTY 上色（管道/重定向/CI
输出纯文本）、长路径相对化收缩（site-packages 根 > cwd > home）且不截断。
"""
import os
import shutil
import sys
import sysconfig
import time

from yomkcli.cli.contract import CommandExtension
from yomkcli.doctor.api.yomkenv import DISTRIBUTION, doctor_items

# 结论级 -> 展示标记（纯呈现措辞，非领域裁定；error/skip 为渲染预留）
_LEVEL_MARKS = {"ok": "OK", "warn": "WARN", "fail": "FAIL",
                "error": "ERROR", "skip": "SKIP"}
# 结论级 -> 状态色（ANSI 前景码，TTY 门控后才生效；克制只用状态色）
_LEVEL_COLORS = {"ok": "32", "warn": "33", "fail": "31",
                 "error": "35", "skip": "34"}
_HINT_COLOR = "93"     # 修复建议：暗黄
_SECTION_COLOR = "36"  # 分组标题：青
_RULE_COLOR = "90"     # 分隔横线：暗灰


def _paint(text, code):
    # 只在 TTY 上色，管道/重定向/CI 输出纯文本；code=None 表示不上色
    if code is None or not sys.stdout.isatty():
        return text
    return f"\033[{code}m{text}\033[0m"


def _shorten(text):
    # 呈现层路径收缩：purelib 内有后继成分的路径 -> site-packages 根相对
    # （装载体裁语义），其余 -> cwd 相对 -> home 相对；恰等 cwd 用 "."，
    # 保证长路径完整可复制且行宽可控（不截断）
    home = os.path.expanduser("~")
    purelib = sysconfig.get_paths()["purelib"]
    cwd = os.getcwd()
    if purelib != "/" and text.startswith(purelib + "/"):
        return "site-packages/" + text[len(purelib) + 1:]
    text = text.replace(cwd + "/", "").replace(cwd, ".")
    if home and home != "/" and text.startswith(home + "/"):
        text = "~" + text[len(home):]
    return text


class DoctorCommand(CommandExtension):
    """yomk doctor: 安装体检报告渲染（yomkenv 采集域产出报告行）。"""

    def add_arguments(self, parser, cli_name, *, argv=None):
        parser.add_argument(
            "--report", action="store_true",
            help="full report: show every check, not just warnings/failures")
        parser.add_argument(
            "--report-fail", dest="report_fail", action="store_true",
            help="explicit warnings/failures-only view")

    def main(self, *, parser, args) -> int:
        started = time.perf_counter()
        items = doctor_items()
        elapsed = time.perf_counter() - started
        show_all = bool(getattr(args, "report", False))
        fail_only = bool(getattr(args, "report_fail", False))

        anchor = self._anchor_of(items)
        ok_n = sum(1 for it in items if it.level == "ok")
        warn_n = sum(1 for it in items if it.level == "warn")
        fail_n = sum(1 for it in items if it.level == "fail")

        print("YomkServerPy · doctor")
        self._rule()
        print(self._counter(ok_n, warn_n, fail_n, elapsed))
        if show_all:
            for section, rows in self._grouped(items):
                self._section(section, rows, anchor, notable_only=False)
        elif warn_n or fail_n:
            # 严格折叠：只显示含异常的节，节内只列 WARN/FAIL 明细
            for section, rows in self._grouped(items):
                notable = [it for it in rows if it.level in ("warn", "fail")]
                if notable:
                    self._section(section, notable, anchor, notable_only=True)
        elif fail_only:
            print()
            print("No failures or warnings.")
        self._rule()
        return self._verdict(ok_n, warn_n, fail_n)

    @staticmethod
    def _rule():
        print(_paint("─" * shutil.get_terminal_size().columns, _RULE_COLOR))

    @staticmethod
    def _counter(ok_n, warn_n, fail_n, elapsed):
        # 计数行：✔/⚠/✖ 按严重级取色，各计数段按状态分色，耗时收尾暗灰
        if fail_n:
            glyph = _paint("✖", "31")
        elif warn_n:
            glyph = _paint("⚠", "33")
        else:
            glyph = _paint("✔", "32")
        return (f"{glyph} {_paint(f'{ok_n} OK', '32')} · "
                f"{_paint(f'{warn_n} WARN', '33')} · "
                f"{_paint(f'{fail_n} FAIL', '31')} · "
                f"{_paint(f'{elapsed:.2f}s', _RULE_COLOR)}")

    @staticmethod
    def _section(section, items, anchor, *, notable_only):
        # 节标题（▸ 青）+ 组内统一列宽对齐；info 行无徽章、结论行徽章+·+值；
        # 异常视图节内条目成块（建议行后空行分隔），--report 节内紧凑
        print()
        print(_paint(f"▸ {section}", _SECTION_COLOR))
        pad = min(max(len(it.name) for it in items), 24)
        for idx, it in enumerate(items):
            if it.level == "info":
                print(f"  {it.name:<{pad}}  {_shorten(it.detail)}")
                continue
            mark = _LEVEL_MARKS.get(it.level, it.level.upper())
            badge = _paint(f"[{mark}]", _LEVEL_COLORS.get(it.level, "0"))
            print(f"  {badge} {it.name:<{pad}} · {_shorten(it.detail)}")
            hint = DoctorCommand._hint_for(it, anchor)
            if hint:
                # 建议行缩进对齐检查名起点，暗黄一行短句
                print(_paint(" " * (len(mark) + 5) + hint, _HINT_COLOR))
            if notable_only and idx < len(items) - 1:
                print()

    @staticmethod
    def _verdict(ok_n, warn_n, fail_n):
        # Verdict 三态 -> 退出码（全绿/仅 WARN 均 0，FAIL 1）
        if fail_n:
            text = f"unhealthy · {fail_n} failure(s), {warn_n} warning(s)"
            print(f"Verdict: {_paint(text, '31;1')}")
            return 1
        if warn_n:
            text = f"degraded · {warn_n} warning(s), still runnable"
            print(f"Verdict: {_paint(text, '33;1')}")
            return 0
        print(f"Verdict: {_paint('healthy · all checks passed', '32;1')}")
        return 0

    @staticmethod
    def _grouped(items):
        # 按采集序把报告行聚成 (节名, 节内行) 有序组
        groups = []
        for it in items:
            if not groups or groups[-1][0] != it.section:
                groups.append((it.section, []))
            groups[-1][1].append(it)
        return groups

    @staticmethod
    def _anchor_of(items):
        # 框架版本锚点（一致性 Fix 文案引用）：安装面节 Framework version 行
        for it in items:
            if (it.section == "Install surface"
                    and it.name == "Framework version"):
                return it.detail
        return None

    @staticmethod
    def _hint_for(item, anchor):
        # (节, 行名, 级) -> 一行短建议（全英文 Fix:/Hint:），未命中不渲染
        section, name, level = item.section, item.name, item.level
        if (section, level) == ("Domain consistency", "fail"):
            if item.detail.startswith("expected ") and anchor:
                return f"Fix: pip install --upgrade {DISTRIBUTION}=={anchor}"
            return f"Fix: pip install --force-reinstall {DISTRIBUTION}"
        if (section, level) == ("Domain consistency", "warn"):
            return (f"Hint: reinstall {DISTRIBUTION} "
                    f"(build-time version injection missing)")
        if (section, name, level) == ("Install surface", "Distribution",
                                      "fail"):
            return f"Fix: pip install --force-reinstall {DISTRIBUTION}"
        if (section, name, level) == ("Install surface", "Load origin",
                                      "fail"):
            return (f"Fix: pip install --force-reinstall {DISTRIBUTION} "
                    f"(inside the venv, avoid --target)")
        if (section, level) == ("Runtime dependencies", "fail"):
            return f"Fix: pip install {name}"
        if (section, name, level) == ("Command entrypoint", "yomk", "warn"):
            return (f"Hint: reinstall {DISTRIBUTION} so the yomk script "
                    f"lands on PATH")
        return None
