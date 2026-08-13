"""PMV/PPD thermal comfort evaluation based on ISO 7730."""

from __future__ import annotations

import math
from collections import Counter
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib import font_manager, rcParams


PROJECT_ROOT = Path(__file__).resolve().parent
DOCS_DIR = PROJECT_ROOT / "docs"
INPUT_FILE = PROJECT_ROOT / "input_parameters.xlsx"
BATCH_OUTPUT_FILE = DOCS_DIR / "pmv_results.xlsx"
REQUIRED_COLUMNS = ("ta", "tr", "rh", "v", "met", "clo")
RESULT_COLUMNS = ("PMV", "PPD", "comfort_level")


def _configure_chinese_font():
    """Configure a Windows Chinese font for all Matplotlib text."""
    font_candidates = [
        Path(r"C:\Windows\Fonts\Noto Sans SC (TrueType).otf"),
        Path(r"C:\Windows\Fonts\simhei.ttf"),
        Path(r"C:\Windows\Fonts\Deng.ttf"),
    ]
    for font_path in font_candidates:
        if font_path.exists():
            font_manager.fontManager.addfont(str(font_path))
            font_name = font_manager.FontProperties(fname=str(font_path)).get_name()
            rcParams["font.family"] = font_name
            rcParams["axes.unicode_minus"] = False
            return font_name
    rcParams["axes.unicode_minus"] = False
    return None


def _validate_inputs(ta, tr, rh, v, met, clo):
    if not 0 <= rh <= 100:
        raise ValueError("rh must be between 0 and 100 percent")
    if v < 0 or met <= 0 or clo < 0:
        raise ValueError("v must be non-negative, met positive, and clo non-negative")
    for name, value in (("ta", ta), ("tr", tr), ("rh", rh), ("v", v), ("met", met), ("clo", clo)):
        if not math.isfinite(value):
            raise ValueError(f"{name} must be a finite number")


def calc_pmv(ta, tr, rh, v, met, clo):
    """Calculate PMV using the ISO 7730 equation and Newton iteration."""
    _validate_inputs(ta, tr, rh, v, met, clo)
    icl = 0.155 * clo
    m = met * 58.15
    mw = m
    fcl = 1.05 + 0.645 * icl if icl > 0.078 else 1.0 + 1.29 * icl
    pa = rh * 10.0 * math.exp(16.6536 - 4030.183 / (ta + 235.0))
    taa, tra = ta + 273.0, tr + 273.0
    tcla = taa + (35.7 - 0.028 * mw - taa) / (3.5 * (6.45 * icl + 0.1))
    p1 = icl * fcl
    p2, p3, p4 = p1 * 3.96, p1 * 100.0, p1 * taa
    p5 = 308.7 - 0.028 * mw + p2 * (tra / 100.0) ** 4
    xn, xf = tcla / 100.0, tcla / 50.0

    for _ in range(150):
        xf = (xf + xn) / 2.0
        hcn = 12.1 * math.sqrt(v)
        hcf = 2.38 * abs(100.0 * xf - taa) ** 0.25
        hc = max(hcn, hcf)
        xn_next = (p5 + p4 * hc - p2 * xn**4) / (100.0 + p3 * hc)
        if abs(xn_next - xn) <= 0.00015:
            xn = xn_next
            break
        xn = xn_next
    else:
        raise RuntimeError("clothing temperature iteration did not converge")

    tcl = 100.0 * xn - 273.0
    hc = max(12.1 * math.sqrt(v), 2.38 * abs(100.0 * xn - taa) ** 0.25)
    hl1 = 3.05e-3 * (5733.0 - 6.99 * mw - pa)
    hl2 = 0.42 * (mw - 58.15) if mw > 58.15 else 0.0
    hl3 = 1.7e-5 * m * (5867.0 - pa)
    hl4 = 0.0014 * m * (34.0 - ta)
    hl5 = 3.96 * fcl * (xn**4 - (tra / 100.0) ** 4)
    hl6 = fcl * hc * (tcl - ta)
    thermal_load = mw - hl1 - hl2 - hl3 - hl4 - hl5 - hl6
    pmv = (0.303 * math.exp(-0.036 * m) + 0.028) * thermal_load
    return max(-3.0, min(3.0, pmv))


def calc_ppd(pmv):
    """Calculate PPD percentage from PMV."""
    if not math.isfinite(pmv):
        raise ValueError("pmv must be a finite number")
    return 100.0 - 95.0 * math.exp(-0.03353 * pmv**4 - 0.2179 * pmv**2)


def get_comfort_level(pmv):
    """Return the Chinese comfort level label for PMV."""
    if not math.isfinite(pmv):
        raise ValueError("pmv must be a finite number")
    levels = [(-2.5, "-3 \u51b7"), (-1.5, "-2 \u51c9"), (-0.5, "-1 \u5fae\u51c9"),
              (0.5, "0 \u4e2d\u6027"), (1.5, "+1 \u5fae\u6696"), (2.5, "+2 \u6696")]
    for boundary, label in levels:
        if pmv < boundary:
            return label
    return "+3 \u70ed"


