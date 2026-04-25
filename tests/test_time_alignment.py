"""
时间轴对齐引擎单元测试
"""

import pytest
from datetime import datetime, timedelta

from src.engines.time_alignment_engine import (
    TimeAlignmentEngine,
    AlignmentPair,
    AlignmentResult
)
from src.data_adapters.pump_schema import PumpEventSchema
from src.data_adapters.his_schema import HisMedicationSchema


class TestTimeAlignmentEngine:
    """时间轴对齐引擎测试类"""

    def test_normal_pairing(self):
        """测试正常配对：两个时间接近的记录应该配对成功"""
        engine = TimeAlignmentEngine(time_window_minutes=15)

        # 创建泵事件和HIS记录，时间差10分钟（在15分钟容差内）
        pump_time = datetime(2024, 1, 15, 8, 0, 0)
        his_time = datetime(2024, 1, 15, 8, 10, 0)

        pump_event = PumpEventSchema(
            pump_id="PUMP-001",
            patient_id="P001",
            patient_name="张三",
            bed_id="ICU-01-01",
            medication_name="生理盐水",
            start_time=pump_time,
            end_time=datetime(2024, 1, 15, 12, 0, 0),
            preset_total_volume=500.0,
            actual_infused_volume=480.0,
            pause_events=[],
            rate_change_events=[],
            alert_events=[]
        )

        his_record = HisMedicationSchema(
            order_id="ORD001",
            patient_id="P001",
            patient_name="张三",
            bed_id="ICU-01-01",
            medication_name="生理盐水",
            dosage=500.0,
            dosage_unit="ml",
            route="静脉滴注",
            order_time=datetime(2024, 1, 15, 7, 50, 0),
            start_time=his_time,
            end_time=datetime(2024, 1, 15, 12, 0, 0),
            actual_volume=480.0,
            execution_status="completed"
        )

        result = engine.align([pump_event], [his_record])

        assert len(result.matched_pairs) == 1
        assert result.matched_pairs[0].pump_event == pump_event
        assert result.matched_pairs[0].his_record == his_record
        assert result.matched_pairs[0].time_diff_minutes == 10.0
        assert len(result.unmatched_pumps) == 0
        assert len(result.unmatched_his) == 0

    def test_no_match_due_to_time_window(self):
        """测试时间窗外无法配对：时间差超过容差"""
        engine = TimeAlignmentEngine(time_window_minutes=15)

        pump_time = datetime(2024, 1, 15, 8, 0, 0)
        # HIS记录时间差30分钟（超过15分钟容差）
        his_time = datetime(2024, 1, 15, 8, 30, 0)

        pump_event = PumpEventSchema(
            pump_id="PUMP-001",
            patient_id="P001",
            patient_name="张三",
            bed_id="ICU-01-01",
            medication_name="生理盐水",
            start_time=pump_time,
            end_time=datetime(2024, 1, 15, 12, 0, 0),
            preset_total_volume=500.0,
            actual_infused_volume=480.0,
            pause_events=[],
            rate_change_events=[],
            alert_events=[]
        )

        his_record = HisMedicationSchema(
            order_id="ORD001",
            patient_id="P001",
            patient_name="张三",
            bed_id="ICU-01-01",
            medication_name="生理盐水",
            dosage=500.0,
            dosage_unit="ml",
            route="静脉滴注",
            order_time=datetime(2024, 1, 15, 7, 50, 0),
            start_time=his_time,
            end_time=datetime(2024, 1, 15, 12, 0, 0),
            actual_volume=480.0,
            execution_status="completed"
        )

        result = engine.align([pump_event], [his_record])

        assert len(result.matched_pairs) == 0
        assert len(result.unmatched_pumps) == 1
        assert len(result.unmatched_his) == 1

    def test_no_match_different_patients(self):
        """测试不同患者无法配对"""
        engine = TimeAlignmentEngine(time_window_minutes=15)

        pump_time = datetime(2024, 1, 15, 8, 0, 0)

        pump_event = PumpEventSchema(
            pump_id="PUMP-001",
            patient_id="P001",  # 患者1
            patient_name="张三",
            bed_id="ICU-01-01",
            medication_name="生理盐水",
            start_time=pump_time,
            end_time=datetime(2024, 1, 15, 12, 0, 0),
            preset_total_volume=500.0,
            actual_infused_volume=480.0,
            pause_events=[],
            rate_change_events=[],
            alert_events=[]
        )

        his_record = HisMedicationSchema(
            order_id="ORD001",
            patient_id="P002",  # 患者2（不同）
            patient_name="李四",
            bed_id="ICU-01-02",
            medication_name="生理盐水",
            dosage=500.0,
            dosage_unit="ml",
            route="静脉滴注",
            order_time=datetime(2024, 1, 15, 7, 50, 0),
            start_time=pump_time,
            end_time=datetime(2024, 1, 15, 12, 0, 0),
            actual_volume=480.0,
            execution_status="completed"
        )

        result = engine.align([pump_event], [his_record])

        assert len(result.matched_pairs) == 0
        assert len(result.unmatched_pumps) == 1  # 泵有记录
        assert len(result.unmatched_his) == 1  # HIS有记录

    def test_unmatched_pump_only(self):
        """测试泵有记录但HIS无记录的情况（A类异常）"""
        engine = TimeAlignmentEngine(time_window_minutes=15)

        pump_time = datetime(2024, 1, 15, 8, 0, 0)

        pump_event = PumpEventSchema(
            pump_id="PUMP-001",
            patient_id="P001",
            patient_name="张三",
            bed_id="ICU-01-01",
            medication_name="生理盐水",
            start_time=pump_time,
            end_time=datetime(2024, 1, 15, 12, 0, 0),
            preset_total_volume=500.0,
            actual_infused_volume=480.0,
            pause_events=[],
            rate_change_events=[],
            alert_events=[]
        )

        # 没有HIS记录
        result = engine.align([pump_event], [])

        assert len(result.matched_pairs) == 0
        assert len(result.unmatched_pumps) == 1
        assert len(result.unmatched_his) == 0

    def test_unmatched_his_only(self):
        """测试HIS有记录但泵无记录的情况（B类异常）"""
        engine = TimeAlignmentEngine(time_window_minutes=15)

        his_time = datetime(2024, 1, 15, 8, 0, 0)

        his_record = HisMedicationSchema(
            order_id="ORD001",
            patient_id="P001",
            patient_name="张三",
            bed_id="ICU-01-01",
            medication_name="生理盐水",
            dosage=500.0,
            dosage_unit="ml",
            route="静脉滴注",
            order_time=datetime(2024, 1, 15, 7, 50, 0),
            start_time=his_time,
            end_time=datetime(2024, 1, 15, 12, 0, 0),
            actual_volume=480.0,
            execution_status="completed"
        )

        # 没有泵记录
        result = engine.align([], [his_record])

        assert len(result.matched_pairs) == 0
        assert len(result.unmatched_pumps) == 0
        assert len(result.unmatched_his) == 1

    def test_multiple_pumps_to_one_his(self):
        """测试多个泵记录对应一个HIS记录（只应配对一个）"""
        engine = TimeAlignmentEngine(time_window_minutes=15)

        pump_time = datetime(2024, 1, 15, 8, 0, 0)
        his_time = datetime(2024, 1, 15, 8, 5, 0)

        pump1 = PumpEventSchema(
            pump_id="PUMP-001",
            patient_id="P001",
            patient_name="张三",
            bed_id="ICU-01-01",
            medication_name="生理盐水",
            start_time=pump_time,
            end_time=datetime(2024, 1, 15, 12, 0, 0),
            preset_total_volume=500.0,
            actual_infused_volume=480.0,
            pause_events=[],
            rate_change_events=[],
            alert_events=[]
        )

        pump2 = PumpEventSchema(
            pump_id="PUMP-002",
            patient_id="P001",
            patient_name="张三",
            bed_id="ICU-01-01",
            medication_name="生理盐水",
            start_time=pump_time + timedelta(minutes=10),
            end_time=datetime(2024, 1, 15, 12, 0, 0),
            preset_total_volume=500.0,
            actual_infused_volume=480.0,
            pause_events=[],
            rate_change_events=[],
            alert_events=[]
        )

        his_record = HisMedicationSchema(
            order_id="ORD001",
            patient_id="P001",
            patient_name="张三",
            bed_id="ICU-01-01",
            medication_name="生理盐水",
            dosage=500.0,
            dosage_unit="ml",
            route="静脉滴注",
            order_time=datetime(2024, 1, 15, 7, 50, 0),
            start_time=his_time,
            end_time=datetime(2024, 1, 15, 12, 0, 0),
            actual_volume=480.0,
            execution_status="completed"
        )

        result = engine.align([pump1, pump2], [his_record])

        assert len(result.matched_pairs) == 1  # 只能配对一个
        assert len(result.unmatched_pumps) == 1  # 另一个泵记录未匹配
        assert len(result.unmatched_his) == 0

    def test_multiple_patients(self):
        """测试多患者场景"""
        engine = TimeAlignmentEngine(time_window_minutes=15)

        pump_time = datetime(2024, 1, 15, 8, 0, 0)

        # 患者1的泵记录
        pump1 = PumpEventSchema(
            pump_id="PUMP-001",
            patient_id="P001",
            patient_name="张三",
            bed_id="ICU-01-01",
            medication_name="生理盐水",
            start_time=pump_time,
            end_time=datetime(2024, 1, 15, 12, 0, 0),
            preset_total_volume=500.0,
            actual_infused_volume=480.0,
            pause_events=[],
            rate_change_events=[],
            alert_events=[]
        )

        # 患者2的泵记录
        pump2 = PumpEventSchema(
            pump_id="PUMP-002",
            patient_id="P002",
            patient_name="李四",
            bed_id="ICU-01-02",
            medication_name="葡萄糖",
            start_time=pump_time,
            end_time=datetime(2024, 1, 15, 12, 0, 0),
            preset_total_volume=500.0,
            actual_infused_volume=480.0,
            pause_events=[],
            rate_change_events=[],
            alert_events=[]
        )

        # 患者1的HIS记录
        his1 = HisMedicationSchema(
            order_id="ORD001",
            patient_id="P001",
            patient_name="张三",
            bed_id="ICU-01-01",
            medication_name="生理盐水",
            dosage=500.0,
            dosage_unit="ml",
            route="静脉滴注",
            order_time=datetime(2024, 1, 15, 7, 50, 0),
            start_time=pump_time,
            end_time=datetime(2024, 1, 15, 12, 0, 0),
            actual_volume=480.0,
            execution_status="completed"
        )

        # 患者3的HIS记录（无对应泵记录）
        his2 = HisMedicationSchema(
            order_id="ORD002",
            patient_id="P003",
            patient_name="王五",
            bed_id="ICU-01-03",
            medication_name="甲硝唑",
            dosage=250.0,
            dosage_unit="ml",
            route="静脉滴注",
            order_time=datetime(2024, 1, 15, 7, 50, 0),
            start_time=pump_time,
            end_time=datetime(2024, 1, 15, 12, 0, 0),
            actual_volume=250.0,
            execution_status="completed"
        )

        result = engine.align([pump1, pump2], [his1, his2])

        assert len(result.matched_pairs) == 1  # 只有P001配对成功
        assert len(result.unmatched_pumps) == 1  # P002泵记录未匹配
        assert len(result.unmatched_his) == 1  # P003 HIS记录未匹配

    def test_custom_time_window(self):
        """测试自定义时间窗"""
        engine = TimeAlignmentEngine(time_window_minutes=30)

        pump_time = datetime(2024, 1, 15, 8, 0, 0)
        # 时间差25分钟，在30分钟容差内
        his_time = datetime(2024, 1, 15, 8, 25, 0)

        pump_event = PumpEventSchema(
            pump_id="PUMP-001",
            patient_id="P001",
            patient_name="张三",
            bed_id="ICU-01-01",
            medication_name="生理盐水",
            start_time=pump_time,
            end_time=datetime(2024, 1, 15, 12, 0, 0),
            preset_total_volume=500.0,
            actual_infused_volume=480.0,
            pause_events=[],
            rate_change_events=[],
            alert_events=[]
        )

        his_record = HisMedicationSchema(
            order_id="ORD001",
            patient_id="P001",
            patient_name="张三",
            bed_id="ICU-01-01",
            medication_name="生理盐水",
            dosage=500.0,
            dosage_unit="ml",
            route="静脉滴注",
            order_time=datetime(2024, 1, 15, 7, 50, 0),
            start_time=his_time,
            end_time=datetime(2024, 1, 15, 12, 0, 0),
            actual_volume=480.0,
            execution_status="completed"
        )

        result = engine.align([pump_event], [his_record])

        assert len(result.matched_pairs) == 1
        assert result.matched_pairs[0].time_diff_minutes == 25.0

    def test_empty_inputs(self):
        """测试空输入"""
        engine = TimeAlignmentEngine(time_window_minutes=15)

        result = engine.align([], [])

        assert len(result.matched_pairs) == 0
        assert len(result.unmatched_pumps) == 0
        assert len(result.unmatched_his) == 0
        assert result.total_pump_records == 0
        assert result.total_his_records == 0

    def test_alignment_summary(self):
        """测试摘要生成"""
        engine = TimeAlignmentEngine(time_window_minutes=15)

        pump_time = datetime(2024, 1, 15, 8, 0, 0)

        pump_event = PumpEventSchema(
            pump_id="PUMP-001",
            patient_id="P001",
            patient_name="张三",
            bed_id="ICU-01-01",
            medication_name="生理盐水",
            start_time=pump_time,
            end_time=datetime(2024, 1, 15, 12, 0, 0),
            preset_total_volume=500.0,
            actual_infused_volume=480.0,
            pause_events=[],
            rate_change_events=[],
            alert_events=[]
        )

        result = engine.align([pump_event], [])

        summary = engine.get_alignment_summary(result)

        assert "泵记录总数: 1" in summary
        assert "HIS记录总数: 0" in summary
        assert "泵有记录但HIS无匹配: 1" in summary
