"""
输液泵给药记录交叉核验系统 - CLI 主程序
命令行接口：加载泵数据、HIS数据，进行时间轴对齐和差异检测，输出对账台账
"""

import argparse
import json
import sys
from datetime import datetime
from typing import List, Optional

from .data_adapters.pump_adapter import PumpAdapter
from .data_adapters.his_adapter import HisAdapter
from .engines.time_alignment_engine import TimeAlignmentEngine, AlignmentResult
from .engines.diff_detection_rules import DiffDetectionEngine, DiffItem, DiffType, DiffSeverity
from .output.report_generator import generate_html_report


class Colors:
    """终端颜色输出"""
    RED = "\033[91m"
    YELLOW = "\033[93m"
    GREEN = "\033[92m"
    BLUE = "\033[94m"
    BOLD = "\033[1m"
    RESET = "\033[0m"

    @classmethod
    def supported(cls) -> bool:
        """检查终端是否支持颜色"""
        return sys.stdout.isatty()


def colored(text: str, color: str) -> str:
    """为文本添加颜色"""
    if Colors.supported():
        return f"{color}{text}{Colors.RESET}"
    return text


def format_diff_item_text(diff_item: DiffItem, index: int) -> str:
    """将差异条目格式化为文本"""
    # 严重级别图标和颜色
    severity_icon = {
        DiffSeverity.CRITICAL: "🔴",
        DiffSeverity.WARNING: "🟡",
        DiffSeverity.INFO: "🔵"
    }
    severity_color = {
        DiffSeverity.CRITICAL: Colors.RED,
        DiffSeverity.WARNING: Colors.YELLOW,
        DiffSeverity.INFO: Colors.BLUE
    }

    icon = severity_icon.get(diff_item.severity, "⚪")
    sev_color = severity_color.get(diff_item.severity, "")

    # 基本信息
    if diff_item.pump_event:
        patient_id = diff_item.pump_event.patient_id
        patient_name = diff_item.pump_event.patient_name
        bed_id = diff_item.pump_event.bed_id
        medication = diff_item.pump_event.medication_name
        pump_id = diff_item.pump_event.pump_id
    elif diff_item.his_record:
        patient_id = diff_item.his_record.patient_id
        patient_name = diff_item.his_record.patient_name
        bed_id = diff_item.his_record.bed_id
        medication = diff_item.his_record.medication_name
        pump_id = "N/A"
    else:
        patient_id = patient_name = bed_id = medication = pump_id = "N/A"

    # 类型说明
    type_desc = {
        DiffType.TYPE_A_PUMP_ONLY: "泵有记录 - HIS无记账",
        DiffType.TYPE_B_HIS_ONLY: "HIS有记账 - 泵无记录",
        DiffType.TYPE_C_DOSAGE_MISMATCH: "剂量不一致",
        DiffType.TYPE_D_TIME_MISMATCH: "时间不一致"
    }
    type_text = type_desc.get(diff_item.diff_type, "未知类型")

    lines = [
        "",
        colored(f"{'─' * 60}", Colors.BLUE),
        colored(f"  [{index}] {icon} {type_text} ({diff_item.diff_type.value}类)", sev_color),
        colored(f"{'─' * 60}", Colors.BLUE),
        f"  患者ID: {patient_id}  姓名: {patient_name}  床号: {bed_id}",
        f"  药品: {medication}  泵ID: {pump_id}",
        f"  严重级别: {colored(diff_item.severity.value.upper(), sev_color)}",
        f"  差异详情: {diff_item.details}",
    ]

    # 额外信息
    if diff_item.pump_event and diff_item.diff_type in [DiffType.TYPE_C_DOSAGE_MISMATCH, DiffType.TYPE_D_TIME_MISMATCH]:
        his = diff_item.his_record
        if his:
            lines.append(f"  HIS记录:")
            lines.append(f"    剂量: {his.dosage} {his.dosage_unit}  实际体积: {his.actual_volume}")
            lines.append(f"    开始时间: {his.start_time.strftime('%Y-%m-%d %H:%M')}")

    return "\n".join(lines)


