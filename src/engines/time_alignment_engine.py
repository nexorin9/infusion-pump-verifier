"""
时间轴对齐引擎
将输液泵事件与HIS给药记录在时间轴上对齐，配对匹配记录，标记未匹配记录
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Tuple, Optional, Dict
from itertools import combinations

from ..data_adapters.pump_schema import PumpEventSchema
from ..data_adapters.his_schema import HisMedicationSchema


@dataclass
class AlignmentPair:
    """配对结果：泵事件与HIS记录的配对"""
    pump_event: PumpEventSchema
    his_record: HisMedicationSchema
    time_diff_minutes: float  # 开始时间差（分钟）
    is_matched: bool = True


@dataclass
class AlignmentResult:
    """对齐结果：包含配对记录和未匹配记录"""
    matched_pairs: List[AlignmentPair]  # 成功配对的记录对
    unmatched_pumps: List[PumpEventSchema]  # 泵有记录但HIS无匹配
    unmatched_his: List[HisMedicationSchema]  # HIS有记录但泵无匹配
    total_pump_records: int
    total_his_records: int


class TimeAlignmentEngine:
    """时间轴对齐引擎

    按患者ID匹配输液泵事件与HIS记录，以给药开始时间为基准做时间窗对齐
    """

    def __init__(self, time_window_minutes: int = 15):
        """初始化对齐引擎

        Args:
            time_window_minutes: 时间窗容差（分钟），默认15分钟
        """
        self.time_window_minutes = time_window_minutes
        self.time_window_delta = timedelta(minutes=time_window_minutes)

    def align(
        self,
        pump_events: List[PumpEventSchema],
        his_records: List[HisMedicationSchema]
    ) -> AlignmentResult:
        """对齐输液泵事件与HIS给药记录

        Args:
            pump_events: 输液泵事件列表
            his_records: HIS给药记录列表

        Returns:
            AlignmentResult: 对齐结果
        """
        # 按患者ID分组
        pump_by_patient = self._group_by_patient_id(pump_events)
        his_by_patient = self._group_by_patient_id_his(his_records)

        # 获取所有患者ID
        all_patients = set(pump_by_patient.keys()) | set(his_by_patient.keys())

        matched_pairs: List[AlignmentPair] = []
        unmatched_pumps: List[PumpEventSchema] = []
        unmatched_his: List[HisMedicationSchema] = []

        for patient_id in all_patients:
            patient_pumps = pump_by_patient.get(patient_id, [])
            patient_his = his_by_patient.get(patient_id, [])

            # 对该患者进行配对
            pairs, un_pumps, un_his = self._align_patient_records(
                patient_pumps, patient_his
            )
            matched_pairs.extend(pairs)
            unmatched_pumps.extend(un_pumps)
            unmatched_his.extend(un_his)

        return AlignmentResult(
            matched_pairs=matched_pairs,
            unmatched_pumps=unmatched_pumps,
            unmatched_his=unmatched_his,
            total_pump_records=len(pump_events),
            total_his_records=len(his_records)
        )

    def _group_by_patient_id(
        self,
        pump_events: List[PumpEventSchema]
    ) -> Dict[str, List[PumpEventSchema]]:
        """按患者ID分组泵事件"""
        grouped: Dict[str, List[PumpEventSchema]] = {}
        for event in pump_events:
            if event.patient_id not in grouped:
                grouped[event.patient_id] = []
            grouped[event.patient_id].append(event)
        # 按开始时间排序
        for pid in grouped:
            grouped[pid].sort(key=lambda x: x.start_time)
        return grouped

    def _group_by_patient_id_his(
        self,
        his_records: List[HisMedicationSchema]
    ) -> Dict[str, List[HisMedicationSchema]]:
        """按患者ID分组HIS记录"""
        grouped: Dict[str, List[HisMedicationSchema]] = {}
        for record in his_records:
            if record.patient_id not in grouped:
                grouped[record.patient_id] = []
            grouped[record.patient_id].append(record)
        # 按开始时间排序
        for pid in grouped:
            grouped[pid].sort(key=lambda x: x.start_time)
        return grouped

    def _align_patient_records(
        self,
        pump_events: List[PumpEventSchema],
        his_records: List[HisMedicationSchema]
    ) -> Tuple[List[AlignmentPair], List[PumpEventSchema], List[HisMedicationSchema]]:
        """对齐单个患者的泵事件和HIS记录

        使用贪心算法：在时间窗内找到最近的未匹配记录进行配对

        Returns:
            (配对列表, 未匹配的泵事件列表, 未匹配的HIS记录列表)
        """
        matched_pairs: List[AlignmentPair] = []
        unmatched_pumps = list(pump_events)
        unmatched_his = list(his_records)

        # 贪心配对：遍历泵事件，找最近的HIS记录
        for pump in pump_events:
            if not unmatched_pumps:
                break

            best_match_idx = None
            best_time_diff = None

            for idx, his in enumerate(unmatched_his):
                time_diff = abs((pump.start_time - his.start_time).total_seconds() / 60)

                if time_diff <= self.time_window_minutes:
                    if best_time_diff is None or time_diff < best_time_diff:
                        best_match_idx = idx
                        best_time_diff = time_diff

            if best_match_idx is not None:
                matched_his = unmatched_his.pop(best_match_idx)
                alignment = AlignmentPair(
                    pump_event=pump,
                    his_record=matched_his,
                    time_diff_minutes=best_time_diff
                )
                matched_pairs.append(alignment)
                unmatched_pumps.remove(pump)

        return matched_pairs, unmatched_pumps, unmatched_his

    def get_alignment_summary(self, result: AlignmentResult) -> str:
        """获取对齐结果摘要

        Args:
            result: 对齐结果

        Returns:
            格式化的摘要字符串
        """
        total_pumps = result.total_pump_records
        total_his = result.total_his_records
        matched_count = len(result.matched_pairs)
        unmatched_pumps_count = len(result.unmatched_pumps)
        unmatched_his_count = len(result.unmatched_his)

        match_rate = (matched_count / total_pumps * 100) if total_pumps > 0 else 0

        summary_lines = [
            "=" * 50,
            "时间轴对齐结果摘要",
            "=" * 50,
            f"泵记录总数: {total_pumps}",
            f"HIS记录总数: {total_his}",
            f"成功配对: {matched_count}",
            f"泵有记录但HIS无匹配: {unmatched_pumps_count}",
            f"HIS有记录但泵无匹配: {unmatched_his_count}",
            f"泵记录匹配率: {match_rate:.1f}%",
            "=" * 50,
        ]
        return "\n".join(summary_lines)