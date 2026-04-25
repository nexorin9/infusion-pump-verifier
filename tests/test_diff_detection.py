"""
差异检测规则引擎单元测试
"""

from datetime import datetime, timedelta

import pytest

from src.data_adapters.pump_schema import PumpEventSchema
from src.data_adapters.his_schema import HisMedicationSchema
from src.engines.time_alignment_engine import (
    AlignmentResult, AlignmentPair, TimeAlignmentEngine
)
from src.engines.diff_detection_rules import (
    DiffDetectionEngine, DiffType, DiffSeverity, DiffItem
)


class TestDiffDetectionEngine:
    """DiffDetectionEngine 单元测试"""

    @pytest.fixture
    def engine(self):
        """创建差异检测引擎实例（默认阈值）"""
        return DiffDetectionEngine(
            dosage_threshold_ml=10.0,
            time_threshold_minutes=15.0
        )

    @pytest.fixture
    def engine_custom(self):
        """创建自定义阈值的差异检测引擎"""
        return DiffDetectionEngine(
            dosage_threshold_ml=5.0,
            time_threshold_minutes=10.0
        )

    # ---- A类差异测试（泵有HIS无）----

    def test_detect_type_a_normal_execution(self, engine):
        """A类：泵有记录但HIS无记账 - 正常执行"""
        # 泵记录：实际输注量接近预设量
        pump = PumpEventSchema(
            pump_id="PUMP-001",
            patient_id="P20240001",
            patient_name="张三",
            bed_id="ICU-01-03",
            medication_name="生理盐水",
            start_time=datetime(2024, 1, 15, 8, 0),
            end_time=datetime(2024, 1, 15, 12, 0),
            preset_total_volume=500.0,
            actual_infused_volume=480.0
        )

        # 无HIS匹配
        alignment_result = AlignmentResult(
            matched_pairs=[],
            unmatched_pumps=[pump],
            unmatched_his=[],
            total_pump_records=1,
            total_his_records=0
        )

        diffs = engine.detect(alignment_result)

        assert len(diffs) == 1
        assert diffs[0].diff_type == DiffType.TYPE_A_PUMP_ONLY
        assert diffs[0].severity == DiffSeverity.INFO
        assert diffs[0].pump_event == pump
        assert "未找到对应记账记录" in diffs[0].details

    def test_detect_type_a_over_infusion(self, engine):
        """A类：实际输注量超过预设量 - 严重"""
        pump = PumpEventSchema(
            pump_id="PUMP-001",
            patient_id="P20240001",
            patient_name="张三",
            bed_id="ICU-01-03",
            medication_name="生理盐水",
            start_time=datetime(2024, 1, 15, 8, 0),
            preset_total_volume=500.0,
            actual_infused_volume=550.0  # 超过预设
        )

        alignment_result = AlignmentResult(
            matched_pairs=[],
            unmatched_pumps=[pump],
            unmatched_his=[],
            total_pump_records=1,
            total_his_records=0
        )

        diffs = engine.detect(alignment_result)

        assert len(diffs) == 1
        assert diffs[0].diff_type == DiffType.TYPE_A_PUMP_ONLY
        assert diffs[0].severity == DiffSeverity.CRITICAL

    # ---- B类差异测试（HIS有泵无）----

    def test_detect_type_b_completed_no_pump(self, engine):
        """B类：HIS已执行但泵无记录 - 严重"""
        his = HisMedicationSchema(
            order_id="ORD202401150001",
            patient_id="P20240001",
            patient_name="张三",
            bed_id="ICU-01-03",
            medication_name="生理盐水",
            dosage=500.0,
            dosage_unit="ml",
            route="静脉滴注",
            order_time=datetime(2024, 1, 15, 7, 30),
            start_time=datetime(2024, 1, 15, 8, 0),
            end_time=datetime(2024, 1, 15, 12, 0),
            actual_volume=480.0,
            nurse_id="N20240015",
            nurse_name="李护士",
            execution_status="completed"
        )

        alignment_result = AlignmentResult(
            matched_pairs=[],
            unmatched_pumps=[],
            unmatched_his=[his],
            total_pump_records=0,
            total_his_records=1
        )

        diffs = engine.detect(alignment_result)

        assert len(diffs) == 1
        assert diffs[0].diff_type == DiffType.TYPE_B_HIS_ONLY
        assert diffs[0].severity == DiffSeverity.CRITICAL
        assert diffs[0].his_record == his
        assert "未找到对应记录" in diffs[0].details

    def test_detect_type_b_pending(self, engine):
        """B类：HIS待执行但泵无记录 - 提示"""
        his = HisMedicationSchema(
            order_id="ORD202401150001",
            patient_id="P20240001",
            patient_name="张三",
            bed_id="ICU-01-03",
            medication_name="生理盐水",
            dosage=500.0,
            dosage_unit="ml",
            route="静脉滴注",
            order_time=datetime(2024, 1, 15, 7, 30),
            start_time=datetime(2024, 1, 15, 8, 0),
            actual_volume=None,
            execution_status="pending"
        )

        alignment_result = AlignmentResult(
            matched_pairs=[],
            unmatched_pumps=[],
            unmatched_his=[his],
            total_pump_records=0,
            total_his_records=1
        )

        diffs = engine.detect(alignment_result)

        assert len(diffs) == 1
        assert diffs[0].diff_type == DiffType.TYPE_B_HIS_ONLY
        assert diffs[0].severity == DiffSeverity.INFO

    # ---- C类差异测试（剂量不一致）----

    def test_detect_type_c_dosage_mismatch_small(self, engine):
        """C类：剂量差异小于阈值 - 无差异"""
        pump = self._create_pump_with_times(
            patient_id="P20240001",
            start_time=datetime(2024, 1, 15, 8, 0),
            actual_volume=485.0  # 与HIS的480ml差5ml，小于阈值10ml
        )
        his = self._create_his_with_times(
            patient_id="P20240001",
            start_time=datetime(2024, 1, 15, 8, 0),
            dosage=500.0,
            actual_volume=480.0
        )

        pair = AlignmentPair(
            pump_event=pump,
            his_record=his,
            time_diff_minutes=0.0
        )

        alignment_result = AlignmentResult(
            matched_pairs=[pair],
            unmatched_pumps=[],
            unmatched_his=[],
            total_pump_records=1,
            total_his_records=1
        )

        diffs = engine.detect(alignment_result)
        type_c_diffs = [d for d in diffs if d.diff_type == DiffType.TYPE_C_DOSAGE_MISMATCH]
        assert len(type_c_diffs) == 0

    def test_detect_type_c_dosage_mismatch_exceeds_threshold(self, engine):
        """C类：剂量差异超过阈值 - 检测到差异"""
        pump = self._create_pump_with_times(
            patient_id="P20240001",
            start_time=datetime(2024, 1, 15, 8, 0),
            actual_volume=475.0  # 与HIS的500ml差25ml，介于阈值*2和*3之间，为WARNING
        )
        his = self._create_his_with_times(
            patient_id="P20240001",
            start_time=datetime(2024, 1, 15, 8, 0),
            dosage=500.0,
            actual_volume=500.0
        )

        pair = AlignmentPair(
            pump_event=pump,
            his_record=his,
            time_diff_minutes=0.0
        )

        alignment_result = AlignmentResult(
            matched_pairs=[pair],
            unmatched_pumps=[],
            unmatched_his=[],
            total_pump_records=1,
            total_his_records=1
        )

        diffs = engine.detect(alignment_result)
        type_c_diffs = [d for d in diffs if d.diff_type == DiffType.TYPE_C_DOSAGE_MISMATCH]

        assert len(type_c_diffs) == 1
        assert type_c_diffs[0].severity == DiffSeverity.WARNING
        assert "剂量差异 25" in type_c_diffs[0].details

    def test_detect_type_c_dosage_mismatch_critical(self, engine):
        """C类：剂量差异超过阈值3倍 - 严重级别"""
        pump = self._create_pump_with_times(
            patient_id="P20240001",
            start_time=datetime(2024, 1, 15, 8, 0),
            actual_volume=400.0  # 与HIS的500ml差100ml，超过阈值10ml*3=30ml
        )
        his = self._create_his_with_times(
            patient_id="P20240001",
            start_time=datetime(2024, 1, 15, 8, 0),
            dosage=500.0,
            actual_volume=500.0
        )

        pair = AlignmentPair(
            pump_event=pump,
            his_record=his,
            time_diff_minutes=0.0
        )

        alignment_result = AlignmentResult(
            matched_pairs=[pair],
            unmatched_pumps=[],
            unmatched_his=[],
            total_pump_records=1,
            total_his_records=1
        )

        diffs = engine.detect(alignment_result)
        type_c_diffs = [d for d in diffs if d.diff_type == DiffType.TYPE_C_DOSAGE_MISMATCH]

        assert len(type_c_diffs) == 1
        assert type_c_diffs[0].severity == DiffSeverity.CRITICAL

    # ---- D类差异测试（时间不一致）----

    def test_detect_type_d_time_mismatch_within_threshold(self, engine):
        """D类：时间差异在阈值内 - 无差异"""
        pump = self._create_pump_with_times(
            patient_id="P20240001",
            start_time=datetime(2024, 1, 15, 8, 10),  # 差10分钟
            actual_volume=480.0
        )
        his = self._create_his_with_times(
            patient_id="P20240001",
            start_time=datetime(2024, 1, 15, 8, 0),  # 基准
            dosage=500.0,
            actual_volume=480.0
        )

        pair = AlignmentPair(
            pump_event=pump,
            his_record=his,
            time_diff_minutes=10.0  # 小于阈值15分钟
        )

        alignment_result = AlignmentResult(
            matched_pairs=[pair],
            unmatched_pumps=[],
            unmatched_his=[],
            total_pump_records=1,
            total_his_records=1
        )

        diffs = engine.detect(alignment_result)
        type_d_diffs = [d for d in diffs if d.diff_type == DiffType.TYPE_D_TIME_MISMATCH]
        assert len(type_d_diffs) == 0

    def test_detect_type_d_time_mismatch_exceeds_threshold(self, engine):
        """D类：时间差异超过阈值 - 检测到差异"""
        pump = self._create_pump_with_times(
            patient_id="P20240001",
            start_time=datetime(2024, 1, 15, 8, 30),  # 差30分钟
            actual_volume=480.0
        )
        his = self._create_his_with_times(
            patient_id="P20240001",
            start_time=datetime(2024, 1, 15, 8, 0),  # 基准
            dosage=500.0,
            actual_volume=480.0
        )

        pair = AlignmentPair(
            pump_event=pump,
            his_record=his,
            time_diff_minutes=30.0  # 超过阈值15分钟
        )

        alignment_result = AlignmentResult(
            matched_pairs=[pair],
            unmatched_pumps=[],
            unmatched_his=[],
            total_pump_records=1,
            total_his_records=1
        )

        diffs = engine.detect(alignment_result)
        type_d_diffs = [d for d in diffs if d.diff_type == DiffType.TYPE_D_TIME_MISMATCH]

        assert len(type_d_diffs) == 1
        assert type_d_diffs[0].severity == DiffSeverity.WARNING
        assert "时间差 30.0" in type_d_diffs[0].details

    # ---- 混合差异测试 ----

    def test_detect_multiple_types(self, engine):
        """测试同时检测多种类型差异"""
        # P20240001: 配对成功，但剂量差25ml > 10ml -> C类
        pump1 = self._create_pump_with_times("P20240001", datetime(2024, 1, 15, 8, 0), 475.0)
        his1 = self._create_his_with_times("P20240001", datetime(2024, 1, 15, 8, 0), 500.0, 500.0)
        # P20240002: 泵有 HIS无 -> A类
        pump2 = self._create_pump_with_times("P20240002", datetime(2024, 1, 15, 9, 0), 300.0)
        # P20240003: HIS有 泵无 -> B类
        his3 = self._create_his_with_times("P20240003", datetime(2024, 1, 15, 10, 0), 200.0, 200.0)

        pair1 = AlignmentPair(pump_event=pump1, his_record=his1, time_diff_minutes=0.0)

        alignment_result = AlignmentResult(
            matched_pairs=[pair1],
            unmatched_pumps=[pump2],
            unmatched_his=[his3],
            total_pump_records=2,
            total_his_records=2
        )

        diffs = engine.detect(alignment_result)

        assert len(diffs) == 3
        diff_types = {d.diff_type for d in diffs}
        assert DiffType.TYPE_A_PUMP_ONLY in diff_types
        assert DiffType.TYPE_B_HIS_ONLY in diff_types
        assert DiffType.TYPE_C_DOSAGE_MISMATCH in diff_types

    # ---- 辅助方法 ----

    def _create_pump_with_times(
        self,
        patient_id: str,
        start_time: datetime,
        actual_volume: float
    ) -> PumpEventSchema:
        """创建带时间的泵事件"""
        return PumpEventSchema(
            pump_id=f"PUMP-{patient_id[-4:]}",
            patient_id=patient_id,
            patient_name="测试患者",
            bed_id="ICU-01-01",
            medication_name="生理盐水",
            start_time=start_time,
            end_time=start_time + timedelta(hours=4),
            preset_total_volume=500.0,
            actual_infused_volume=actual_volume
        )

    def _create_his_with_times(
        self,
        patient_id: str,
        start_time: datetime,
        dosage: float,
        actual_volume: float
    ) -> HisMedicationSchema:
        """创建带时间的HIS记录"""
        return HisMedicationSchema(
            order_id=f"ORD-{patient_id[-4:]}-{start_time.strftime('%H%M')}",
            patient_id=patient_id,
            patient_name="测试患者",
            bed_id="ICU-01-01",
            medication_name="生理盐水",
            dosage=dosage,
            dosage_unit="ml",
            route="静脉滴注",
            order_time=start_time - timedelta(minutes=30),
            start_time=start_time,
            end_time=start_time + timedelta(hours=4),
            actual_volume=actual_volume,
            nurse_id="N20240001",
            nurse_name="测试护士",
            execution_status="completed"
        )


