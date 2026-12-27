# PyLens 真实开源项目评测

## 环境

- Python 3.13.2，Windows 11，单线程 CPU（`numThreads=1` 的解析 + 规则计算均在主线程）
- 工具版本：PyLens 1.0.0
- 评测目标均为通过 pip 安装的真实开源库源码目录（含其自带测试目录），未做手工删改

## 复现命令

将 `<site-packages>` 替换为本机对应 Python 的 `Lib/site-packages` 目录：

```bash
cd pylens
python benchmark/run_benchmark.py \
  --target "openpyxl=<site-packages>/openpyxl" \
  --target "python-docx=<site-packages>/docx" \
  --target "python-pptx=<site-packages>/pptx" \
  --target "Jinja2=<site-packages>/jinja2" \
  --target "Pygments=<site-packages>/pygments" \
  --target "NumPy=<site-packages>/numpy" \
  --target "pandas=<site-packages>/pandas" \
  --full-html-for openpyxl \
  --out benchmark/results
```

评测对象的版本为：openpyxl 3.1.5、python-docx 1.2.0、python-pptx 1.0.2、
Jinja2 3.1.6、Pygments 2.21.0、NumPy 2.4.6、pandas 3.0.3。

## 结果

汇总见 [`results/summary.json`](results/summary.json)，每个项目单独一份 `*.json`。

| 项目 | 文件数 | 总行数 | 函数数 | 问题数 | 平均圈复杂度 | 最大圈复杂度 | 耗时(s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| openpyxl | 190 | 29,137 | 1,339 | 302 | 2.046 | 18 | 2.04 |
| python-docx | 95 | 16,081 | 1,319 | 10 | 1.491 | 7 | 1.07 |
| python-pptx | 101 | 27,830 | 1,881 | 23 | 1.469 | 9 | 1.27 |
| Jinja2 | 25 | 14,425 | 775 | 59 | 2.719 | 43 | 0.82 |
| Pygments | 343 | 128,213 | 937 | 253 | 3.615 | 98 | 5.29 |
| NumPy | 407 | 239,352 | 10,944 | 1,524 | 2.039 | 171 | 15.68 |
| pandas | 1,421 | 634,558 | 28,265 | 1,376 | 1.962 | 66 | 44.95 |

规则命中汇总：P001=1011、P002=349、P003=44、P004=372、P005=1、P006=36、P007=37、
P008=1198、P009=449、P010=44、P011=6，合计 3547。

报告中的统计图表数据来自 `results/summary.json`。
