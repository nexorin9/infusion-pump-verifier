"""
CLI 主程序单元测试
"""

import pytest
import json
import sys
import os
from io import StringIO
from pathlib import Path

# 添加 src 到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.cli import (
    format_diff_item_text,
    format_summary_text,
    format_json_output,
    run_verification,
    Colors
)
from src.engines.diff_detection_rules import DiffItem, DiffType, DiffSeverity
from src.data_adapters.pump_schema import PumpEventSchema
from src.data_adapters.his_schema import HisMedicationSchema
from datetime import datetime


class TestCLIFormatting:
    """CLI 格式化输出测试"""

    def test_colors_supported(self):
        """测试颜色支持检测"""
        # 基本上应该能返回布尔值
        result = Colors.supported()
        assert isinstance(result, bool)

    def test_format_diff_item_text(self):
        """测试差异条目文本格式化"""
        # 创建测试数据
        pump_event = PumpEventSchema(
            pump_id="PUMP-001",
            patient_id="P20240001",
            patient_name="张三",
            bed_id="ICU-01-01",
            medication_name="生理盐水",
            concentration="0.9%",
            start_time=datetime(2024, 1, 15, 8, 0, 0),
            end_time=datetime(2024, 1, 15, 10, 0, 0),
            preset_total_volume=500.0,
            pause_events=[],
            rate_change_events=[],
            actual_infused_volume=480.0,
            alert_events=[]
        )

        diff_item = DiffItem(
            diff_type=DiffType.TYPE_A_PUMP_ONLY,
            severity=DiffSeverity.WARNING,
            pump_event=pump_event,
            his_record=None,
            details="泵记录在HIS中未找到对应记账记录"
        )

        result = format_diff_item_text(diff_item, 1)
        assert "P20240001" in result
        assert "张三" in result
        assert "ICU-01-01" in result
        assert "生理盐水" in result
        assert "WARNING" in result
        assert "泵有记录 - HIS无记账" in result

    def test_format_diff_item_text_no_data(self):
        """测试无数据时的差异格式化"""
        diff_item = DiffItem(
            diff_type=DiffType.TYPE_C_DOSAGE_MISMATCH,
            severity=DiffSeverity.INFO,
            pump_event=None,
            his_record=None,
            details="测试详情"
        )

        result = format_diff_item_text(diff_item, 1)
        assert "N/A" in result
        assert "剂量不一致" in result

    def test_format_json_output(self):
        """测试 JSON 输出格式化"""
        from src.engines.time_alignment_engine import AlignmentResult, AlignmentPair

        # 创建最小测试数据
        pump_event = PumpEventSchema(
            pump_id="PUMP-001",
            patient_id="P20240001",
            patient_name="张三",
            bed_id="ICU-01-01",
            medication_name="生理盐水",
            concentration="0.9%",
            start_time=datetime(2024, 1, 15, 8, 0, 0),
            end_time=datetime(2024, 1, 15, 10, 0, 0),
            preset_total_volume=500.0,
            pause_events=[],
            rate_change_events=[],
            actual_infused_volume=480.0,
            alert_events=[]
        )

        his_record = HisMedicationSchema(
            order_id="ORD001",
            patient_id="P20240001",
            patient_name="张三",
            bed_id="ICU-01-01",
            medication_name="生理盐水",
            dosage=500.0,
            dosage_unit="ml",
            route="静脉滴注",
            order_time=datetime(2024, 1, 15, 8, 0, 0),
            start_time=datetime(2024, 1, 15, 8, 5, 0),
            end_time=datetime(2024, 1, 15, 10, 0, 0),
            actual_volume=480.0,
            nurse_id="N001",
            nurse_name="李护士",
            execution_status="completed"
        )

        alignment_result = AlignmentResult(
            matched_pairs=[
                AlignmentPair(pump_event, his_record, time_diff_minutes=5.0)
            ],
            unmatched_pumps=[],
            unmatched_his=[],
            total_pump_records=1,
            total_his_records=1
        )

        diff_items = [
            DiffItem(
                diff_type=DiffType.TYPE_D_TIME_MISMATCH,
                severity=DiffSeverity.INFO,
                pump_event=pump_event,
                his_record=his_record,
                details="时间差5分钟"
            )
        ]

        result = format_json_output(alignment_result, diff_items, 15, 10.0)

        assert "report_time" in result
        assert "statistics" in result
        assert result["statistics"]["total_pump_records"] == 1
        assert result["statistics"]["matched_pairs"] == 1
        assert result["diff_summary"]["by_type"]["D"] == 1
        assert len(result["diff_items"]) == 1


class TestCLIIntegration:
    """CLI 集成测试"""

    @pytest.fixture
    def sample_data_dir(self):
        """示例数据目录"""
        return Path(__file__).parent.parent / "data" / "samples"

    def test_run_verification_with_sample_data(self, sample_data_dir):
        """使用示例数据运行完整核验"""
        pump_data = sample_data_dir / "pump_events.json"
        his_data = sample_data_dir / "his_records.json"

        if not pump_data.exists() or not his_data.exists():
            pytest.skip("示例数据文件不存在")

        # 捕获输出
        exit_code = run_verification(
            pump_data_path=str(pump_data),
            his_data_path=str(his_data),
            time_window=15,
            dosage_threshold=10.0,
            output_format="text",
            verbose=False
        )

        # 应该返回 0（无差异）或 1（有差异），而不是 2（错误）
        assert exit_code in [0, 1]

    def test_run_verification_with_json_output(self, sample_data_dir):
        """测试 JSON 格式输出"""
        pump_data = sample_data_dir / "pump_events.json"
        his_data = sample_data_dir / "his_records.json"

        if not pump_data.exists() or not his_data.exists():
            pytest.skip("示例数据文件不存在")

        # 捕获 stdout
        old_stdout = sys.stdout
        sys.stdout = StringIO()

        exit_code = run_verification(
            pump_data_path=str(pump_data),
            his_data_path=str(his_data),
            time_window=15,
            dosage_threshold=10.0,
            output_format="json",
            verbose=False
        )

        output = sys.stdout.getvalue()
        sys.stdout = old_stdout

        # 解析 JSON 输出
        result = json.loads(output)
        assert "report_time" in result
        assert "statistics" in result
        assert "diff_summary" in result
        assert "diff_items" in result

    def test_run_verification_file_not_found(self):
        """测试文件不存在时的错误处理"""
        exit_code = run_verification(
            pump_data_path="nonexistent_pump.json",
            his_data_path="nonexistent_his.json",
            time_window=15,
            dosage_threshold=10.0,
            output_format="text",
            verbose=False
        )

        assert exit_code == 2  # 错误状态

    def test_run_verification_verbose_mode(self, sample_data_dir):
        """测试 verbose 模式"""
        pump_data = sample_data_dir / "pump_events.json"
        his_data = sample_data_dir / "his_records.json"

        if not pump_data.exists() or not his_data.exists():
            pytest.skip("示例数据文件不存在")

        # 捕获 stdout
        old_stdout = sys.stdout
        sys.stdout = StringIO()

        exit_code = run_verification(
            pump_data_path=str(pump_data),
            his_data_path=str(his_data),
            time_window=15,
            dosage_threshold=10.0,
            output_format="text",
            verbose=True
        )

        output = sys.stdout.getvalue()
        sys.stdout = old_stdout

        # verbose 模式应该包含加载信息
        assert "正在加载泵数据" in output
        assert "正在加载HIS数据" in output
        assert "正在进行时间轴对齐" in output
        assert "检测到" in output


if __name__ == "__main__":
    pytest.main([__file__, "-v"])