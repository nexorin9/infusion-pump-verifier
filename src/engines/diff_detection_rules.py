"""
差异检测规则引擎
检测输液泵记录与HIS给药记录之间的差异类型：
- A类：泵有记录但HIS无记账
- B类：HIS记账但泵无记录
- C类：剂量不一致（超过阈值）
- D类：时间差超过阈值
"""

from dataclasses import dataclass, field
from datetime import timedelta
from enum import Enum
from typing import List, Optional

from ..data_adapters.pump_schema import PumpEventSchema
from ..data_adapters.his_schema import HisMedicationSchema
from .time_alignment_engine import AlignmentResult, AlignmentPair


class DiffType(Enum):
    """差异类型枚举"""
    TYPE_A_PUMP_ONLY = "A"  # 泵有记录但HIS无记账
    TYPE_B_HIS_ONLY = "B"   # HIS记账但泵无记录
    TYPE_C_DOSAGE_MISMATCH = "C"  # 剂量不一致
    TYPE_D_TIME_MISMATCH = "D"    # 时间差超过阈值


class DiffSeverity(Enum):
    """差异严重级别枚举"""
    INFO = "info"       # 信息级别
    WARNING = "warning" # 警告级别
    CRITICAL = "critical"  # 严重级别


@dataclass
class DiffItem:
    """差异条目"""
    diff_type: DiffType
    severity: DiffSeverity
    pump_event: Optional[PumpEventSchema] = None
    his_record: Optional[HisMedicationSchema] = None
    details: str = ""

    def to_dict(self) -> dict:
        """转换为字典格式"""
        return {
            "diff_type": self.diff_type.value,
            "severity": self.severity.value,
            "patient_id": (
                self.pump_event.patient_id
                if self.pump_event
                else (self.his_record.patient_id if self.his_record else None)
            ),
            "patient_name": (
                self.pump_event.patient_name
                if self.pump_event
                else (self.his_record.patient_name if self.his_record else None)
            ),
            "bed_id": (
                self.pump_event.bed_id
                if self.pump_event
                else (self.his_record.bed_id if self.his_record else None)
            ),
            "medication_name": (
                self.pump_event.medication_name
                if self.pump_event
                else (self.his_record.medication_name if self.his_record else None)
            ),
            "details": self.details
        }


