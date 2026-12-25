# cli/ — yomkcli 框架包

打包面三件套与框架源码：

- `pyproject.toml` — 打包声明：console script `yomk`、dynamic version、
  `py.typed` 打包（PEP 561，类型面由源码内联标注承载）
- `setup.cfg` — setuptools 命令配置：构建中间产物隔离到仓库根
  `build/cli/` 子目录（`build/` 为多项目共享根，一包一子目录）
- `setup.py` — 薄 hook：预建隔离目录（`egg_info` 不自建 `egg_base`，
  目录缺失会直接报错）
- `yomkcli/cli/` — 框架源码（协议 + 分发器）

命令插件为独立项目（如本仓 `doctor/`），经 `yomkcli.command` entry
point 注册进宿主、以 pip 依赖声明宿主分发。

## 模块

- `contract.py` — 命令扩展协议：`CommandExtension` / `VerbExtension`
  两级扩展点基类
- `main.py` — 分发器：`setup_stdio`（stdio 统一 UTF-8）、
  `_load_extensions`（枚举 entry_points group 并实例化扩展，坏插件警告
  跳过）、`main`（挂子解析器后交 argparse 分发）
- `_version.py` — 版本号唯一来源（`__version__` 常量，pyproject
  dynamic attr 构建期回落）

## 扩展行为细节

- `NAME` 由分发器从 entry point 名自动注入，实现方无需关心
- `add_arguments` 的 `argv` 关键字参数：分发器透传原始参数，供需要窥视
  原始参数的一级命令使用（`VerbExtension.add_arguments` 无此参数）
- 空注册表（未装任何命令插件）：`-h` / `--help` 照常响应顶层 help，
  其余调用报引导性错误
- `main` 返回值即退出码（`None` 按 0 处理）