def format_summary_text(
    alignment_result: AlignmentResult,
    diff_items: List[DiffItem],
    time_window: int,
    dosage_threshold: float
) -> str:
    """格式化汇总信息"""
    # 统计
    total_diffs = len(diff_items)
    type_counts = {dt.value: 0 for dt in DiffType}
    severity_counts = {ds.value: 0 for ds in DiffSeverity}

    for item in diff_items:
        type_counts[item.diff_type.value] += 1
        severity_counts[item.severity.value] += 1

    lines = [
        "",
        colored("=" * 60, Colors.BOLD + Colors.BLUE),
        colored("  输液泵给药记录交叉核验报告", Colors.BOLD),
        colored("=" * 60, Colors.BOLD + Colors.BLUE),
        f"  生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"  时间窗容差: {time_window} 分钟",
        f"  剂量差异阈值: {dosage_threshold} ml",
        "",
        colored("─" * 60, Colors.BLUE),
        colored("  数据统计", Colors.BOLD),
        colored("─" * 60, Colors.BLUE),
        f"  泵记录总数: {alignment_result.total_pump_records}",
        f"  HIS记录总数: {alignment_result.total_his_records}",
        f"  成功配对: {len(alignment_result.matched_pairs)}",
        f"  泵有记录HIS无匹配: {len(alignment_result.unmatched_pumps)} (A类差异)",
        f"  HIS有记录泵无匹配: {len(alignment_result.unmatched_his)} (B类差异)",
        "",
        colored("─" * 60, Colors.BLUE),
        colored("  差异检测结果", Colors.BOLD),
        colored("─" * 60, Colors.BLUE),
        f"  差异总数: {total_diffs}",
        "",
        "  按类型:",
        f"    A类（泵有HIS无）: {colored(str(type_counts['A']), Colors.RED if type_counts['A'] > 0 else Colors.GREEN)}",
        f"    B类（HIS有泵无）: {colored(str(type_counts['B']), Colors.RED if type_counts['B'] > 0 else Colors.GREEN)}",
        f"    C类（剂量不一致）: {colored(str(type_counts['C']), Colors.YELLOW if type_counts['C'] > 0 else Colors.GREEN)}",
        f"    D类（时间不一致）: {colored(str(type_counts['D']), Colors.YELLOW if type_counts['D'] > 0 else Colors.GREEN)}",
        "",
        "  按严重级别:",
        f"    严重（critical）: {colored(str(severity_counts['critical']), Colors.RED if severity_counts['critical'] > 0 else Colors.GREEN)}",
        f"    警告（warning）: {colored(str(severity_counts['warning']), Colors.YELLOW if severity_counts['warning'] > 0 else Colors.GREEN)}",
        f"    提示（info）: {colored(str(severity_counts['info']), Colors.BLUE if severity_counts['info'] > 0 else Colors.GREEN)}",
        "",
        colored("=" * 60, Colors.BOLD + Colors.BLUE),
    ]

    return "\n".join(lines)


def format_diff_list_text(diff_items: List[DiffItem]) -> str:
    """格式化差异列表"""
    if not diff_items:
        return colored("\n  未检测到差异\n", Colors.GREEN + Colors.BOLD)

    lines = [
        "",
        colored("─" * 60, Colors.BLUE),
        colored("  差异明细列表", Colors.BOLD),
        colored("─" * 60, Colors.BLUE),
    ]

    # 按严重级别排序
    sorted_items = sorted(
        diff_items,
        key=lambda x: (
            [DiffSeverity.CRITICAL, DiffSeverity.WARNING, DiffSeverity.INFO].index(x.severity),
            [DiffType.TYPE_A_PUMP_ONLY, DiffType.TYPE_B_HIS_ONLY, DiffType.TYPE_C_DOSAGE_MISMATCH, DiffType.TYPE_D_TIME_MISMATCH].index(x.diff_type)
        )
    )

    for idx, item in enumerate(sorted_items, 1):
        lines.append(format_diff_item_text(item, idx))

    return "\n".join(lines)