class DiffDetectionEngine:
    """差异检测规则引擎

    基于时间轴对齐结果，检测并分类差异类型
    """

    def __init__(
        self,
        dosage_threshold_ml: float = 10.0,
        time_threshold_minutes: float = 15.0
    ):
        """初始化差异检测引擎

        Args:
            dosage_threshold_ml: 剂量差异阈值（ml），默认10ml
            time_threshold_minutes: 时间差异阈值（分钟），默认15分钟
        """
        self.dosage_threshold_ml = dosage_threshold_ml
        self.time_threshold_minutes = time_threshold_minutes

    def detect(self, alignment_result: AlignmentResult) -> List[DiffItem]:
        """检测所有差异

        Args:
            alignment_result: 时间轴对齐结果

        Returns:
            DiffItem 列表
        """
        diff_items: List[DiffItem] = []

        # A类：泵有记录但HIS无匹配
        diff_items.extend(self._detect_type_a(alignment_result.unmatched_pumps))

        # B类：HIS有记录但泵无匹配
        diff_items.extend(self._detect_type_b(alignment_result.unmatched_his))

        # C类+D类：配对成功后的差异检测
        diff_items.extend(self._detect_type_c_and_d(alignment_result.matched_pairs))

        return diff_items

    def _detect_type_a(
        self,
        unmatched_pumps: List[PumpEventSchema]
    ) -> List[DiffItem]:
        """A类差异检测：泵有记录但HIS无记账

        Args:
            unmatched_pumps: 未匹配的泵事件列表

        Returns:
            A类差异列表
        """
        diff_items = []

        for pump in unmatched_pumps:
            # 根据实际输注量和预设量的差异判断严重级别
            volume_diff = abs(pump.preset_total_volume - pump.actual_infused_volume)

            if pump.actual_infused_volume > pump.preset_total_volume:
                # 实际输注量超过预设，可能是多计费
                severity = DiffSeverity.CRITICAL
                detail_template = (
                    "泵记录实际输注量 {actual}ml 超过预设总量 {preset}ml，"
                    "但HIS无对应记账记录"
                )
            elif volume_diff > self.dosage_threshold_ml * 2:
                # 差异较大
                severity = DiffSeverity.WARNING
                detail_template = (
                    "泵记录（预设{preset}ml，实际{actual}ml）"
                    "在HIS中未找到对应记账记录"
                )
            else:
                # 差异较小，可能是正常情况
                severity = DiffSeverity.INFO
                detail_template = (
                    "泵记录（预设{preset}ml，实际{actual}ml）"
                    "在HIS中未找到对应记账记录"
                )

            diff_item = DiffItem(
                diff_type=DiffType.TYPE_A_PUMP_ONLY,
                severity=severity,
                pump_event=pump,
                his_record=None,
                details=detail_template.format(
                    preset=pump.preset_total_volume,
                    actual=pump.actual_infused_volume
                )
            )
            diff_items.append(diff_item)

        return diff_items

    def _detect_type_b(
        self,
        unmatched_his: List[HisMedicationSchema]
    ) -> List[DiffItem]:
        """B类差异检测：HIS记账但泵无记录

        Args:
            unmatched_his: 未匹配的HIS记录列表

        Returns:
            B类差异列表
        """
        diff_items = []

        for his in unmatched_his:
            # 根据执行状态和剂量判断严重级别
            if his.execution_status == "completed":
                if his.actual_volume and his.actual_volume > 0:
                    # 已执行但无泵记录，可能是漏计费
                    severity = DiffSeverity.CRITICAL
                else:
                    severity = DiffSeverity.WARNING
            elif his.execution_status == "pending":
                # 待执行，可能是还没开始
                severity = DiffSeverity.INFO
            else:
                severity = DiffSeverity.WARNING

            detail_template = (
                "HIS记录（{medication}，剂量{dosage}{unit}，状态{status}）"
                "在输液泵中未找到对应记录"
            )

            diff_item = DiffItem(
                diff_type=DiffType.TYPE_B_HIS_ONLY,
                severity=severity,
                pump_event=None,
                his_record=his,
                details=detail_template.format(
                    medication=his.medication_name,
                    dosage=his.dosage,
                    unit=his.dosage_unit,
                    status=his.execution_status
                )
            )
            diff_items.append(diff_item)

        return diff_items

    def _detect_type_c_and_d(
        self,
        matched_pairs: List[AlignmentPair]
    ) -> List[DiffItem]:
        """C类+D类差异检测：配对成功后的剂量和时间差异

        Args:
            matched_pairs: 成功配对的记录对列表

        Returns:
            C类+D类差异列表
        """
        diff_items = []

        for pair in matched_pairs:
            pump = pair.pump_event
            his = pair.his_record

            # C类：剂量差异检测
            volume_diff = abs(pump.actual_infused_volume - (his.actual_volume or his.dosage))
            if volume_diff > self.dosage_threshold_ml:
                # 判断严重级别
                if volume_diff > self.dosage_threshold_ml * 3:
                    severity = DiffSeverity.CRITICAL
                elif volume_diff > self.dosage_threshold_ml * 2:
                    severity = DiffSeverity.WARNING
                else:
                    severity = DiffSeverity.INFO

                detail_template = (
                    "配对成功但剂量差异 {diff}ml 超过阈值 {threshold}ml："
                    "泵记录实际输注 {pump_vol}ml，HIS记录剂量 {his_vol}{his_unit}"
                )

                diff_item = DiffItem(
                    diff_type=DiffType.TYPE_C_DOSAGE_MISMATCH,
                    severity=severity,
                    pump_event=pump,
                    his_record=his,
                    details=detail_template.format(
                        diff=round(volume_diff, 1),
                        threshold=self.dosage_threshold_ml,
                        pump_vol=pump.actual_infused_volume,
                        his_vol=his.actual_volume or his.dosage,
                        his_unit=his.dosage_unit
                    )
                )
                diff_items.append(diff_item)

            # D类：时间差异检测
            time_diff_minutes = pair.time_diff_minutes
            if time_diff_minutes > self.time_threshold_minutes:
                # 判断严重级别
                if time_diff_minutes > self.time_threshold_minutes * 2:
                    severity = DiffSeverity.CRITICAL
                elif time_diff_minutes > self.time_threshold_minutes * 1.5:
                    severity = DiffSeverity.WARNING
                else:
                    severity = DiffSeverity.INFO

                detail_template = (
                    "配对成功但开始时间差 {diff:.1f} 分钟超过阈值 {threshold} 分钟："
                    "泵记录开始时间 {pump_time}，HIS记录开始时间 {his_time}"
                )

                diff_item = DiffItem(
                    diff_type=DiffType.TYPE_D_TIME_MISMATCH,
                    severity=severity,
                    pump_event=pump,
                    his_record=his,
                    details=detail_template.format(
                        diff=time_diff_minutes,
                        threshold=self.time_threshold_minutes,
                        pump_time=pump.start_time.strftime("%Y-%m-%d %H:%M"),
                        his_time=his.start_time.strftime("%Y-%m-%d %H:%M")
                    )
                )
                diff_items.append(diff_item)

        return diff_items

    def get_diff_summary(self, diff_items: List[DiffItem]) -> str:
        """获取差异统计摘要

        Args:
            diff_items: 差异列表

        Returns:
            格式化的统计摘要
        """
        if not diff_items:
            return "未检测到任何差异"

        # 统计各类差异数量
        type_counts = {dt.value: 0 for dt in DiffType}
        severity_counts = {ds.value: 0 for ds in DiffSeverity}

        for item in diff_items:
            type_counts[item.diff_type.value] += 1
            severity_counts[item.severity.value] += 1

        total = len(diff_items)
        lines = [
            "=" * 50,
            "差异检测结果摘要",
            "=" * 50,
            f"差异总数: {total}",
            "-" * 30,
            "按类型统计:",
            f"  A类（泵有HIS无）: {type_counts['A']} 条",
            f"  B类（HIS有泵无）: {type_counts['B']} 条",
            f"  C类（剂量不一致）: {type_counts['C']} 条",
            f"  D类（时间不一致）: {type_counts['D']} 条",
            "-" * 30,
            "按严重级别统计:",
            f"  严重（critical）: {severity_counts['critical']} 条",
            f"  警告（warning）: {severity_counts['warning']} 条",
            f"  提示（info）: {severity_counts['info']} 条",
            "=" * 50,
        ]
        return "\n".join(lines)

    def filter_by_type(
        self,
        diff_items: List[DiffItem],
        diff_type: DiffType
    ) -> List[DiffItem]:
        """按差异类型筛选

        Args:
            diff_items: 差异列表
            diff_type: 目标差异类型

        Returns:
            筛选后的差异列表
        """
        return [item for item in diff_items if item.diff_type == diff_type]

    def filter_by_severity(
        self,
        diff_items: List[DiffItem],
        severity: DiffSeverity
    ) -> List[DiffItem]:
        """按严重级别筛选

        Args:
            diff_items: 差异列表
            severity: 目标严重级别

        Returns:
            筛选后的差异列表
        """
        return [item for item in diff_items if item.severity == severity]

    def filter_by_patient(
        self,
        diff_items: List[DiffItem],
        patient_id: str
    ) -> List[DiffItem]:
        """按患者ID筛选

        Args:
            diff_items: 差异列表
            patient_id: 目标患者ID

        Returns:
            筛选后的差异列表
        """
        return [
            item for item in diff_items
            if (item.pump_event and item.pump_event.patient_id == patient_id)
            or (item.his_record and item.his_record.patient_id == patient_id)
        ]