def batch_process(input_path, output_path):
    """Process Excel thermal conditions and save PMV/PPD results.

    The input workbook must contain columns named ta, tr, rh, v, met, and clo.
    Invalid rows are retained in the output and marked as ERROR in the three
    result columns, while valid rows continue to be processed.
    """
    try:
        from openpyxl import Workbook, load_workbook
    except ImportError as exc:
        raise ImportError("Excel batch processing requires openpyxl; install requirements.txt") from exc

    input_path = Path(input_path).resolve()
    output_path = Path(output_path).resolve()
    if not input_path.exists():
        raise FileNotFoundError(f"Input Excel file not found: {input_path}")
    if input_path.suffix.lower() != ".xlsx":
        raise ValueError("input_path must be an .xlsx file")

    workbook = load_workbook(input_path, read_only=True, data_only=True)
    worksheet = workbook.active
    rows = worksheet.iter_rows(values_only=True)
    try:
        header = tuple(str(value).strip() if value is not None else "" for value in next(rows))
    except StopIteration as exc:
        workbook.close()
        raise ValueError("Input Excel file is empty") from exc

    missing = [column for column in REQUIRED_COLUMNS if column not in header]
    if missing:
        workbook.close()
        raise ValueError(f"Missing required columns: {', '.join(missing)}")
    column_indexes = {column: header.index(column) for column in REQUIRED_COLUMNS}

    result_rows = [list(header) + list(RESULT_COLUMNS)]
    level_counts = Counter()
    error_count = 0
    total_count = 0
    errors = []

    for excel_row_number, values in enumerate(rows, start=2):
        if not any(value is not None and value != "" for value in values):
            continue
        total_count += 1
        result = ["ERROR", "ERROR", "ERROR"]
        try:
            parameters = {
                column: float(values[column_indexes[column]])
                for column in REQUIRED_COLUMNS
            }
            pmv = calc_pmv(**parameters)
            level = get_comfort_level(pmv)
            result = [pmv, calc_ppd(pmv), level]
            level_counts[level] += 1
        except (IndexError, TypeError, ValueError, OverflowError, RuntimeError) as exc:
            error_count += 1
            errors.append((excel_row_number, str(exc)))
        result_rows.append(list(values) + result)
    workbook.close()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_workbook = Workbook()
    output_worksheet = output_workbook.active
    output_worksheet.title = "PMV Results"
    for row in result_rows:
        output_worksheet.append(row)
    output_workbook.save(output_path)

    print(f"批量处理完成: {output_path}")
    print(f"总样本数: {total_count}")
    print(f"有效样本数: {total_count - error_count}")
    print(f"错误行数: {error_count}")
    valid_count = total_count - error_count
    for level in ("-3 \u51b7", "-2 \u51c9", "-1 \u5fae\u51c9", "0 \u4e2d\u6027", "+1 \u5fae\u6696", "+2 \u6696", "+3 \u70ed"):
        count = level_counts[level]
        percentage = count / valid_count * 100 if valid_count else 0.0
        print(f"{level}: {count} ({percentage:.2f}%)")
    for row_number, message in errors:
        print(f"第 {row_number} 行处理失败: {message}")

    return {
        "total": total_count,
        "valid": total_count - error_count,
        "errors": error_count,
        "level_counts": dict(level_counts),
        "output_path": output_path,
    }


def _find_neutral_temperature(temperatures, pmv_values):
    for t1, t2, p1, p2 in zip(temperatures, temperatures[1:], pmv_values, pmv_values[1:]):
        if p1 == 0:
            return t1
        if p1 * p2 <= 0 and p1 != p2:
            return t1 - p1 * (t2 - t1) / (p2 - p1)
    raise RuntimeError("PMV=0 was not found in the requested temperature range")


def main():
    _configure_chinese_font()
    office = {"ta": 24.0, "tr": 24.0, "rh": 50.0, "v": 0.1, "met": 1.2, "clo": 0.5}
    pmv = calc_pmv(**office)
    print("\u529e\u516c\u5ba4\u5178\u578b\u5de5\u51b5")
    print(f"PMV: {pmv:.3f}")
    print(f"PPD: {calc_ppd(pmv):.2f}%")
    print(f"\u8212\u9002\u7b49\u7ea7: {get_comfort_level(pmv)}")

    temperatures = [20.0 + i * 0.1 for i in range(101)]
    pmv_values = [calc_pmv(t, t, office["rh"], office["v"], office["met"], office["clo"]) for t in temperatures]
    neutral = _find_neutral_temperature(temperatures, pmv_values)
    plt.figure(figsize=(8, 5))
    plt.plot(temperatures, pmv_values, label="PMV", linewidth=2)
    plt.axhline(0, color="gray", linewidth=0.8)
    plt.axvline(neutral, color="tab:red", linestyle="--", linewidth=1.2)
    plt.scatter([neutral], [0], color="tab:red", zorder=3)
    plt.annotate(f"\u4e2d\u6027\u6e29\u5ea6: {neutral:.2f} degC", xy=(neutral, 0),
                 xytext=(neutral + 0.35, 0.55), arrowprops={"arrowstyle": "->"}, color="tab:red")
    plt.xlabel("\u7a7a\u6c14\u6e29\u5ea6 ta (degC)")
    plt.ylabel("PMV")
    plt.title("PMV \u4e0e\u7a7a\u6c14\u6e29\u5ea6\u5173\u7cfb")
    plt.grid(True, alpha=0.3)
    plt.legend()
    plt.tight_layout()
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = DOCS_DIR / "pmv_vs_temperature.png"
    plt.savefig(output_path, dpi=150)
    print(f"\u56fe\u50cf\u5df2\u4fdd\u5b58: {output_path}")
    plt.show(block=False)
    plt.close()

    if INPUT_FILE.exists():
        batch_process(INPUT_FILE, BATCH_OUTPUT_FILE)
    else:
        print(f"未找到批量输入文件，已跳过: {INPUT_FILE}")


if __name__ == "__main__":
    main()