def format_json_output(
    alignment_result: AlignmentResult,
    diff_items: List[DiffItem],
    time_window: int,
    dosage_threshold: float
) -> dict:
    """格式化为 JSON 输出"""
    return {
        "report_time": datetime.now().isoformat(),
        "config": {
            "time_window_minutes": time_window,
            "dosage_threshold_ml": dosage_threshold
        },
        "statistics": {
            "total_pump_records": alignment_result.total_pump_records,
            "total_his_records": alignment_result.total_his_records,
            "matched_pairs": len(alignment_result.matched_pairs),
            "unmatched_pumps": len(alignment_result.unmatched_pumps),
            "unmatched_his": len(alignment_result.unmatched_his),
            "total_diffs": len(diff_items)
        },
        "diff_summary": {
            "by_type": {
                "A": sum(1 for i in diff_items if i.diff_type == DiffType.TYPE_A_PUMP_ONLY),
                "B": sum(1 for i in diff_items if i.diff_type == DiffType.TYPE_B_HIS_ONLY),
                "C": sum(1 for i in diff_items if i.diff_type == DiffType.TYPE_C_DOSAGE_MISMATCH),
                "D": sum(1 for i in diff_items if i.diff_type == DiffType.TYPE_D_TIME_MISMATCH),
            },
            "by_severity": {
                "critical": sum(1 for i in diff_items if i.severity == DiffSeverity.CRITICAL),
                "warning": sum(1 for i in diff_items if i.severity == DiffSeverity.WARNING),
                "info": sum(1 for i in diff_items if i.severity == DiffSeverity.INFO),
            }
        },
        "diff_items": [item.to_dict() for item in diff_items]
    }


def run_verification(
    pump_data_path: str,
    his_data_path: str,
    time_window: int = 15,
    dosage_threshold: float = 10.0,
    output_format: str = "text",
    output_html: Optional[str] = None,
    include_llm_descriptions: bool = False,
    verbose: bool = False
) -> int:
    """运行核验流程

    Returns:
        0: 成功，1: 警告（有差异），2: 错误
    """
    try:
        # 1. 加载泵数据
        if verbose:
            print(f"正在加载泵数据: {pump_data_path}")
        pump_adapter = PumpAdapter()
        try:
            pump_events = pump_adapter.load_from_json(pump_data_path)
        except Exception as e:
            print(f"错误: 加载泵数据失败 - {e}", file=sys.stderr)
            return 2

        if verbose:
            print(f"成功加载 {len(pump_events)} 条泵记录")

        # 2. 加载 HIS 数据
        if verbose:
            print(f"正在加载HIS数据: {his_data_path}")
        his_adapter = HisAdapter()
        try:
            his_records = his_adapter.load_from_json(his_data_path)
        except Exception as e:
            print(f"错误: 加载HIS数据失败 - {e}", file=sys.stderr)
            return 2

        if verbose:
            print(f"成功加载 {len(his_records)} 条HIS记录")

        # 3. 时间轴对齐
        if verbose:
            print(f"正在进行时间轴对齐 (时间窗: {time_window}分钟)...")
        alignment_engine = TimeAlignmentEngine(time_window_minutes=time_window)
        alignment_result = alignment_engine.align(pump_events, his_records)

        if verbose:
            print(f"对齐完成: {len(alignment_result.matched_pairs)} 配对, "
                  f"{len(alignment_result.unmatched_pumps)} 泵多余, "
                  f"{len(alignment_result.unmatched_his)} HIS多余")

        # 4. 差异检测
        if verbose:
            print("正在进行差异检测...")
        diff_engine = DiffDetectionEngine(
            dosage_threshold_ml=dosage_threshold,
            time_threshold_minutes=time_window
        )
        diff_items = diff_engine.detect(alignment_result)

        if verbose:
            print(f"检测到 {len(diff_items)} 条差异")

        # 5. 生成 HTML 报告（如需要）
        if output_html:
            if verbose:
                print(f"正在生成 HTML 报告: {output_html}")
            try:
                # 将事件转换为字典格式
                pump_data = [e.model_dump(mode='json') if hasattr(e, 'model_dump') else e for e in pump_events]
                his_data = [r.model_dump(mode='json') if hasattr(r, 'model_dump') else r for r in his_records]

                generate_html_report(
                    diff_items=diff_items,
                    pump_data=pump_data,
                    his_data=his_data,
                    output_path=output_html,
                    include_llm_descriptions=include_llm_descriptions,
                    llm_descriptions=None
                )
                if verbose:
                    print(f"HTML 报告已生成: {output_html}")
            except Exception as e:
                print(f"警告: 生成 HTML 报告失败 - {e}", file=sys.stderr)
                if verbose:
                    import traceback
                    traceback.print_exc()

        # 6. 输出结果
        if output_format == "json":
            output = format_json_output(
                alignment_result, diff_items, time_window, dosage_threshold
            )
            print(json.dumps(output, ensure_ascii=False, indent=2, default=str))
        else:  # text format
            summary = format_summary_text(
                alignment_result, diff_items, time_window, dosage_threshold
            )
            print(summary)

            diff_list = format_diff_list_text(diff_items)
            print(diff_list)

        # 返回状态
        if diff_items:
            critical_count = sum(1 for i in diff_items if i.severity == DiffSeverity.CRITICAL)
            if critical_count > 0:
                return 1  # 有严重问题
            return 1  # 有差异
        return 0  # 无差异

    except Exception as e:
        print(f"错误: 核验流程异常 - {e}", file=sys.stderr)
        if verbose:
            import traceback
            traceback.print_exc()
        return 2


