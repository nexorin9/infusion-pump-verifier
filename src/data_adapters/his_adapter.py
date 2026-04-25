"""
HIS 给药记录适配器
支持从 JSON、CSV 文件加载 HIS 给药记录数据，并提供模拟数据生成功能
"""

import json
import csv
import random
import uuid
from datetime import datetime, timedelta
from typing import List, Optional
from pathlib import Path

from .his_schema import HisMedicationSchema


class HisAdapterError(Exception):
    """适配器异常基类"""
    pass


class FileLoadError(HisAdapterError):
    """文件加载失败"""
    pass


class ValidationError(HisAdapterError):
    """数据验证失败"""
    pass


class HisAdapter:
    """HIS 给药记录适配器"""

    MEDICATION_NAMES = [
        "生理盐水", "葡萄糖注射液", "乳酸钠林格液", "头孢呋辛钠",
        "奥美拉唑", "泮托拉唑", "兰索拉唑", "甲硝唑",
        "阿昔洛韦", "更昔洛韦", "肝素钠", "胰岛素",
        "多巴胺", "去甲肾上腺素", "硝酸甘油", "硝普钠",
        "呋塞米", "螺内酯", "地塞米松", "甲泼尼龙"
    ]

    ROUTES = ["静脉滴注", "静脉推注", "肌内注射", "皮下注射", "口服"]
    DOSAGE_UNITS = ["ml", "mg", "g", "IU", "U"]
    EXECUTION_STATUSES = ["pending", "completed", "cancelled", "modified"]
    BED_PREFIXES = ["ICU-01-", "ICU-02-", "普通病房-", "急诊-", "手术室-"]

    def __init__(self):
        pass

    def load_from_json(self, file_path: str) -> List[HisMedicationSchema]:
        """从 JSON 文件加载 HIS 给药记录数据"""
        path = Path(file_path)
        if not path.exists():
            raise FileLoadError(f"文件不存在: {file_path}")

        try:
            with open(path, 'r', encoding='utf-8') as f:
                raw_data = json.load(f)
        except json.JSONDecodeError as e:
            raise FileLoadError(f"JSON 解析失败: {e}")
        except Exception as e:
            raise FileLoadError(f"文件读取失败: {e}")

        if not isinstance(raw_data, list):
            raw_data = [raw_data]

        results = []
        errors = []
        for idx, record in enumerate(raw_data):
            try:
                # 解析嵌套的 datetime 字段
                record = self._parse_datetime_fields(record)
                event = HisMedicationSchema(**record)
                results.append(event)
            except Exception as e:
                errors.append(f"第 {idx + 1} 条记录验证失败: {e}")

        if errors and not results:
            raise ValidationError(f"所有记录验证失败:\n" + "\n".join(errors))

        if errors:
            # 部分成功时记录警告但不抛出异常
            for err in errors:
                print(f"警告: {err}")

        return results

    def load_from_csv(self, file_path: str) -> List[HisMedicationSchema]:
        """从 CSV 文件加载 HIS 给药记录数据"""
        path = Path(file_path)
        if not path.exists():
            raise FileLoadError(f"文件不存在: {file_path}")

        try:
            with open(path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                rows = list(reader)
        except Exception as e:
            raise FileLoadError(f"CSV 读取失败: {e}")

        if not rows:
            raise ValidationError("CSV 文件为空")

        results = []
        errors = []
        for idx, row in enumerate(rows):
            try:
                record = self._csv_row_to_record(row)
                record = self._parse_datetime_fields(record)
                event = HisMedicationSchema(**record)
                results.append(event)
            except Exception as e:
                errors.append(f"第 {idx + 1} 行验证失败: {e}")

        if errors and not results:
            raise ValidationError(f"所有记录验证失败:\n" + "\n".join(errors))

        if errors:
            for err in errors:
                print(f"警告: {err}")

        return results

    def generate_mock_data(self, n_records: int = 50) -> List[HisMedicationSchema]:
        """生成模拟 HIS 给药记录数据

        Args:
            n_records: 生成记录数量，默认 50

        Returns:
            HisMedicationSchema 列表
        """
        records = []
        base_time = datetime(2024, 1, 15, 8, 0, 0)

        for i in range(n_records):
            # 随机生成基础时间（分散在不同的日期）
            day_offset = random.randint(0, 7)
            hour_offset = random.randint(0, 12)
            order_time = base_time + timedelta(days=day_offset, hours=hour_offset)

            # 医嘱下达时间和开始执行时间间隔 0-30 分钟
            start_delay_minutes = random.randint(0, 30)
            start_time = order_time + timedelta(minutes=start_delay_minutes)

            # 执行时长 30 分钟到 8 小时
            duration_hours = random.uniform(0.5, 8.0)
            end_time = start_time + timedelta(hours=duration_hours)

            # 实际体积（可能在剂量的 80%-105% 之间）
            dosage = random.uniform(100, 1000)
            actual_volume = dosage * random.uniform(0.80, 1.05) if random.random() > 0.1 else None

            # 床号
            bed_id = random.choice(self.BED_PREFIXES) + str(random.randint(1, 30)).zfill(2)

            # 执行状态
            execution_status = random.choices(
                self.EXECUTION_STATUSES,
                weights=[0.05, 0.80, 0.05, 0.10]
            )[0]

            # 护士信息（pending 状态可能没有护士信息）
            nurse_id = f"N2024{random.randint(1000, 9999)}" if execution_status != "pending" else None
            nurse_name = self._generate_name() if execution_status != "pending" else None

            record = HisMedicationSchema(
                order_id=f"ORD{order_time.strftime('%Y%m%d')}{str(uuid.uuid4())[:6].upper()}",
                patient_id=f"P2024{random.randint(10000, 99999)}",
                patient_name=self._generate_name(),
                bed_id=bed_id,
                medication_name=random.choice(self.MEDICATION_NAMES),
                dosage=round(dosage, 1),
                dosage_unit=random.choice(self.DOSAGE_UNITS),
                route=random.choice(self.ROUTES),
                order_time=order_time,
                start_time=start_time,
                end_time=end_time if execution_status == "completed" else None,
                actual_volume=round(actual_volume, 1) if actual_volume else None,
                nurse_id=nurse_id,
                nurse_name=nurse_name,
                execution_status=execution_status
            )
            records.append(record)

        return records

    def _parse_datetime_fields(self, record: dict) -> dict:
        """解析字典中的 datetime 字段"""
        datetime_fields = ['order_time', 'start_time', 'end_time']

        for field in datetime_fields:
            if field in record:
                value = record[field]
                if isinstance(value, str):
                    record[field] = self._parse_dt(value)
                elif value is None:
                    pass

        return record

    def _parse_dt(self, dt_str: str) -> datetime:
        """解析 datetime 字符串"""
        if isinstance(dt_str, datetime):
            return dt_str
        formats = [
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S.%f",
            "%Y/%m/%d %H:%M:%S",
        ]
        for fmt in formats:
            try:
                return datetime.strptime(dt_str, fmt)
            except ValueError:
                continue
        raise ValueError(f"无法解析日期时间字符串: {dt_str}")

    def _csv_row_to_record(self, row: dict) -> dict:
        """将 CSV 行转换为记录字典"""
        # 处理数值字段
        for field in ['dosage', 'actual_volume']:
            if field in row and row[field]:
                row[field] = float(row[field])

        return row

    def _generate_name(self) -> str:
        """生成随机中文姓名"""
        surnames = ["张", "王", "李", "赵", "刘", "陈", "杨", "黄", "周", "吴",
                    "徐", "孙", "胡", "朱", "高", "林", "何", "郭", "马", "罗"]
        given = ["伟", "芳", "娜", "敏", "静", "丽", "强", "磊", "军", "洋",
                 "艳", "勇", "秀英", "杰", "娟", "涛", "明", "超", "秀兰", "霞"]
        return random.choice(surnames) + random.choice(given)
