"""yomkcli.doctor: doctor command plugin subtree (command + verb extensions).

doctor 命令插件子树：doctor 命令域（command 扩展 + verb 动词集扩展），
经 yomkcli.command entry point 注册为一级命令 `yomk doctor`；v1 只查宿主
框架本体，无二级动词（verb/ 预留）。采集域 api/yomkenv.py 以普通 Python
函数产出安装体检报告行，命令层排版渲染与映射退出码。
"""