class TestDiffItem:
    """DiffItem 数据类测试"""

    def test_diff_item_to_dict(self):
        """测试 DiffItem 转换为字典"""
        pump = PumpEventSchema(
            pump_id="PUMP-001",
            patient_id="P20240001",
            patient_name="张三",
            bed_id="ICU-01-03",
            medication_name="生理盐水",
            start_time=datetime(2024, 1, 15, 8, 0),
            preset_total_volume=500.0,
            actual_infused_volume=480.0
        )

        diff_item = DiffItem(
            diff_type=DiffType.TYPE_A_PUMP_ONLY,
            severity=DiffSeverity.INFO,
            pump_event=pump,
            details="测试差异"
        )

        result = diff_item.to_dict()

        assert result["diff_type"] == "A"
        assert result["severity"] == "info"
        assert result["patient_id"] == "P20240001"
        assert result["patient_name"] == "张三"
        assert result["medication_name"] == "生理盐水"
        assert result["details"] == "测试差异"


class TestDiffSummary:
    """差异摘要测试"""

    def test_get_diff_summary_empty(self):
        """无差异时的摘要"""
        engine = DiffDetectionEngine()
        summary = engine.get_diff_summary([])

        assert "未检测到任何差异" in summary

    def test_get_diff_summary_with_diffs(self):
        """有差异时的摘要"""
        engine = DiffDetectionEngine()

        pump = PumpEventSchema(
            pump_id="PUMP-001",
            patient_id="P20240001",
            patient_name="张三",
            bed_id="ICU-01-03",
            medication_name="生理盐水",
            start_time=datetime(2024, 1, 15, 8, 0),
            preset_total_volume=500.0,
            actual_infused_volume=480.0
        )

        diffs = [
            DiffItem(
                diff_type=DiffType.TYPE_A_PUMP_ONLY,
                severity=DiffSeverity.INFO,
                pump_event=pump,
                details="测试"
            ),
            DiffItem(
                diff_type=DiffType.TYPE_B_HIS_ONLY,
                severity=DiffSeverity.WARNING,
                his_record=HisMedicationSchema(
                    order_id="ORD001",
                    patient_id="P20240002",
                    patient_name="李四",
                    bed_id="ICU-01-04",
                    medication_name="葡萄糖",
                    dosage=250.0,
                    dosage_unit="ml",
                    route="静脉滴注",
                    order_time=datetime(2024, 1, 15, 7, 0),
                    start_time=datetime(2024, 1, 15, 7, 30),
                    execution_status="pending"
                ),
                details="测试"
            )
        ]

        summary = engine.get_diff_summary(diffs)

        assert "差异总数: 2" in summary
        assert "A类（泵有HIS无）: 1" in summary
        assert "B类（HIS有泵无）: 1" in summary


