# YomkCli

`yomk` 命令行框架：插件式命令分发。安装为顶层包 `yomkcli`（`yomkcli.cli`
子包承载框架）。框架本体不含任何具体命令——命令域（pkg / doctor 等）以
独立插件分发。

## 扩展协议

两级扩展点（见 `cli/yomkcli/cli/contract.py`），实现方继承基类、提供
`add_arguments`（可选）与 `main`（必须），经 entry_points 注册：

| 层级 | entry_points group | 基类 | 命令形态 |
| --- | --- | --- | --- |
| 一级命令 | `yomkcli.command` | `CommandExtension` | `yomk <command>` |
| 二级动词 | `yomkcli.<command>.verb` | `VerbExtension` | `yomk <command> <verb>` |

`NAME` 由分发器从 entry point 名自动注入；单插件加载失败警告跳过，
不弄瘫主入口与其它插件。一级命令聚合动词时，在 `add_arguments` 里枚举
`yomkcli.<cli_name>.verb` group 挂子命令、`main` 按选中动词分发到
`VerbExtension.main`。空注册表（未装任何命令插件）报引导性错误，
`yomk -h` 照常响应顶层 help。

插件注册示例（插件包的 pyproject.toml）：

```toml
[project.entry-points."yomkcli.command"]
hello = "hello_pkg.command:HelloCommand"

[project.entry-points."yomkcli.hello.verb"]
world = "hello_pkg.verb:WorldVerb"
```

## 构建与安装

```bash
python3 build_whl.py              # 仅构建 whl（产物 dist/）
python3 build_whl.py --install    # 构建 + 装进当前环境
yomk                              # 无命令参数 → 顶层 help
yomk -h                           # 顶层 help
```

也可直接 `pip install ./cli`。版本号唯一来源：
`cli/yomkcli/cli/_version.py`（pyproject dynamic attr 构建期回落）；
升级/卸载交给 pip（`pip install -U` / `pip uninstall YomkCli`）。

框架包内部的扩展协议细节见 [cli/README.md](cli/README.md)。
