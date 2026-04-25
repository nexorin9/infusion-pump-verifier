"""
HIS给药记录数据模型单元测试
"""

import json
import pytest
from datetime import datetime
from pydantic import ValidationError
from src.data_adapters.his_schema import HisMedicationSchema


class TestHisMedicationSchema:
    """HisMedicationSchema 模型测试"""

    def test_valid_his_medication(self):
        """正常HIS给药记录"""
        record = HisMedicationSchema(
            order_id="ORD202401150001",
            patient_id="P20240001",
            patient_name="张三",
            bed_id="ICU-01-03",
            medication_name="生理盐水",
            dosage=500.0,
            dosage_unit="ml",
            route="静脉滴注",
            order_time=datetime(2024, 1, 15, 7, 30, 0),
            start_time=datetime(2024, 1, 15, 8, 0, 0),
            end_time=datetime(2024, 1, 15, 12, 0, 0),
            actual_volume=480.0,
            nurse_id="N20240015",
            nurse_name="李护士",
            execution_status="completed"
        )
        assert record.order_id == "ORD202401150001"
        assert record.medication_name == "生理盐水"
        assert record.dosage == 500.0
        assert record.execution_status == "completed"

    def test_his_medication_without_optional_fields(self):
        """无可选字段的HIS给药记录"""
        record = HisMedicationSchema(
            order_id="ORD202401150002",
            patient_id="P20240002",
            patient_name="李四",
            bed_id="ICU-01-04",
            medication_name="葡萄糖",
            dosage=250.0,
            dosage_unit="ml",
            route="静脉滴注",
            order_time=datetime(2024, 1, 15, 7, 30, 0),
            start_time=datetime(2024, 1, 15, 8, 0, 0),
            execution_status="pending"
        )
        assert record.end_time is None
        assert record.actual_volume is None
        assert record.nurse_id is None
        assert record.nurse_name is None

    def test_his_medication_pending_status(self):
        """待执行状态的HIS给药记录"""
        record = HisMedicationSchema(
            order_id="ORD202401150003",
            patient_id="P20240003",
            patient_name="王五",
            bed_id="ICU-02-01",
            medication_name="抗生素",
            dosage=100.0,
            dosage_unit="ml",
            route="静脉滴注",
            order_time=datetime(2024, 1, 15, 8, 0, 0),
            start_time=datetime(2024, 1, 15, 9, 0, 0),
            execution_status="pending"
        )
        assert record.execution_status == "pending"

    def test_his_medication_cancelled_status(self):
        """已取消状态的HIS给药记录"""
        record = HisMedicationSchema(
            order_id="ORD202401150004",
            patient_id="P20240004",
            patient_name="赵六",
            bed_id="ICU-02-02",
            medication_name="生理盐水",
            dosage=500.0,
            dosage_unit="ml",
            route="静脉滴注",
            order_time=datetime(2024, 1, 15, 7, 30, 0),
            start_time=datetime(2024, 1, 15, 8, 0, 0),
            execution_status="cancelled"
        )
        assert record.execution_status == "cancelled"

    def test_his_medication_modified_status(self):
        """已修改状态的HIS给药记录"""
        record = HisMedicationSchema(
            order_id="ORD202401150005",
            patient_id="P20240005",
            patient_name="孙七",
            bed_id="ICU-02-03",
            medication_name="葡萄糖",
            dosage=500.0,
            dosage_unit="ml",
            route="静脉滴注",
            order_time=datetime(2024, 1, 15, 7, 30, 0),
            start_time=datetime(2024, 1, 15, 8, 0, 0),
            execution_status="modified"
        )
        assert record.execution_status == "modified"

    def test_missing_required_field(self):
        """缺失必需字段"""
        with pytest.raises(ValidationError) as exc_info:
            HisMedicationSchema(
                order_id="ORD202401150001",
                patient_id="P20240001",
                # 缺少 patient_name 等其他必需字段
                medication_name="生理盐水",
                dosage=500.0,
                dosage_unit="ml",
                route="静脉滴注",
                order_time=datetime(2024, 1, 15, 7, 30, 0),
                start_time=datetime(2024, 1, 15, 8, 0, 0),
                execution_status="completed"
            )
        assert "patient_name" in str(exc_info.value)

    def test_invalid_execution_status(self):
        """无效的执行状态"""
        with pytest.raises(ValidationError) as exc_info:
            HisMedicationSchema(
                order_id="ORD202401150001",
                patient_id="P20240001",
                patient_name="张三",
                bed_id="ICU-01-03",
                medication_name="生理盐水",
                dosage=500.0,
                dosage_unit="ml",
                route="静脉滴注",
                order_time=datetime(2024, 1, 15, 7, 30, 0),
                start_time=datetime(2024, 1, 15, 8, 0, 0),
                execution_status="invalid_status"
            )
        assert "execution_status" in str(exc_info.value)


class TestHisMedicationJsonSchema:
    """JSON Schema 验证测试"""

    def test_valid_schema_exists(self):
        """验证 JSON Schema 文件存在且格式正确"""
        import os
        schema_path = os.path.join(
            os.path.dirname(__file__),
            "..", "jsonschema", "his_medication.schema.json"
        )
        with open(schema_path, "r", encoding="utf-8") as f:
            schema = json.load(f)
        assert schema["title"] == "HIS给药记录"
        assert "properties" in schema
        assert "order_id" in schema["properties"]

    def test_validate_against_schema(self):
        """使用 JSON Schema 验证数据"""
        from jsonschema import validate, ValidationError

        import os
        schema_path = os.path.join(
            os.path.dirname(__file__),
            "..", "jsonschema", "his_medication.schema.json"
        )
        with open(schema_path, "r", encoding="utf-8") as f:
            schema = json.load(f)

        valid_data = {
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
            "execution_status": "completed"
        }

        validate(instance=valid_data, schema=schema)  # 不抛异常即通过

    def test_invalid_schema_data(self):
        """使用 JSON Schema 验证无效数据"""
        from jsonschema import validate, ValidationError

        import os
        schema_path = os.path.join(
            os.path.dirname(__file__),
            "..", "jsonschema", "his_medication.schema.json"
        )
        with open(schema_path, "r", encoding="utf-8") as f:
            schema = json.load(f)

        invalid_data = {
            "order_id": "ORD202401150001",
            # 缺少必需字段
        }

        with pytest.raises(ValidationError):
            validate(instance=invalid_data, schema=schema)