class TestFilters:
    """筛选功能测试"""

    def test_filter_by_type(self):
        """按类型筛选"""
        engine = DiffDetectionEngine()

        diffs = [
            DiffItem(diff_type=DiffType.TYPE_A_PUMP_ONLY, severity=DiffSeverity.INFO),
            DiffItem(diff_type=DiffType.TYPE_B_HIS_ONLY, severity=DiffSeverity.INFO),
            DiffItem(diff_type=DiffType.TYPE_A_PUMP_ONLY, severity=DiffSeverity.WARNING),
        ]

        result = engine.filter_by_type(diffs, DiffType.TYPE_A_PUMP_ONLY)
        assert len(result) == 2

    def test_filter_by_severity(self):
        """按严重级别筛选"""
        engine = DiffDetectionEngine()

        diffs = [
            DiffItem(diff_type=DiffType.TYPE_A_PUMP_ONLY, severity=DiffSeverity.INFO),
            DiffItem(diff_type=DiffType.TYPE_B_HIS_ONLY, severity=DiffSeverity.CRITICAL),
            DiffItem(diff_type=DiffType.TYPE_A_PUMP_ONLY, severity=DiffSeverity.INFO),
        ]

        result = engine.filter_by_severity(diffs, DiffSeverity.INFO)
        assert len(result) == 2

    def test_filter_by_patient(self):
        """按患者ID筛选"""
        engine = DiffDetectionEngine()

        pump1 = PumpEventSchema(
            pump_id="PUMP-001",
            patient_id="P20240001",
            patient_name="张三",
            bed_id="ICU-01-03",
            medication_name="生理盐水",
            start_time=datetime(2024, 1, 15, 8, 0),
            preset_total_volume=500.0,
            actual_infused_volume=480.0
        )

        pump2 = PumpEventSchema(
            pump_id="PUMP-002",
            patient_id="P20240002",
            patient_name="李四",
            bed_id="ICU-01-04",
            medication_name="葡萄糖",
            start_time=datetime(2024, 1, 15, 9, 0),
            preset_total_volume=250.0,
            actual_infused_volume=240.0
        )

        diffs = [
            DiffItem(diff_type=DiffType.TYPE_A_PUMP_ONLY, severity=DiffSeverity.INFO, pump_event=pump1),
            DiffItem(diff_type=DiffType.TYPE_A_PUMP_ONLY, severity=DiffSeverity.INFO, pump_event=pump2),
        ]

        result = engine.filter_by_patient(diffs, "P20240001")
        assert len(result) == 1
        assert result[0].pump_event.patient_id == "P20240001"