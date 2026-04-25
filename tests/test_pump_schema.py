"""
输液泵数据模型单元测试
"""

import json
import pytest
from datetime import datetime
from pydantic import ValidationError
from src.data_adapters.pump_schema import (
    PumpEventSchema,
    PauseEvent,
    RateChangeEvent,
    AlertEvent
)


class TestPauseEvent:
    """PauseEvent 模型测试"""

    def test_valid_pause_event(self):
        """正常暂停事件数据"""
        pause = PauseEvent(
            time=datetime(2024, 1, 15, 9, 30, 0),
            reason="患者需要检查",
            resume_time=datetime(2024, 1, 15, 9, 45, 0)
        )
        assert pause.reason == "患者需要检查"
        assert pause.resume_time == datetime(2024, 1, 15, 9, 45, 0)

    def test_pause_event_without_resume(self):
        """无恢复时间的暂停事件"""
        pause = PauseEvent(
            time=datetime(2024, 1, 15, 9, 30, 0),
            reason="设备故障"
        )
        assert pause.resume_time is None


class TestRateChangeEvent:
    """RateChangeEvent 模型测试"""

    def test_valid_rate_change(self):
        """正常速率变化"""
        rate_change = RateChangeEvent(
            time=datetime(2024, 1, 15, 10, 0, 0),
            old_rate=100.0,
            new_rate=80.0
        )
        assert rate_change.old_rate == 100.0
        assert rate_change.new_rate == 80.0


class TestAlertEvent:
    """AlertEvent 模型测试"""

    def test_valid_alert(self):
        """正常报警事件"""
        alert = AlertEvent(
            time=datetime(2024, 1, 15, 11, 0, 0),
            alert_type="OCCLUSION",
            alert_message="管路阻塞报警"
        )
        assert alert.alert_type == "OCCLUSION"

    def test_alert_without_message(self):
        """无详情描述的报警"""
        alert = AlertEvent(
            time=datetime(2024, 1, 15, 11, 0, 0),
            alert_type="LOW_BATTERY"
        )
        assert alert.alert_message is None


