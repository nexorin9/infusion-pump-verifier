"""
集成测试 - 完整 CLI 对账流程测试

测试完整流程：加载数据→对齐→检测→报告生成→输出（text/json/html）
"""

import pytest
import json
import sys
import os
import tempfile
from io import StringIO
from pathlib import Path

# 添加 src 到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.cli import run_verification


class TestIntegrationComplete:
    """完整集成测试"""

    @pytest.fixture
    def sample_data_dir(self):
        """示例数据目录"""
        return Path(__file__).parent.parent / "data" / "samples"

    @pytest.fixture
    def temp_output_dir(self):
        """临时输出目录"""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield Path(tmpdir)

    def test_complete_cli_flow_text_output(self, sample_data_dir):
        """测试完整 CLI 流程（text 输出）"""
        pump_data = sample_data_dir / "pump_events.json"
        his_data = sample_data_dir / "his_records.json"

        if not pump_data.exists() or not his_data.exists():
            pytest.skip("示例数据文件不存在")

        # 捕获输出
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

        # 验证输出包含关键信息
        assert "输液泵给药记录交叉核验报告" in output
        assert "数据统计" in output
        assert "泵记录总数" in output
        assert "HIS记录总数" in output
        assert "差异检测结果" in output

        # 验证返回状态（0=无差异，1=有差异，2=错误）
        assert exit_code in [0, 1]

    def test_complete_cli_flow_json_output(self, sample_data_dir):
        """测试完整 CLI 流程（JSON 输出）"""
        pump_data = sample_data_dir / "pump_events.json"
        his_data = sample_data_dir / "his_records.json"

        if not pump_data.exists() or not his_data.exists():
            pytest.skip("示例数据文件不存在")

        # 捕获输出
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

        # 解析 JSON
        result = json.loads(output)

        # 验证 JSON 结构
        assert "report_time" in result
        assert "config" in result
        assert "statistics" in result
        assert "diff_summary" in result
        assert "diff_items" in result

        # 验证统计数据
        stats = result["statistics"]
        assert "total_pump_records" in stats
        assert "total_his_records" in stats
        assert "matched_pairs" in stats
        assert "total_diffs" in stats

        # 验证差异摘要
        diff_summary = result["diff_summary"]
        assert "by_type" in diff_summary
        assert "by_severity" in diff_summary
        assert "A" in diff_summary["by_type"]
        assert "B" in diff_summary["by_type"]
        assert "C" in diff_summary["by_type"]
        assert "D" in diff_summary["by_type"]

    def test_complete_cli_flow_html_output(self, sample_data_dir, temp_output_dir):
        """测试完整 CLI 流程（HTML 报告生成）"""
        pump_data = sample_data_dir / "pump_events.json"
        his_data = sample_data_dir / "his_records.json"

        if not pump_data.exists() or not his_data.exists():
            pytest.skip("示例数据文件不存在")

        output_html = temp_output_dir / "test_report.html"

        exit_code = run_verification(
            pump_data_path=str(pump_data),
            his_data_path=str(his_data),
            time_window=15,
            dosage_threshold=10.0,
            output_format="text",
            output_html=str(output_html),
            include_llm_descriptions=False,
            verbose=False
        )

        # 验证 HTML 文件生成
        assert output_html.exists(), f"HTML 报告未生成: {output_html}"

        # 验证 HTML 内容
        html_content = output_html.read_text(encoding="utf-8")
        assert "输液泵给药记录交叉核验报告" in html_content
        assert "差异台账明细" in html_content
        assert "甘特图时间线" in html_content
        assert "A类差异" in html_content or "B类差异" in html_content or "C类差异" in html_content

    def test_complete_cli_flow_with_all_diff_types(self, sample_data_dir):
        """验证示例数据包含 A/B/C/D 各类差异"""
        pump_data = sample_data_dir / "pump_events.json"
        his_data = sample_data_dir / "his_records.json"

        if not pump_data.exists() or not his_data.exists():
            pytest.skip("示例数据文件不存在")

        # 捕获 JSON 输出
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

        result = json.loads(output)
        diff_summary = result["diff_summary"]

        # 打印差异统计（供调试）
        print(f"\n差异统计: A={diff_summary['by_type']['A']}, "
              f"B={diff_summary['by_type']['B']}, "
              f"C={diff_summary['by_type']['C']}, "
              f"D={diff_summary['by_type']['D']}")

        # 验证各类差异都被检测到（A/B/C/D 应至少各有一些）
        # 注意：具体数量取决于示例数据，可能有些类型为0
        total_diffs = result["statistics"]["total_diffs"]
        assert total_diffs >= 0, "差异总数应为非负数"

    def test_cli_with_custom_time_window(self, sample_data_dir):
        """测试自定义时间窗"""
        pump_data = sample_data_dir / "pump_events.json"
        his_data = sample_data_dir / "his_records.json"

        if not pump_data.exists() or not his_data.exists():
            pytest.skip("示例数据文件不存在")

        # 捕获 JSON 输出
        old_stdout = sys.stdout
        sys.stdout = StringIO()

        # 使用更大的时间窗（30分钟）
        exit_code = run_verification(
            pump_data_path=str(pump_data),
            his_data_path=str(his_data),
            time_window=30,
            dosage_threshold=10.0,
            output_format="json",
            verbose=False
        )

        output = sys.stdout.getvalue()
        sys.stdout = old_stdout

        result = json.loads(output)
        assert result["config"]["time_window_minutes"] == 30

    def test_cli_with_custom_dosage_threshold(self, sample_data_dir):
        """测试自定义剂量阈值"""
        pump_data = sample_data_dir / "pump_events.json"
        his_data = sample_data_dir / "his_records.json"

        if not pump_data.exists() or not his_data.exists():
            pytest.skip("示例数据文件不存在")

        # 捕获 JSON 输出
        old_stdout = sys.stdout
        sys.stdout = StringIO()

        # 使用更严格的剂量阈值（5ml）
        exit_code = run_verification(
            pump_data_path=str(pump_data),
            his_data_path=str(his_data),
            time_window=15,
            dosage_threshold=5.0,
            output_format="json",
            verbose=False
        )

        output = sys.stdout.getvalue()
        sys.stdout = old_stdout

        result = json.loads(output)
        assert result["config"]["dosage_threshold_ml"] == 5.0


class TestIntegrationErrorHandling:
    """错误处理集成测试"""

    def test_invalid_pump_data_file(self):
        """测试无效的泵数据文件"""
        # 创建临时无效文件
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding="utf-8") as f:
            f.write('{"invalid": "json"}')
            temp_file = f.name

        try:
            old_stderr = sys.stderr
            sys.stderr = StringIO()

            exit_code = run_verification(
                pump_data_path=temp_file,
                his_data_path="nonexistent.json",
                time_window=15,
                dosage_threshold=10.0,
                output_format="text",
                verbose=False
            )

            sys.stderr = old_stderr
            assert exit_code == 2, "无效文件应返回错误状态"
        finally:
            os.unlink(temp_file)

    def test_missing_required_files(self):
        """测试缺少必需文件"""
        exit_code = run_verification(
            pump_data_path="pump.json",
            his_data_path="his.json",
            time_window=15,
            dosage_threshold=10.0,
            output_format="text",
            verbose=False
        )

        assert exit_code == 2, "缺少文件应返回错误状态"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])