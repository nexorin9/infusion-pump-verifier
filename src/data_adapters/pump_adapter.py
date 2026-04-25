"""
输液泵数据适配器
支持从 JSON、CSV 文件加载输液泵事件数据，并提供模拟数据生成功能
"""

import json
import csv
import random
import uuid
from datetime import datetime, timedelta
from typing import List, Optional
from pathlib import Path

from .pump_schema import PumpEventSchema, PauseEvent, RateChangeEvent, AlertEvent


class PumpAdapterError(Exception):
    """适配器异常基类"""
    pass


class FileLoadError(PumpAdapterError):
    """文件加载失败"""
    pass


class ValidationError(PumpAdapterError):
    """数据验证失败"""
    pass


class PumpAdapter:
    """输液泵数据适配器"""

    MEDICATION_NAMES = [
        "生理盐水", "葡萄糖注射液", "乳酸钠林格液", "头孢呋辛钠",
        "奥美拉唑", "泮托拉唑", "兰索拉唑", "甲硝唑",
        "阿昔洛韦", "更昔洛韦", "肝素钠", "胰岛素",
        "多巴胺", "去甲肾上腺素", "硝酸甘油", "硝普钠",
        "呋塞米", "螺内酯", "地塞米松", "甲泼尼龙"
    ]

    PAUSE_REASONS = [
        "患者需要检查", "患者需要换药", "管路松动",
        "患者主诉不适", "设备报警", "遵医嘱暂停", "更换输液瓶"
    ]

    ALERT_TYPES = [
        ("OCCLUSION", "管路阻塞报警"),
        ("AIR_BUBBLE", "气泡报警"),
        ("LOW_BATTERY", "电池电量低"),
        ("FINISHED", "输液完成"),
        ("DOOR_OPEN", "泵门打开"),
        ("PRESSURE_HIGH", "压力过高"),
    ]

    BED_PREFIXES = ["ICU-01-", "ICU-02-", "普通病房-", "急诊-", "手术室-"]
    PUMP_PREFIXES = ["PUMP-", "INF-", "SYR-"]

    def __init__(self):
        pass

    def load_from_json(self, file_path: str) -> List[PumpEventSchema]:
        """从 JSON 文件加载输液泵事件数据"""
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
                event = PumpEventSchema(**record)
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

    def load_from_csv(self, file_path: str) -> List[PumpEventSchema]:
        """从 CSV 文件加载输液泵事件数据"""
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
                # 处理 CSV 中的嵌套 JSON 字段
                record = self._csv_row_to_record(row)
                record = self._parse_datetime_fields(record)
                event = PumpEventSchema(**record)
                results.append(event)
            except Exception as e:
                errors.append(f"第 {idx + 1} 行验证失败: {e}")

        if errors and not results:
            raise ValidationError(f"所有记录验证失败:\n" + "\n".join(errors))

        if errors:
            for err in errors:
                print(f"警告: {err}")

        return results

    def generate_mock_data(self, n_records: int = 50) -> List[PumpEventSchema]:
        """生成模拟输液泵事件数据

        Args:
            n_records: 生成记录数量，默认 50

        Returns:
            PumpEventSchema 列表
        """
        records = []
        base_time = datetime(2024, 1, 15, 8, 0, 0)

        for i in range(n_records):
            # 随机生成基础时间（分散在不同的日期）
            day_offset = random.randint(0, 7)
            hour_offset = random.randint(0, 12)
            start_time = base_time + timedelta(days=day_offset, hours=hour_offset)

            # 输液时长 30 分钟到 8 小时
            duration_hours = random.uniform(0.5, 8.0)
            end_time = start_time + timedelta(hours=duration_hours)

            # 预设总体积 100ml 到 1000ml
            preset_volume = random.uniform(100, 1000)
            # 实际输注量可能在预设值的 80%-105% 之间
            actual_volume = preset_volume * random.uniform(0.80, 1.05)

            # 床号
            bed_id = random.choice(self.BED_PREFIXES) + str(random.randint(1, 30)).zfill(2)

            # 生成暂停事件（30%概率有暂停）
            pause_events = []
            if random.random() < 0.30:
                pause_time = start_time + timedelta(hours=random.uniform(0.5, duration_hours - 0.5))
                pause_events.append(PauseEvent(
                    time=pause_time,
                    reason=random.choice(self.PAUSE_REASONS),
                    resume_time=pause_time + timedelta(minutes=random.randint(5, 30))
                ))

            # 生成速率变化事件（40%概率有速率变化）
            rate_change_events = []
            if random.random() < 0.40:
                change_time = start_time + timedelta(hours=random.uniform(0.3, duration_hours - 0.3))
                old_rate = random.uniform(50, 200)
                new_rate = old_rate * random.uniform(0.6, 1.4)
                rate_change_events.append(RateChangeEvent(
                    time=change_time,
                    old_rate=round(old_rate, 1),
                    new_rate=round(new_rate, 1)
                ))

            # 生成报警事件（20%概率有报警）
            alert_events = []
            if random.random() < 0.20:
                alert_time = start_time + timedelta(hours=random.uniform(1, duration_hours - 0.5))
                alert_type, alert_msg = random.choice(self.ALERT_TYPES)
                alert_events.append(AlertEvent(
                    time=alert_time,
                    alert_type=alert_type,
                    alert_message=alert_msg
                ))

            record = PumpEventSchema(
                pump_id=f"{random.choice(self.PUMP_PREFIXES)}{str(uuid.uuid4())[:4].upper()}",
                patient_id=f"P2024{random.randint(10000, 99999)}",
                patient_name=self._generate_name(),
                bed_id=bed_id,
                medication_name=random.choice(self.MEDICATION_NAMES),
                concentration=f"{random.choice(['0.9%', '5%', '10%'])}",
                start_time=start_time,
                end_time=end_time,
                preset_total_volume=round(preset_volume, 1),
                pause_events=pause_events,
                rate_change_events=rate_change_events,
                actual_infused_volume=round(actual_volume, 1),
                alert_events=alert_events
            )
            records.append(record)

        return records

    def _parse_datetime_fields(self, record: dict) -> dict:
        """递归解析字典中的 datetime 字段"""
        datetime_fields = [
            'start_time', 'end_time',
            'pause_events', 'rate_change_events', 'alert_events'
        ]

        for field in datetime_fields:
            if field in record:
                value = record[field]
                if field == 'pause_events' and isinstance(value, list):
                    for pe in value:
                        if 'time' in pe and isinstance(pe['time'], str):
                            pe['time'] = self._parse_dt(pe['time'])
                        if 'resume_time' in pe and pe['resume_time'] and isinstance(pe['resume_time'], str):
                            pe['resume_time'] = self._parse_dt(pe['resume_time'])
                elif field == 'rate_change_events' and isinstance(value, list):
                    for rce in value:
                        if 'time' in rce and isinstance(rce['time'], str):
                            rce['time'] = self._parse_dt(rce['time'])
                elif field == 'alert_events' and isinstance(value, list):
                    for ae in value:
                        if 'time' in ae and isinstance(ae['time'], str):
                            ae['time'] = self._parse_dt(ae['time'])
                elif isinstance(value, str):
                    record[field] = self._parse_dt(value)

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
        # CSV 中 pause_events, rate_change_events, alert_events 以 JSON 字符串存储
        for field in ['pause_events', 'rate_change_events', 'alert_events']:
            if field in row and row[field]:
                try:
                    row[field] = json.loads(row[field])
                except json.JSONDecodeError:
                    row[field] = []
            else:
                row[field] = []

        # 处理数值字段
        for field in ['preset_total_volume', 'actual_infused_volume']:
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
