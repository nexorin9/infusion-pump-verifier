"""
LLM 措辞模块单元测试

测试 LLMPhraseGenerator 的各项功能：
- 单个差异说明文生成
- 预设模板 fallback
- 批量生成
- Ollama 可用性检查
"""

import pytest
from datetime import datetime
from unittest.mock import patch, MagicMock

from src.output.llm_phrase_module import (
    LLMPhraseGenerator,
    DiffPhraseTemplate,
    OllamaModel,
    generate_diff_descriptions,
)
from src.engines.diff_detection_rules import (
    DiffItem,
    DiffType,
    DiffSeverity,
)
from src.data_adapters.pump_schema import PumpEventSchema
from src.data_adapters.his_schema import HisMedicationSchema


@pytest.fixture
def sample_pump_event():
    """创建示例泵事件"""
    return PumpEventSchema(
        pump_id="PUMP001",
        patient_id="P001",
        patient_name="张三",
        bed_id="B001",
        medication_name="氯化钠注射液",
        medication_concentration=0.9,
        start_time=datetime(2024, 1, 15, 9, 0),
        end_time=datetime(2024, 1, 15, 11, 0),
        preset_total_volume=500.0,
        pause_events=[],
        rate_change_events=[],
        actual_infused_volume=480.0,
        alert_events=[]
    )


@pytest.fixture
def sample_his_record():
    """创建示例HIS记录"""
    return HisMedicationSchema(
        order_id="ORD001",
        patient_id="P001",
        patient_name="张三",
        bed_id="B001",
        medication_name="氯化钠注射液",
        dosage=500.0,
        dosage_unit="ml",
        route="iv",
        order_time=datetime(2024, 1, 15, 8, 50),
        start_time=datetime(2024, 1, 15, 9, 5),
        end_time=datetime(2024, 1, 15, 11, 0),
        actual_volume=500.0,
        nurse_id="N001",
        nurse_name="李护士",
        execution_status="completed"
    )


