# PyLens — 基于 Python AST 的开源项目代码质量静态分析与可视化工具

> 2026 年《开源软件基础》课程大作业（个人独立完成）
>
> 姓名：李琪瑄　学号：20242081560　班级：软件2408
>
> GitHub：[@KangarooLQX](https://github.com/KangarooLQX)　邮箱：lqx2730873840@mail.dlut.edu.cn
>
> 仓库地址：https://github.com/KangarooLQX/pylens

PyLens 是一个**零第三方运行依赖**（仅用 Python 标准库）的命令行工具：它基于 `ast`
模块解析一个开源 Python 项目的全部源码，计算函数级度量指标，运行 11 条代码质量规则，
并生成 JSON / Markdown / 自包含 HTML 仪表盘三种报告。工具还内置了基于 `sys.settrace`
的轻量动态调用追踪器，可与静态分析结果互补。

> 课程要求中的 **`qwerty` 命名**：本项目核心分析器的门面类就定义为 `class qwerty`
> （见 [`pylens/qwerty.py`](pylens/qwerty.py)），CLI 与所有示例都通过它完成分析。
> 项目中的“实体”即为类 `qwerty`，满足“将项目中的某个实体/类/数据库名称设置为 qwerty”。

## 1. 功能特性

- **文件发现与解析**：默认排除 `.git`、`__pycache__`、`venv`、`build` 等目录；遵循 PEP 263
  编码声明；单个文件语法错误不会中断整体分析，错误会记录到报告的 `errors` 中。
- **函数级度量**：圈复杂度（McCabe）、控制流嵌套深度、参数个数、物理行数、文档字符串覆盖率。
- **11 条规则**（文件级 P001–P008 + 项目级 P009–P011）：

| 规则 | 名称 | 级别 | 说明 |
| --- | --- | --- | --- |
| P001 | 函数过长 | warning | 物理行数（含签名）超过 `max_function_lines`，默认 80 |
| P002 | 参数过多 | info | 参数个数超过 `max_parameters`，默认 8（方法不计 `self/cls`） |
| P003 | 嵌套过深 | warning | 控制流嵌套超过 `max_nesting`，默认 5（`elif` 链不重复计数） |
| P004 | 圈复杂度过高 | warning | 超过 `max_complexity`，默认 15 |
| P005 | 裸 except | warning | `except:` 未指定异常类型 |
| P006 | 可变默认参数 | warning | 列表/字典/集合字面量或 `list()/dict()/set()` 作为默认值 |
| P007 | 通配符导入 | warning | `from x import *` |
| P008 | 未使用导入 | info | 模块内从未被引用的导入；`__all__` 再导出、`try/except` 可选导入、`TYPE_CHECKING` 导入会被豁免 |
| P009 | 重复函数 | warning | 忽略局部变量名、参数名与常量后的规范化 AST 哈希相同的函数（跨文件） |
| P010 | 未使用的私有函数 | info | 单下划线开头的模块级函数在全项目无外部引用（自递归不算使用） |
| P011 | 循环导入 | warning | 基于模块导入图 + Tarjan 强连通分量的环检测，支持相对导入 |

- **可配置**：阈值全部可调，可启用/禁用规则，可按最低严重度过滤，可自定义排除模式。
- **三种报告**：JSON（结构化）、Markdown（文本）、HTML（自包含仪表盘，含统计卡片、条形图、
  复杂度 Top 15、可按严重度筛选的问题明细表）。
- **动态追踪**：`pylens trace script.py` 使用 `sys.settrace` 记录函数调用次数并输出 JSON。
- **可扩展**：新增规则只需写一个函数并用 `@file_rule(meta)` 或 `@project_rule(meta)` 注册。

## 2. 项目结构

```
pylens/
├── pylens/                 # 核心包（仅依赖标准库）
│   ├── qwerty.py           # class qwerty：核心分析器门面（课程 qwerty 命名要求）
│   ├── parser.py           # 文件发现、源码读取、AST 解析、导入收集
│   ├── astutils.py         # 圈复杂度、嵌套深度、参数计数、限定名
│   ├── models.py           # Finding / FunctionInfo / ModuleInfo / FileMetrics / ProjectReport
│   ├── detectors/          # 规则实现与注册表
│   │   ├── base.py         # @file_rule / @project_rule 注册机制
│   │   ├── structure.py    # P001–P004
│   │   ├── style.py        # P005–P007
│   │   ├── imports.py      # P008、P011
│   │   ├── duplicates.py   # P009
│   │   └── callgraph.py    # P010
│   ├── report.py           # JSON / Markdown / HTML 渲染
│   ├── tracer.py           # 基于 sys.settrace 的动态调用追踪
│   ├── cli.py              # argparse 命令行入口
│   └── __main__.py         # python -m pylens
├── tests/                  # unittest 测试（124 个用例）
├── benchmark/              # 真实开源项目评测脚本与结果
│   ├── run_benchmark.py
│   └── results/            # 各项目 summary JSON + summary.json
├── docs/                   # 课程报告与报告图表
│   ├── 大作业报告_李琪瑄_20242081560.docx
│   ├── 大作业报告_李琪瑄_20242081560.pdf
│   └── figures/
├── examples/
│   └── report_openpyxl.html  # openpyxl 的 HTML 分析报告样例
├── pyproject.toml
├── LICENSE
└── README.md
```

## 3. 快速开始

要求 Python ≥ 3.10，**无需安装任何第三方包**。

```bash
# 在仓库根目录直接运行（不需要 pip install）
python -m pylens scan .                       # 分析当前项目，生成 pylens-report.html
python -m pylens scan path/to/openpyxl --format html -o report.html
python -m pylens scan path/to/project --format json -o result.json
python -m pylens scan path/to/project --format md -o result.md
python -m pylens scan path/to/project --format json -o r.json --max-complexity 10 --disable P002,P010
python -m pylens scan path/to/project --format json -o r.json --min-severity warning --only P001,P004,P011
python -m pylens list-rules                   # 查看全部规则
python -m pylens trace examples/demo.py -o trace.json   # 动态追踪
```

也可以安装为命令（可选）：

```bash
pip install -e .
pylens scan path/to/project --format html -o report.html
```

### Python API

```python
from pylens import qwerty

report = qwerty("path/to/project").analyze()
print(report.file_count, report.function_count, len(report.findings))
print(report.summary_dict())

from pylens.report import render_html
open("report.html", "w", encoding="utf-8").write(render_html(report))
```

### 主要命令行参数（`scan`）

| 参数 | 说明 |
| --- | --- |
| `--format {html,json,md}` | 报告格式，默认 `html` |
| `-o, --output PATH` | 输出路径；省略时 html 写入 `pylens-report.html`，其它打印到标准输出 |
| `--exclude PATTERN` | 追加排除模式（glob），可重复 |
| `--disable P002,P010` | 禁用规则 |
| `--only P001,P004` | 只启用指定规则 |
| `--min-severity {info,warning,error}` | 最低严重度，默认 `info` |
| `--max-complexity / --max-function-lines / --max-nesting / --max-parameters / --min-duplicate-statements` | 自定义阈值 |

## 4. 真实开源项目评测

在 7 个真实开源 Python 项目上运行（Python 3.13.2，Windows 11，单线程 CPU），全部为实际输出：

| 项目 | 版本 | 文件数 | 总行数 | 函数数 | 问题数 | 平均圈复杂度 | 最大圈复杂度 | 耗时(s) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| openpyxl | 3.1.5 | 190 | 29,137 | 1,339 | 302 | 2.05 | 18 | 2.04 |
| python-docx | 1.2.0 | 95 | 16,081 | 1,319 | 10 | 1.49 | 7 | 1.07 |
| python-pptx | 1.0.2 | 101 | 27,830 | 1,881 | 23 | 1.47 | 9 | 1.27 |
| Jinja2 | 3.1.6 | 25 | 14,425 | 775 | 59 | 2.72 | 43 | 0.82 |
| Pygments | 2.21.0 | 343 | 128,213 | 937 | 253 | 3.62 | 98 | 5.29 |
| NumPy | 2.4.6 | 407 | 239,352 | 10,944 | 1,524 | 2.04 | 171 | 15.68 |
| pandas | 3.0.3 | 1,421 | 634,558 | 28,265 | 1,376 | 1.96 | 66 | 44.95 |
| **合计** |  | **2,582** | **1,089,596** | **45,460** | **3,547** |  |  | **71.12** |

- 合计约 109 万行代码、4.5 万个函数，单线程约 71 秒，平均约 **1.5 万行/秒**；
- 各项目问题密度与规则分布见 [docs/figures/](docs/figures/) 与报告正文第 6 章；
- 完整复现命令见 [benchmark/README.md](benchmark/README.md)（脚本接受任意 `name=path` 目标）。

> 说明：静态规则会存在误报（例如大型项目中的再导出导入、动态调用/框架回调等），
> 报告中的数字用于横向对比和定位人工复核目标，而非缺陷定论。工具对有争议的规则
> 统一给出 `info` 或 `warning` 级别并附带修复建议。

## 5. 测试

```bash
python -m unittest discover -s tests -t . -v
```

共 **124** 个 unittest 用例，覆盖：复杂度/嵌套/参数的边界计算、11 条规则的命中与不命中、
解析失败容错、阈值与规则开关、三种报告渲染与 HTML 转义、CLI 与动态追踪。

## 6. 设计要点

- **数据流**：`discover_python_files → build_module_info → 文件级规则 → 项目级规则 → 过滤/排序 → ProjectReport → 渲染`。
- **规则注册表**：文件级/项目级规则分别用装饰器注册到 `FILE_RULES` / `PROJECT_RULES`，新增规则无需修改核心流程（开闭原则）。
- **复杂度口径**：基础 1；`if/for/async for/while/except/if 表达式` 各 +1；布尔运算每多一个操作数 +1；
  推导式每个 `if` +1；`match` 每个 `case` +1；嵌套函数/类单独统计，不计入外层。
- **重复检测**：收集函数局部绑定名（参数、赋值、循环目标等），把局部名归一为占位符、常量归一为类型占位符，
  去掉文档字符串后对 AST dump 做 SHA-1；要求语句数 ≥ 4 且 dump 长度 ≥ 100，以降低误报。
- **循环导入**：仅在模块级收集导入（跳过函数内导入和 `TYPE_CHECKING` 块），解析相对导入后建图，Tarjan 求强连通分量并还原一条具体环路径。
- **动态追踪**：全局 trace 函数只处理 `call` 事件并返回 `None`（不记录行事件），记录 `(文件, qualname, 首行)` 的调用次数。

## 7. 已知限制

- 只做静态语法层面分析，不做跨过程数据流分析，无法识别 `getattr`/反射/框架自动注册的调用；
- P008 对再导出、条件导入采用保守豁免策略，仍可能有误报；
- P009 只检测结构与常量类型相同、局部名可不同的函数（Type-II 克隆），不做语句级滑动窗口查重；
- P007 只覆盖 `from x import *`，不覆盖 `importlib` 动态导入；
- 动态追踪会执行被追踪脚本，只应在可信代码上使用。

## 8. 参考与许可证

- Python 官方文档 `ast`、`sys.settrace`、`tokenize`；
- T. J. McCabe, *A Complexity Measure*, IEEE TSE, 1976；
- M. Fowler, *Refactoring*（代码异味相关章节）；
- 开源项目：pylint、pyflakes、radon、flake8、libcst 的设计思路（仅借鉴思想，本工具代码为独立实现）；
- 许可证：MIT（见 [LICENSE](LICENSE)）。

**作者**：李琪瑄（20242081560，软件2408）　**GitHub**：[@KangarooLQX](https://github.com/KangarooLQX)　**课程**：2026 开源软件基础　**完成日期**：2026 年 12 月
