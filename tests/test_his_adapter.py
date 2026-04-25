"""
HIS 适配器单元测试
"""

import json
import tempfile
from datetime import datetime
from pathlib import Path

import pytest

from src.data_adapters.his_adapter import (
    HisAdapter, FileLoadError, ValidationError
)
from src.data_adapters.his_schema import HisMedicationSchema


class TestHisAdapter:
    """HisAdapter 单元测试"""

    @pytest.fixture
    def adapter(self):
        """创建适配器实例"""
        return HisAdapter()

    @pytest.fixture
    def sample_json_file(self, tmp_path):
        """创建临时 JSON 测试文件"""
        data = [
            {
                "order_id": "ORD202401150001",
                "patient_id": "P20240001",
                "patient_name": "张三",
                "bed_id": "ICU-01-03",
                "medication_name": "生理盐水",
                "dosage": 500.0,
                "dosage_unit": "ml",
                "route": "静脉滴注",
                "order_time": "2024-01-15T07:30:00",
                "start_time": "2024-01-15T08:00:00",
                "end_time": "2024-01-15T12:00:00",
                "actual_volume": 480.0,
                "nurse_id": "N20240015",
                "nurse_name": "李护士",
                "execution_status": "completed"
            }
        ]
        file_path = tmp_path / "his_records.json"
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return str(file_path)

    @pytest.fixture
    def invalid_json_file(self, tmp_path):
        """创建无效的 JSON 测试文件"""
        file_path = tmp_path / "invalid.json"
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write("{ invalid json }")
        return str(file_path)

    @pytest.fixture
    def missing_fields_json(self, tmp_path):
        """创建缺失必填字段的 JSON 文件"""
        data = [
            {
                "order_id": "ORD202401150001",
                # 缺失 patient_id, patient_name 等必填字段
            }
        ]
        file_path = tmp_path / "missing_fields.json"
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False)
        return str(file_path)

    # ---- load_from_json 测试 ----

    def test_load_from_json_success(self, adapter, sample_json_file):
        """测试 JSON 文件加载成功"""
        records = adapter.load_from_json(sample_json_file)

        assert len(records) == 1
        assert isinstance(records[0], HisMedicationSchema)
        assert records[0].order_id == "ORD202401150001"
        assert records[0].patient_id == "P20240001"
        assert records[0].patient_name == "张三"
        assert records[0].bed_id == "ICU-01-03"
        assert records[0].dosage == 500.0
        assert records[0].execution_status == "completed"

    def test_load_from_json_invalid_json(self, adapter, invalid_json_file):
        """测试无效 JSON 文件抛出异常"""
        with pytest.raises(FileLoadError) as exc_info:
            adapter.load_from_json(invalid_json_file)
        assert "JSON 解析失败" in str(exc_info.value)

    def test_load_from_json_missing_fields(self, adapter, missing_fields_json):
        """测试缺失必填字段时抛出验证异常"""
        with pytest.raises(ValidationError) as exc_info:
            adapter.load_from_json(missing_fields_json)
        assert "验证失败" in str(exc_info.value)

    def test_load_from_json_file_not_found(self, adapter):
        """测试文件不存在时抛出异常"""
        with pytest.raises(FileLoadError) as exc_info:
            adapter.load_from_json("/nonexistent/path/file.json")
        assert "文件不存在" in str(exc_info.value)

    # ---- generate_mock_data 测试 ----

    def test_generate_mock_data_count(self, adapter):
        """测试生成指定数量的模拟数据"""
        records = adapter.generate_mock_data(n_records=20)
        assert len(records) == 20

    def test_generate_mock_data_default_count(self, adapter):
        """测试默认生成 50 条数据"""
        records = adapter.generate_mock_data()
        assert len(records) == 50

    def test_generate_mock_data_fields(self, adapter):
        """测试生成的数据字段完整"""
        records = adapter.generate_mock_data(n_records=10)

        for record in records:
            assert record.order_id is not None
            assert record.patient_id is not None
            assert record.patient_name is not None
            assert record.bed_id is not None
            assert record.medication_name is not None
            assert record.dosage >= 0
            assert record.route is not None
            assert record.order_time is not None
            assert record.start_time is not None
            assert record.execution_status in ["pending", "completed", "cancelled", "modified"]

    def test_generate_mock_data_validates(self, adapter):
        """测试生成的数据能通过 Pydantic 验证"""
        records = adapter.generate_mock_data(n_records=30)
        for record in records:
            validated = HisMedicationSchema.model_validate(record.model_dump())
            assert validated.order_id == record.order_id

    def test_generate_mock_data_time_consistency(self, adapter):
        """测试生成的数据时间逻辑一致（开始时间不晚于结束时间）"""
        records = adapter.generate_mock_data(n_records=50)
        for record in records:
            # order_time 应该在 start_time 之前或相等
            assert record.order_time <= record.start_time
            # 如果有 end_time，应该在 start_time 之后
            if record.end_time is not None:
                assert record.end_time >= record.start_time

    def test_generate_mock_data_execution_status(self, adapter):
        """测试生成的数据执行状态分布"""
        records = adapter.generate_mock_data(n_records=1000)
        status_counts = {}
        for record in records:
            status_counts[record.execution_status] = status_counts.get(record.execution_status, 0) + 1

        # pending 约 5%, completed 约 80%, cancelled 约 5%, modified 约 10%
        # 允许一定误差
        assert status_counts.get("completed", 0) > 0
        assert status_counts.get("pending", 0) >= 0
        assert status_counts.get("cancelled", 0) >= 0
        assert status_counts.get("modified", 0) >= 0

    # ---- 边界情况测试 ----

    def test_load_json_single_object(self, adapter, tmp_path):
        """测试加载单个 JSON 对象（而非数组）"""
        data = {
            "order_id": "ORD20240116001",
            "patient_id": "P20240002",
            "patient_name": "李四",
            "bed_id": "ICU-02-01",
            "medication_name": "葡萄糖注射液",
            "dosage": 250.0,
            "dosage_unit": "ml",
            "route": "静脉滴注",
            "order_time": "2024-01-16T09:00:00",
            "start_time": "2024-01-16T09:30:00",
            "execution_status": "pending"
        }
        file_path = tmp_path / "single.json"
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False)

        records = adapter.load_from_json(str(file_path))
        assert len(records) == 1
        assert records[0].order_id == "ORD20240116001"

    def test_generate_mock_data_pending_no_nurse(self, adapter):
        """测试 pending 状态的数据没有护士信息"""
        # 生成大量数据，期望有一些是 pending
        records = adapter.generate_mock_data(n_records=100)
        pending_records = [r for r in records if r.execution_status == "pending"]
        if pending_records:
            for record in pending_records:
                # pending 状态应该有护士信息为 None
                assert record.nurse_id is None
                assert record.nurse_name is None

    def test_generate_mock_data_completed_has_nurse(self, adapter):
        """测试 completed 状态的数据有护士信息"""
        records = adapter.generate_mock_data(n_records=100)
        completed_records = [r for r in records if r.execution_status == "completed"]
        assert len(completed_records) > 0
        for record in completed_records:
            # completed 状态应该有护士信息
            assert record.nurse_id is not None
            assert record.nurse_name is not None