class TestLLMPhraseGenerator:
    """LLMPhraseGenerator 测试类"""

    def test_init_default_values(self):
        """测试默认初始化值"""
        generator = LLMPhraseGenerator()

        assert generator.ollama_url == "http://localhost:11434"
        assert generator.model == "qwen2.5"
        assert generator.timeout == 30.0

    def test_init_custom_values(self):
        """测试自定义初始化值"""
        generator = LLMPhraseGenerator(
            ollama_url="http://192.168.1.100:11434",
            model="llama3",
            timeout=60.0
        )

        assert generator.ollama_url == "http://192.168.1.100:11434"
        assert generator.model == "llama3"
        assert generator.timeout == 60.0

    def test_build_prompt_type_a(self, sample_pump_event):
        """测试 A 类差异的 prompt 构建"""
        generator = LLMPhraseGenerator()

        diff_item = DiffItem(
            diff_type=DiffType.TYPE_A_PUMP_ONLY,
            severity=DiffSeverity.WARNING,
            pump_event=sample_pump_event,
            his_record=None,
            details="泵有记录但HIS无记账"
        )

        prompt = generator._build_prompt(diff_item)

        assert "A类：泵有记录但HIS无记账" in prompt
        assert "张三" in prompt
        assert "B001" in prompt
        assert "氯化钠注射液" in prompt
        assert "2024-01-15 09:00" in prompt
        assert "客观描述事实差异" in prompt

    def test_build_prompt_type_b(self, sample_his_record):
        """测试 B 类差异的 prompt 构建"""
        generator = LLMPhraseGenerator()

        diff_item = DiffItem(
            diff_type=DiffType.TYPE_B_HIS_ONLY,
            severity=DiffSeverity.CRITICAL,
            pump_event=None,
            his_record=sample_his_record,
            details="HIS有记录但泵无"
        )

        prompt = generator._build_prompt(diff_item)

        assert "B类：HIS记账但泵无记录" in prompt
        assert "严重" in prompt
        assert "张三" in prompt
        assert "2024-01-15 09:05" in prompt  # HIS start_time

    def test_build_prompt_type_c(self, sample_pump_event, sample_his_record):
        """测试 C 类差异的 prompt 构建"""
        generator = LLMPhraseGenerator()

        diff_item = DiffItem(
            diff_type=DiffType.TYPE_C_DOSAGE_MISMATCH,
            severity=DiffSeverity.WARNING,
            pump_event=sample_pump_event,
            his_record=sample_his_record,
            details="剂量差异 20ml 超过阈值 10ml"
        )

        prompt = generator._build_prompt(diff_item)

        assert "C类：剂量不一致" in prompt
        assert "警告" in prompt

    def test_template_type_a(self, sample_pump_event):
        """测试 A 类差异的预设模板"""
        generator = LLMPhraseGenerator()

        diff_item = DiffItem(
            diff_type=DiffType.TYPE_A_PUMP_ONLY,
            severity=DiffSeverity.INFO,
            pump_event=sample_pump_event,
            his_record=None,
            details="泵有记录但HIS无"
        )

        result = generator._generate_from_template(diff_item)

        assert "待核查" in result
        assert "张三" in result
        assert "B001" in result
        assert "氯化钠注射液" in result
        assert "500" in result  # 预设总量
        assert "480" in result  # 实际输注量
        assert "漏费" not in result  # 确保没有定罪式词汇
        assert "骗保" not in result

    def test_template_type_b(self, sample_his_record):
        """测试 B 类差异的预设模板"""
        generator = LLMPhraseGenerator()

        diff_item = DiffItem(
            diff_type=DiffType.TYPE_B_HIS_ONLY,
            severity=DiffSeverity.CRITICAL,
            pump_event=None,
            his_record=sample_his_record,
            details="HIS有记录但泵无"
        )

        result = generator._generate_from_template(diff_item)

        assert "待核查" in result
        assert "张三" in result
        assert "B001" in result
        assert "completed" in result

    def test_generate_diff_description_with_mock_ollama(self, sample_pump_event):
        """测试调用 LLM 生成差异说明文（mock）"""
        generator = LLMPhraseGenerator()

        diff_item = DiffItem(
            diff_type=DiffType.TYPE_A_PUMP_ONLY,
            severity=DiffSeverity.WARNING,
            pump_event=sample_pump_event,
            his_record=None,
            details="泵有记录但HIS无记账"
        )

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "response": "【待核查】泵记录显示张三于2024-01-15 09:00开始接受氯化钠注射液输液治疗，预设总量500ml，实际输注480ml，但系统未查询到对应HIS记账记录。建议：核实该笔输液是否已按规定记账。"
        }

        with patch("httpx.Client") as mock_client:
            mock_client.return_value.__enter__.return_value.post.return_value = mock_response
            result = generator.generate_diff_description(diff_item)

        assert "张三" in result
        assert "待核查" in result

    def test_generate_diff_description_fallback(self, sample_pump_event):
        """测试 LLM 不可用时的 fallback"""
        generator = LLMPhraseGenerator()

        diff_item = DiffItem(
            diff_type=DiffType.TYPE_A_PUMP_ONLY,
            severity=DiffSeverity.INFO,
            pump_event=sample_pump_event,
            his_record=None,
            details="泵有记录但HIS无"
        )

        # Mock Ollama 不可用
        with patch.object(generator, "_call_ollama", return_value=None):
            result = generator.generate_diff_description(diff_item)

        assert "待核查" in result
        assert "张三" in result
        assert "480" in result  # 实际输注量（可能是 480.0ml 格式）

    def test_batch_generate_critical_only(self, sample_pump_event, sample_his_record):
        """测试批量生成（仅 CRITICAL 级别）"""
        generator = LLMPhraseGenerator()

        diff_items = [
            DiffItem(
                diff_type=DiffType.TYPE_A_PUMP_ONLY,
                severity=DiffSeverity.INFO,  # 应该被跳过
                pump_event=sample_pump_event,
                his_record=None,
                details="info级别"
            ),
            DiffItem(
                diff_type=DiffType.TYPE_B_HIS_ONLY,
                severity=DiffSeverity.WARNING,  # 应该被跳过
                pump_event=None,
                his_record=sample_his_record,
                details="warning级别"
            ),
            DiffItem(
                diff_type=DiffType.TYPE_C_DOSAGE_MISMATCH,
                severity=DiffSeverity.CRITICAL,  # 应该被生成
                pump_event=sample_pump_event,
                his_record=sample_his_record,
                details="critical级别"
            ),
        ]

        # Mock LLM 不可用，使用模板
        with patch.object(generator, "_call_ollama", return_value=None):
            results = generator.generate_batch_descriptions(
                diff_items,
                min_severity=DiffSeverity.CRITICAL
            )

        assert len(results) == 1
        assert "diff_2" in results

    def test_batch_generate_warning_and_above(self, sample_pump_event, sample_his_record):
        """测试批量生成（WARNING 及以上）"""
        generator = LLMPhraseGenerator()

        diff_items = [
            DiffItem(
                diff_type=DiffType.TYPE_A_PUMP_ONLY,
                severity=DiffSeverity.INFO,  # 应该被跳过
                pump_event=sample_pump_event,
                his_record=None,
                details="info级别"
            ),
            DiffItem(
                diff_type=DiffType.TYPE_B_HIS_ONLY,
                severity=DiffSeverity.WARNING,  # 应该被生成
                pump_event=None,
                his_record=sample_his_record,
                details="warning级别"
            ),
            DiffItem(
                diff_type=DiffType.TYPE_C_DOSAGE_MISMATCH,
                severity=DiffSeverity.CRITICAL,  # 应该被生成
                pump_event=sample_pump_event,
                his_record=sample_his_record,
                details="critical级别"
            ),
        ]

        with patch.object(generator, "_call_ollama", return_value=None):
            results = generator.generate_batch_descriptions(
                diff_items,
                min_severity=DiffSeverity.WARNING
            )

        assert len(results) == 2
        assert "diff_1" in results
        assert "diff_2" in results

    def test_is_ollama_available_true(self):
        """测试 Ollama 可用性检查（可用）"""
        generator = LLMPhraseGenerator()

        mock_response = MagicMock()
        mock_response.status_code = 200

        with patch("httpx.Client") as mock_client:
            mock_client.return_value.__enter__.return_value.get.return_value = mock_response
            result = generator.is_ollama_available()

        assert result is True

    def test_is_ollama_available_false(self):
        """测试 Ollama 可用性检查（不可用）"""
        generator = LLMPhraseGenerator()

        with patch("httpx.Client") as mock_client:
            mock_client.return_value.__enter__.return_value.get.side_effect = Exception("Connection refused")
            result = generator.is_ollama_available()

        assert result is False

    def test_convenience_function(self, sample_pump_event):
        """测试便捷函数 generate_diff_descriptions"""
        diff_items = [
            DiffItem(
                diff_type=DiffType.TYPE_A_PUMP_ONLY,
                severity=DiffSeverity.CRITICAL,
                pump_event=sample_pump_event,
                his_record=None,
                details="泵有记录但HIS无"
            )
        ]

        with patch.object(LLMPhraseGenerator, "generate_batch_descriptions") as mock_batch:
            mock_batch.return_value = {"diff_0": "生成的说明文"}
            results = generate_diff_descriptions(
                diff_items,
                ollama_url="http://localhost:11434",
                model="qwen2.5",
                min_severity=DiffSeverity.CRITICAL
            )

            mock_batch.assert_called_once()
            assert results == {"diff_0": "生成的说明文"}


class TestDiffPhraseTemplate:
    """预设模板测试类"""

    def test_template_attributes_exist(self):
        """测试模板属性存在"""
        template = DiffPhraseTemplate()

        assert hasattr(template, "type_a")
        assert hasattr(template, "type_b")
        assert hasattr(template, "type_c")
        assert hasattr(template, "type_d")

    def test_template_type_a_format(self):
        """测试 A 类模板格式化"""
        template = DiffPhraseTemplate()
        result = template.type_a.format(
            patient_name="张三",
            bed_id="B001",
            start_time="2024-01-15 09:00",
            medication_name="氯化钠",
            preset_volume=500.0,
            actual_volume=480.0
        )

        assert "张三" in result
        assert "B001" in result
        assert "500" in result
        assert "480" in result
        assert "待核查" in result
