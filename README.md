# PMV 热舒适计算工具

[![Version](https://img.shields.io/badge/version-v1.1-blue.svg)](https://github.com/yyy2556/pmv-thermal-comfort)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Domain](https://img.shields.io/badge/domain-building%20environmental%20engineering-orange.svg)](https://en.wikipedia.org/wiki/Thermal_comfort)

一个基于 Python 的 PMV-PPD 热舒适评价工具，依据 ISO 7730 标准实现预测平均投票（PMV）和预测不满意百分比（PPD）的计算，并提供 PMV 随空气温度变化的可视化结果。

## 项目定位

PMV（Predicted Mean Vote，预测平均投票）用于估计一组人员对热环境的平均热感觉，取值范围为 -3（冷）到 +3（热）。PPD（Predicted Percentage of Dissatisfied，预测不满意百分比）根据 PMV 估算对当前热环境感到不满意的人员比例。

本工具适用于建筑环境、暖通空调、室内热舒适分析等场景，可用于典型工况评估、参数敏感性分析和基础教学演示。PMV 是群体平均模型，不能替代对具体人员、局部不适和特殊环境的现场评估。

## 技术方案

程序使用 ISO 7730 PMV 热平衡方程，并通过牛顿迭代法求解服装表面温度。输入参数及单位如下：

| 参数 | 含义 | 单位 / 范围 |
| --- | --- | --- |
| `ta` | 空气温度 | ℃ |
| `tr` | 平均辐射温度 | ℃ |
| `rh` | 相对湿度 | %，0~100 |
| `v` | 空气速度 | m/s，非负 |
| `met` | 代谢率，`1 met = 58.15 W/m²` | met，正值 |
| `clo` | 服装热阻，`1 clo = 0.155 m²·K/W` | clo，非负 |

核心函数：

```python
from pmv import calc_pmv, calc_ppd, get_comfort_level

pmv = calc_pmv(24, 24, 50, 0.1, 1.2, 0.5)
ppd = calc_ppd(pmv)
level = get_comfort_level(pmv)
```

舒适等级划分为：

| PMV 区间 | 等级 |
| --- | --- |
| -3 附近 | 冷 |
| -2 附近 | 凉 |
| -1 附近 | 微凉 |
| 0 附近 | 中性 |
| +1 附近 | 微暖 |
| +2 附近 | 暖 |
| +3 附近 | 热 |

## 安装与运行

需要 Python 3.10 或更高版本。依赖项记录在 `requirements.txt` 中：

```bash
pip install -r requirements.txt
python pmv.py
```

脚本运行后会打印典型工况的 PMV、PPD 和舒适等级，并将曲线保存到：

```text
docs/pmv_vs_temperature.png
```

如果项目根目录存在 `input_parameters.xlsx`，脚本会自动执行批量处理，并将结果保存到：

```text
docs/pmv_results.xlsx
```

## 核心结果

办公室典型工况：

```text
ta = 24 ℃
tr = 24 ℃
rh = 50 %
v  = 0.1 m/s
met = 1.2 met
clo = 0.5 clo
```

计算结果：

| 指标 | 结果 |
| --- | --- |
| PMV | -0.21 |
| PPD | 5.94% |
| 舒适等级 | 中性 |

在保持平均辐射温度与空气温度相等、相对湿度 50%、风速 0.1 m/s、代谢率 1.2 met、服装热阻 0.5 clo 的条件下，程序计算 20~30 ℃ 范围内的 PMV 曲线。随着空气温度升高，PMV 总体由负值向正值增加，并在中性温度附近穿过 PMV=0。曲线用于展示温度变化对热感觉的影响，不代表所有人员或所有建筑类型的适用温度范围。

## 批量处理说明

v1.1 支持 Excel 批量输入输出。将 `input_parameters.xlsx` 放在项目根目录，第一行必须包含以下列名：

```text
ta, tr, rh, v, met, clo
```

每行数据都会调用 `calc_pmv()`、`calc_ppd()` 和 `get_comfort_level()`，输出文件会保留原始输入列，并新增：

| 输出列 | 含义 |
| --- | --- |
| `PMV` | 预测平均投票 |
| `PPD` | 预测不满意百分比 |
| `comfort_level` | 舒适等级文字 |

也可以在 Python 中直接调用：

```python
from pmv import batch_process

batch_process("input_parameters.xlsx", "docs/pmv_results.xlsx")
```

程序会打印总样本数、有效样本数、错误行数以及各舒适等级的数量和占比。缺失值、非法数值或不满足参数范围的行会保留在结果文件中，并将三项结果标记为 `ERROR`，不会中断其他行的处理。

## 限制与改进方向

- 当前批量接口支持 `.xlsx`，暂不支持 CSV、`.xls` 或多工作表批量处理。
- 模型采用标准 PMV 假设，未覆盖局部不适、非稳态环境、人体个体差异等因素。
- 当前输出为命令行结果和静态 PNG 图像，尚未提供图形化交互界面。
- 中文字体配置目前优先适配 Windows 路径，跨平台运行时可能需要调整字体候选路径。

## 版本历史

### v1.1

- 新增 `batch_process(input_path, output_path)`；
- 支持读取 `input_parameters.xlsx` 并输出 `docs/pmv_results.xlsx`；
- 新增 PMV、PPD、舒适等级结果列；
- 新增错误行保留、样本统计和舒适等级占比统计；
- 新增 `openpyxl` 依赖声明。

### v1.0

- 完成 ISO 7730 PMV 方程实现；
- 使用牛顿迭代法求解服装表面温度；
- 支持 PMV、PPD 和舒适等级计算；
- 增加办公室典型工况演示；
- 增加 PMV-温度曲线及中性温度标注；
- 输出图片保存至 `docs/pmv_vs_temperature.png`。

## 许可证

本项目采用 [MIT License](LICENSE) 开源许可证。