class TestPumpEventSchema:
    """PumpEventSchema 模型测试"""

    def test_valid_pump_event(self):
        """正常输液泵事件"""
        event = PumpEventSchema(
            pump_id="PUMP-001",
            patient_id="P20240001",
            patient_name="张三",
            bed_id="ICU-01-03",
            medication_name="生理盐水",
            concentration="0.9%",
            start_time=datetime(2024, 1, 15, 8, 0, 0),
            end_time=datetime(2024, 1, 15, 12, 0, 0),
            preset_total_volume=500.0,
            actual_infused_volume=480.0
        )
        assert event.pump_id == "PUMP-001"
        assert event.medication_name == "生理盐水"
        assert event.preset_total_volume == 500.0

    def test_pump_event_without_optional_fields(self):
        """无可选字段的输液泵事件"""
        event = PumpEventSchema(
            pump_id="PUMP-002",
            patient_id="P20240002",
            patient_name="李四",
            bed_id="ICU-01-04",
            medication_name="葡萄糖",
            start_time=datetime(2024, 1, 15, 8, 0, 0),
            preset_total_volume=250.0,
            actual_infused_volume=250.0
        )
        assert event.concentration is None
        assert event.end_time is None

    def test_pump_event_with_pause_events(self):
        """带暂停事件的输液泵事件"""
        event = PumpEventSchema(
            pump_id="PUMP-003",
            patient_id="P20240003",
            patient_name="王五",
            bed_id="ICU-02-01",
            medication_name="抗生素",
            start_time=datetime(2024, 1, 15, 8, 0, 0),
            preset_total_volume=100.0,
            actual_infused_volume=95.0,
            pause_events=[
                PauseEvent(
                    time=datetime(2024, 1, 15, 9, 0, 0),
                    reason="换药",
                    resume_time=datetime(2024, 1, 15, 9, 5, 0)
                )
            ]
        )
        assert len(event.pause_events) == 1
        assert event.pause_events[0].reason == "换药"

    def test_pump_event_with_rate_changes(self):
        """带速率变化事件的输液泵事件"""
        event = PumpEventSchema(
            pump_id="PUMP-004",
            patient_id="P20240004",
            patient_name="赵六",
            bed_id="ICU-02-02",
            medication_name="生理盐水",
            start_time=datetime(2024, 1, 15, 8, 0, 0),
            preset_total_volume=500.0,
            actual_infused_volume=480.0,
            rate_change_events=[
                RateChangeEvent(
                    time=datetime(2024, 1, 15, 9, 0, 0),
                    old_rate=100.0,
                    new_rate=80.0
                )
            ]
        )
        assert len(event.rate_change_events) == 1
        assert event.rate_change_events[0].new_rate == 80.0

    def test_pump_event_with_alerts(self):
        """带报警事件的输液泵事件"""
        event = PumpEventSchema(
            pump_id="PUMP-005",
            patient_id="P20240005",
            patient_name="孙七",
            bed_id="ICU-02-03",
            medication_name="葡萄糖",
            start_time=datetime(2024, 1, 15, 8, 0, 0),
            preset_total_volume=500.0,
            actual_infused_volume=480.0,
            alert_events=[
                AlertEvent(
                    time=datetime(2024, 1, 15, 10, 0, 0),
                    alert_type="OCCLUSION",
                    alert_message="管路阻塞"
                )
            ]
        )
        assert len(event.alert_events) == 1
        assert event.alert_events[0].alert_type == "OCCLUSION"

    def test_missing_required_field(self):
        """缺失必需字段"""
        with pytest.raises(ValidationError) as exc_info:
            PumpEventSchema(
                pump_id="PUMP-001",
                patient_id="P20240001",
                # 缺少 patient_name 等其他必需字段
                start_time=datetime(2024, 1, 15, 8, 0, 0),
                preset_total_volume=500.0,
                actual_infused_volume=480.0
            )
        assert "patient_name" in str(exc_info.value)

    def test_negative_volume_validation(self):
        """负数体积应通过验证（Pydantic不检查最小值，除非指定）"""
        # preset_total_volume 没有 minimum=0 约束，所以可以通过
        # 但 actual_infused_volume 有 minimum=0
        with pytest.raises(ValidationError):
            PumpEventSchema(
                pump_id="PUMP-001",
                patient_id="P20240001",
                patient_name="张三",
                bed_id="ICU-01-03",
                medication_name="生理盐水",
                start_time=datetime(2024, 1, 15, 8, 0, 0),
                preset_total_volume=500.0,
                actual_infused_volume=-10.0  # 负数应该失败
            )


class TestPumpEventJsonSchema:
    """JSON Schema 验证测试"""

    def test_valid_schema_exists(self):
        """验证 JSON Schema 文件存在且格式正确"""
        import os
        schema_path = os.path.join(
            os.path.dirname(__file__),
            "..", "jsonschema", "pump_event.schema.json"
        )
        with open(schema_path, "r", encoding="utf-8") as f:
            schema = json.load(f)
        assert schema["title"] == "输液泵事件"
        assert "properties" in schema
        assert "pump_id" in schema["properties"]

    def test_validate_against_schema(self):
        """使用 JSON Schema 验证数据"""
        from jsonschema import validate, ValidationError

        import os
        schema_path = os.path.join(
            os.path.dirname(__file__),
            "..", "jsonschema", "pump_event.schema.json"
        )
        with open(schema_path, "r", encoding="utf-8") as f:
            schema = json.load(f)

        valid_data = {
            "pump_id": "PUMP-001",
            "patient_id": "P20240001",
            "patient_name": "张三",
            "bed_id": "ICU-01-03",
            "medication_name": "生理盐水",
            "start_time": "2024-01-15T08:00:00",
            "preset_total_volume": 500.0,
            "actual_infused_volume": 480.0
        }

        validate(instance=valid_data, schema=schema)  # 不抛异常即通过

    def test_invalid_schema_data(self):
        """使用 JSON Schema 验证无效数据"""
        from jsonschema import validate, ValidationError

        import os
        schema_path = os.path.join(
            os.path.dirname(__file__),
            "..", "jsonschema", "pump_event.schema.json"
        )
        with open(schema_path, "r", encoding="utf-8") as f:
            schema = json.load(f)

        invalid_data = {
            "pump_id": "PUMP-001",
            # 缺少必需字段
        }

        with pytest.raises(ValidationError):
            validate(instance=invalid_data, schema=schema)