def main():
    """CLI 主入口"""
    parser = argparse.ArgumentParser(
        description="输液泵给药记录交叉核验系统",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  # 基本用法
  python -m src.cli --pump-data data/samples/pump_events.json --his-data data/samples/his_records.json

  # 指定时间窗和剂量阈值
  python -m src.cli --pump-data pump.json --his-data his.json --time-window 20 --dosage-threshold 15

  # 输出 JSON 格式
  python -m src.cli --pump-data pump.json --his-data his.json --output-format json

  # 详细输出
  python -m src.cli --pump-data pump.json --his-data his.json --verbose
        """
    )

    parser.add_argument(
        "--pump-data",
        required=True,
        help="输液泵数据文件路径 (JSON 格式)"
    )

    parser.add_argument(
        "--his-data",
        required=True,
        help="HIS给药记录数据文件路径 (JSON 格式)"
    )

    parser.add_argument(
        "--time-window",
        type=int,
        default=15,
        help="时间窗容差（分钟），默认 15 分钟"
    )

    parser.add_argument(
        "--dosage-threshold",
        type=float,
        default=10.0,
        help="剂量差异阈值（ml），默认 10 ml"
    )

    parser.add_argument(
        "--output-format",
        choices=["text", "json"],
        default="text",
        help="输出格式，默认 text"
    )

    parser.add_argument(
        "--verbose",
        action="store_true",
        help="显示详细过程信息"
    )

    parser.add_argument(
        "--output-html",
        type=str,
        default=None,
        help="输出 HTML 报告文件路径"
    )

    parser.add_argument(
        "--include-llm-descriptions",
        action="store_true",
        help="在 HTML 报告中包含 LLM 生成的差异说明文草稿（需要 Ollama 服务）"
    )

    args = parser.parse_args()

    # 运行核验
    exit_code = run_verification(
        pump_data_path=args.pump_data,
        his_data_path=args.his_data,
        time_window=args.time_window,
        dosage_threshold=args.dosage_threshold,
        output_format=args.output_format,
        output_html=args.output_html,
        include_llm_descriptions=args.include_llm_descriptions,
        verbose=args.verbose
    )

    sys.exit(exit_code)


if __name__ == "__main__":
    main()