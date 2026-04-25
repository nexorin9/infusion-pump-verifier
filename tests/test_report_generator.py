"""
HTML 报告生成器单元测试
"""

import pytest
import json
import sys
import os
from pathlib import Path
from datetime import datetime

# 添加 src 到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.output.report_generator import HtmlReportGenerator, generate_html_report
from src.engines.diff_detection_rules import DiffItem, DiffType, DiffSeverity
from src.data_adapters.pump_schema import PumpEventSchema
from src.data_adapters.his_schema import HisMedicationSchema


class TestHtmlReportGenerator:
    """HTML 报告生成器测试"""

    @pytest.fixture
    def temp_output_dir(self, tmp_path):
        """临时输出目录"""
        return tmp_path

    @pytest.fixture
    def sample_diff_items(self):
        """示例差异条目"""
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

        return [
            DiffItem(
                diff_type=DiffType.TYPE_A_PUMP_ONLY,
                severity=DiffSeverity.WARNING,
                pump_event=pump_event,
                his_record=None,
                details="泵记录在HIS中未找到对应记账记录"
            ),
            DiffItem(
                diff_type=DiffType.TYPE_C_DOSAGE_MISMATCH,
                severity=DiffSeverity.INFO,
                pump_event=pump_event,
                his_record=his_record,
                details="配对成功但剂量差异 15.0ml 超过阈值 10.0ml"
            )
        ]

    @pytest.fixture
    def sample_pump_data(self):
        """示例输液泵数据"""
        return [
            {
                "pump_id": "PUMP-001",
                "patient_id": "P20240001",
                "patient_name": "张三",
                "bed_id": "ICU-01-01",
                "medication_name": "生理盐水",
                "concentration": "0.9%",
                "start_time": "2024-01-15T08:00:00",
                "end_time": "2024-01-15T10:00:00",
                "preset_total_volume": 500.0,
                "pause_events": [],
                "rate_change_events": [],
                "actual_infused_volume": 480.0,
                "alert_events": []
            }
        ]

    @pytest.fixture
    def sample_his_data(self):
        """示例 HIS 数据"""
        return [
            {
                "order_id": "ORD001",
                "patient_id": "P20240001",
                "patient_name": "张三",
                "bed_id": "ICU-01-01",
                "medication_name": "生理盐水",
                "dosage": 500.0,
                "dosage_unit": "ml",
                "route": "静脉滴注",
                "order_time": "2024-01-15T08:00:00",
                "start_time": "2024-01-15T08:05:00",
                "end_time": "2024-01-15T10:00:00",
                "actual_volume": 480.0,
                "nurse_id": "N001",
                "nurse_name": "李护士",
                "execution_status": "completed"
            }
        ]

    def test_generate_basic_report(
        self, temp_output_dir, sample_diff_items, sample_pump_data, sample_his_data
    ):
        """测试生成基本 HTML 报告"""
        output_path = temp_output_dir / "test_report.html"

        generator = HtmlReportGenerator()
        result_path = generator.generate(
            diff_items=sample_diff_items,
            pump_data=sample_pump_data,
            his_data=sample_his_data,
            output_path=str(output_path)
        )

        assert output_path.exists()
        assert result_path == str(output_path)

        # 验证 HTML 内容
        content = output_path.read_text(encoding="utf-8")
        assert "<!DOCTYPE html>" in content
        assert "输液泵给药记录交叉核验报告" in content
        assert "差异台账明细" in content
        assert "甘特图时间线" in content

    def test_generate_report_with_llm_descriptions(
        self, temp_output_dir, sample_diff_items, sample_pump_data, sample_his_data
    ):
        """测试生成带 LLM 说明文的报告"""
        output_path = temp_output_dir / "test_report_with_llm.html"

        llm_descriptions = {
            "diff_0": "【待核查】泵记录显示患者张三于2024-01-15开始接受生理盐水输液治疗，实际输注480ml，但系统未查询到对应HIS记账记录。",
            "diff_1": "【待核查】患者张三的生理盐水输注记录存在剂量差异：泵记录实际输注480ml，HIS记录剂量500ml，差异约20ml。"
        }

        generator = HtmlReportGenerator()
        result_path = generator.generate(
            diff_items=sample_diff_items,
            pump_data=sample_pump_data,
            his_data=sample_his_data,
            output_path=str(output_path),
            include_llm_descriptions=True,
            llm_descriptions=llm_descriptions
        )

        assert output_path.exists()

        # 验证 LLM 说明文被嵌入
        content = output_path.read_text(encoding="utf-8")
        assert "待核查" in content

    def test_report_contains_statistics(
        self, temp_output_dir, sample_diff_items, sample_pump_data, sample_his_data
    ):
        """测试报告包含正确的统计数据"""
        output_path = temp_output_dir / "test_report_stats.html"

        generator = HtmlReportGenerator()
        generator.generate(
            diff_items=sample_diff_items,
            pump_data=sample_pump_data,
            his_data=sample_his_data,
            output_path=str(output_path)
        )

        content = output_path.read_text(encoding="utf-8")

        # 验证统计信息
        assert "A类差异" in content
        assert "B类差异" in content
        assert "C类差异" in content
        assert "D类差异" in content

    def test_report_contains_filter_controls(
        self, temp_output_dir, sample_diff_items, sample_pump_data, sample_his_data
    ):
        """测试报告包含筛选控件"""
        output_path = temp_output_dir / "test_report_filters.html"

        generator = HtmlReportGenerator()
        generator.generate(
            diff_items=sample_diff_items,
            pump_data=sample_pump_data,
            his_data=sample_his_data,
            output_path=str(output_path)
        )

        content = output_path.read_text(encoding="utf-8")

        # 验证筛选控件
        assert 'id="diffTypeFilter"' in content
        assert 'id="severityFilter"' in content
        assert 'id="searchInput"' in content
        assert "导出 CSV" in content
        assert "导出 JSON" in content

    def test_report_contains_timeline(
        self, temp_output_dir, sample_diff_items, sample_pump_data, sample_his_data
    ):
        """测试报告包含甘特图时间线"""
        output_path = temp_output_dir / "test_report_timeline.html"

        generator = HtmlReportGenerator()
        generator.generate(
            diff_items=sample_diff_items,
            pump_data=sample_pump_data,
            his_data=sample_his_data,
            output_path=str(output_path)
        )

        content = output_path.read_text(encoding="utf-8")

        # 验证甘特图相关元素
        assert "甘特图时间线" in content
        assert "输液泵记录" in content
        assert "HIS记录" in content
        assert "TimelineRenderer" in content

    def test_generate_empty_diff_report(
        self, temp_output_dir, sample_pump_data, sample_his_data
    ):
        """测试生成无差异的报告"""
        output_path = temp_output_dir / "test_report_empty.html"

        generator = HtmlReportGenerator()
        generator.generate(
            diff_items=[],
            pump_data=sample_pump_data,
            his_data=sample_his_data,
            output_path=str(output_path)
        )

        assert output_path.exists()
        content = output_path.read_text(encoding="utf-8")
        assert "差异总计" in content
        assert "0" in content

    def test_generate_with_metadata(
        self, temp_output_dir, sample_diff_items, sample_pump_data, sample_his_data
    ):
        """测试生成带元数据的报告"""
        output_path = temp_output_dir / "test_report_meta.html"

        metadata = {
            "data_source": "测试数据",
            "operator": "测试人员",
            "department": "ICU"
        }

        generator = HtmlReportGenerator()
        generator.generate(
            diff_items=sample_diff_items,
            pump_data=sample_pump_data,
            his_data=sample_his_data,
            output_path=str(output_path),
            metadata=metadata
        )

        assert output_path.exists()
        content = output_path.read_text(encoding="utf-8")
        assert "生成时间" in content


class TestGenerateHtmlReportFunction:
    """便捷函数测试"""

    def test_generate_html_report_function(self, tmp_path):
        """测试 generate_html_report 便捷函数"""
        pump_data = [
            {
                "pump_id": "PUMP-001",
                "patient_id": "P20240001",
                "patient_name": "测试患者",
                "bed_id": "ICU-01",
                "medication_name": "测试药品",
                "start_time": "2024-01-15T08:00:00",
                "end_time": "2024-01-15T10:00:00",
                "actual_infused_volume": 100.0
            }
        ]
        his_data = []
        diff_items = []

        output_path = tmp_path / "report.html"

        result = generate_html_report(
            diff_items=diff_items,
            pump_data=pump_data,
            his_data=his_data,
            output_path=str(output_path)
        )

        assert output_path.exists()
        assert result == str(output_path)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])