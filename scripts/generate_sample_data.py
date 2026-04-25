"""
输液泵给药记录样本数据生成脚本
生成多样化的测试数据，用于演示和验证差异检测功能

数据分布（总共50对，100条记录）：
- 正常记录（可配对）：约30对
- Type A/B（泵有HIS无 / HIS有泵无）：约5对（10条单独记录）
- Type C/D（配对后检测到差异）：约7对
- 复杂记录（含暂停/速率变化/报警）：约8对

设计原则：
1. 正常记录：泵和HIS使用相同的患者ID和时间（±5分钟内），可成功配对
2. Type A：泵有记录，HIS无（只生成泵记录）
3. Type B：HIS有记录，泵无（只生成HIS记录，使用与Type A相同的患者信息）
4. Type C/D：泵和HIS都有记录，但剂量或时间不一致（配对成功但触发差异检测）
"""

import json
import random
import uuid
from datetime import datetime, timedelta
from pathlib import Path

# 添加父目录到路径以便导入
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from data_adapters.pump_schema import PumpEventSchema, PauseEvent, RateChangeEvent, AlertEvent
from data_adapters.his_schema import HisMedicationSchema


# 固定随机种子以便复现
random.seed(42)

# ============ 公共常量 ============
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
ROUTES = ["静脉滴注", "静脉推注", "肌内注射", "皮下注射", "口服"]
DOSAGE_UNITS = ["ml", "mg", "g", "IU", "U"]

BASE_TIME = datetime(2024, 1, 15, 8, 0, 0)


def generate_name():
    """生成随机中文姓名"""
    surnames = ["张", "王", "李", "赵", "刘", "陈", "杨", "黄", "周", "吴",
                "徐", "孙", "胡", "朱", "高", "林", "何", "郭", "马", "罗"]
    given = ["伟", "芳", "娜", "敏", "静", "丽", "强", "磊", "军", "洋",
             "艳", "勇", "秀英", "杰", "娟", "涛", "明", "超", "秀兰", "霞"]
    return random.choice(surnames) + random.choice(given)


def generate_patient(idx):
    """生成患者基础信息（固定的patient_id用于配对）"""
    patient_id = f"P2024{10000 + idx}"
    patient_name = generate_name()
    bed_id = random.choice(BED_PREFIXES) + str(random.randint(1, 30)).zfill(2)
    return patient_id, patient_name, bed_id


def generate_base_time():
    """生成基础时间（统一的时间基准）"""
    day_offset = random.randint(0, 7)
    hour_offset = random.randint(0, 12)
    return BASE_TIME + timedelta(days=day_offset, hours=hour_offset)


class PatientData:
    """患者输液数据（泵和HIS共用）"""
    def __init__(self, patient_id, patient_name, bed_id, start_time, duration_hours, preset_volume, actual_volume, medication):
        self.patient_id = patient_id
        self.patient_name = patient_name
        self.bed_id = bed_id
        self.start_time = start_time
        self.duration_hours = duration_hours
        self.preset_volume = preset_volume
        self.actual_volume = actual_volume
        self.medication = medication


def generate_sample_data():
    """
    统一生成泵和HIS样本数据，确保能够正确配对

    返回: (pump_records, his_records, type_a_patients)
    """
    pump_records = []
    his_records = []
    type_a_patients = []  # Type A的患者信息（用于生成Type B的HIS记录）

    # 1. 生成30对正常记录（泵和HIS都有，可配对）
    num_normal = 30
    normal_patients = []
    for i in range(num_normal):
        patient_id, patient_name, bed_id = generate_patient(i)
        start_time = generate_base_time()
        duration_hours = random.uniform(0.5, 8.0)
        preset_volume = random.uniform(100, 1000)
        actual_volume = preset_volume * random.uniform(0.92, 1.03)  # 正常范围
        medication = random.choice(MEDICATION_NAMES)

        patient_data = PatientData(
            patient_id, patient_name, bed_id, start_time, duration_hours,
            preset_volume, actual_volume, medication
        )
        normal_patients.append(patient_data)

        # 生成泵记录
        pump_records.append(create_pump_record(patient_data))

        # 生成HIS记录（时间略有偏差但不超过5分钟）
        his_start_time = start_time + timedelta(minutes=random.randint(-5, 5))
        his_records.append(create_his_record(patient_data, his_start_time))

    # 2. 生成Type A/B（Type A泵有HIS无，Type B HIS有泵无）
    # 注意：Type A和Type B必须使用不同的患者ID，否则会配对
    num_type_a = 5
    num_type_b = 5
    for i in range(num_type_a):
        # Type A: 使用患者ID 100-104，只生成泵记录
        patient_id, patient_name, bed_id = generate_patient(100 + i)
        start_time = generate_base_time()
        duration_hours = random.uniform(0.5, 8.0)
        preset_volume = random.uniform(100, 1000)
        actual_volume = preset_volume * random.uniform(0.90, 1.05)
        medication = random.choice(MEDICATION_NAMES)

        patient_data_a = PatientData(
            patient_id, patient_name, bed_id, start_time, duration_hours,
            preset_volume, actual_volume, medication
        )
        pump_records.append(create_pump_record(patient_data_a))
        type_a_patients.append(patient_data_a)

    for i in range(num_type_b):
        # Type B: 使用患者ID 400-404，只生成HIS记录（与Type A不同）
        patient_id, patient_name, bed_id = generate_patient(400 + i)
        start_time = generate_base_time()
        duration_hours = random.uniform(0.5, 8.0)
        preset_volume = random.uniform(100, 1000)
        actual_volume = preset_volume * random.uniform(0.90, 1.05)
        medication = random.choice(MEDICATION_NAMES)

        patient_data_b = PatientData(
            patient_id, patient_name, bed_id, start_time, duration_hours,
            preset_volume, actual_volume, medication
        )
        his_records.append(create_his_record(patient_data_b, patient_data_b.start_time))

    # 3. 生成7对Type C/D（配对后检测到差异：剂量不一致）
    num_type_cd = 7
    for i in range(num_type_cd):
        patient_id, patient_name, bed_id = generate_patient(200 + i)
        start_time = generate_base_time()
        duration_hours = random.uniform(0.5, 8.0)
        preset_volume = random.uniform(100, 1000)
        # 泵记录：实际输注量少（60-80%）
        pump_actual = preset_volume * random.uniform(0.60, 0.80)
        medication = random.choice(MEDICATION_NAMES)

        # 泵记录
        patient_data_pump = PatientData(
            patient_id, patient_name, bed_id, start_time, duration_hours,
            preset_volume, pump_actual, medication
        )
        pump_records.append(create_pump_record(patient_data_pump))

        # HIS记录：剂量正常（95-105%），造成剂量不一致
        his_start_time = start_time + timedelta(minutes=random.randint(-2, 2))
        his_dosage = preset_volume * random.uniform(0.95, 1.05)
        patient_data_his = PatientData(
            patient_id, patient_name, bed_id, his_start_time, duration_hours,
            his_dosage, his_dosage, medication
        )
        his_records.append(create_his_record(patient_data_his, his_start_time, dosage_override=his_dosage))

    # 4. 生成8对复杂记录（含暂停/速率变化/报警，且可配对）
    num_complex = 8
    for i in range(num_complex):
        patient_id, patient_name, bed_id = generate_patient(300 + i)
        start_time = generate_base_time()
        duration_hours = random.uniform(1.0, 8.0)
        preset_volume = random.uniform(100, 1000)
        actual_volume = preset_volume * random.uniform(0.85, 1.05)
        medication = random.choice(MEDICATION_NAMES)

        # 生成暂停事件
        pause_events = []
        if random.random() < 0.5:
            pause_time = start_time + timedelta(hours=random.uniform(0.5, duration_hours - 0.5))
            pause_events.append(PauseEvent(
                time=pause_time,
                reason=random.choice(PAUSE_REASONS),
                resume_time=pause_time + timedelta(minutes=random.randint(5, 30))
            ))

        # 生成速率变化事件
        rate_change_events = []
        if random.random() < 0.6:
            change_time = start_time + timedelta(hours=random.uniform(0.3, duration_hours - 0.3))
            old_rate = random.uniform(50, 200)
            new_rate = old_rate * random.uniform(0.6, 1.4)
            rate_change_events.append(RateChangeEvent(
                time=change_time,
                old_rate=round(old_rate, 1),
                new_rate=round(new_rate, 1)
            ))

        # 生成报警事件
        alert_events = []
        if random.random() < 0.3:
            alert_time = start_time + timedelta(hours=random.uniform(1, duration_hours - 0.5))
            alert_type, alert_msg = random.choice(ALERT_TYPES)
            alert_events.append(AlertEvent(
                time=alert_time,
                alert_type=alert_type,
                alert_message=alert_msg
            ))

        patient_data = PatientData(
            patient_id, patient_name, bed_id, start_time, duration_hours,
            preset_volume, actual_volume, medication
        )

        # 泵记录
        pump_record = create_pump_record(
            patient_data,
            pause_events=pause_events,
            rate_change_events=rate_change_events,
            alert_events=alert_events
        )
        pump_records.append(pump_record)

        # HIS记录
        his_start_time = start_time + timedelta(minutes=random.randint(-3, 3))
        his_records.append(create_his_record(patient_data, his_start_time))

    return pump_records, his_records, type_a_patients


def create_pump_record(patient_data: PatientData, pause_events=None, rate_change_events=None, alert_events=None):
    """创建泵记录"""
    end_time = patient_data.start_time + timedelta(hours=patient_data.duration_hours)
    return PumpEventSchema(
        pump_id=f"{random.choice(PUMP_PREFIXES)}{str(uuid.uuid4())[:4].upper()}",
        patient_id=patient_data.patient_id,
        patient_name=patient_data.patient_name,
        bed_id=patient_data.bed_id,
        medication_name=patient_data.medication,
        concentration=f"{random.choice(['0.9%', '5%', '10%'])}",
        start_time=patient_data.start_time,
        end_time=end_time,
        preset_total_volume=round(patient_data.preset_volume, 1),
        pause_events=pause_events or [],
        rate_change_events=rate_change_events or [],
        actual_infused_volume=round(patient_data.actual_volume, 1),
        alert_events=alert_events or []
    )


def create_his_record(patient_data: PatientData, his_start_time: datetime, dosage_override=None):
    """创建HIS记录"""
    order_time = his_start_time - timedelta(minutes=random.randint(10, 30))
    end_time = his_start_time + timedelta(hours=patient_data.duration_hours)
    dosage = dosage_override if dosage_override else patient_data.actual_volume
    return HisMedicationSchema(
        order_id=f"ORD{order_time.strftime('%Y%m%d')}{str(uuid.uuid4())[:6].upper()}",
        patient_id=patient_data.patient_id,
        patient_name=patient_data.patient_name,
        bed_id=patient_data.bed_id,
        medication_name=patient_data.medication,
        dosage=round(dosage, 1),
        dosage_unit=random.choice(DOSAGE_UNITS),
        route=random.choice(ROUTES),
        order_time=order_time,
        start_time=his_start_time,
        end_time=end_time,
        actual_volume=round(patient_data.actual_volume, 1),
        nurse_id=f"N2024{random.randint(1000, 9999)}",
        nurse_name=generate_name(),
        execution_status="completed"
    )


def main():
    """主函数：生成样本数据并保存到JSON文件"""
    output_dir = Path(__file__).parent.parent / "data" / "samples"
    output_dir.mkdir(parents=True, exist_ok=True)

    print("正在生成输液泵和HIS给药记录数据...")
    pump_records, his_records, type_a_patients = generate_sample_data()
    print(f"  生成 {len(pump_records)} 条泵记录")
    print(f"  生成 {len(his_records)} 条HIS记录")
    print(f"  其中 Type A（泵有HIS无）: {len(type_a_patients)} 条")

    # 转换为可序列化的字典
    pump_data = [record.model_dump(mode='json') for record in pump_records]
    his_data = [record.model_dump(mode='json') for record in his_records]

    # 保存到JSON文件
    pump_file = output_dir / "pump_events.json"
    his_file = output_dir / "his_records.json"

    with open(pump_file, 'w', encoding='utf-8') as f:
        json.dump(pump_data, f, ensure_ascii=False, indent=2)
    print(f"\n输液泵数据已保存到: {pump_file}")

    with open(his_file, 'w', encoding='utf-8') as f:
        json.dump(his_data, f, ensure_ascii=False, indent=2)
    print(f"HIS数据已保存到: {his_file}")

    # 统计摘要
    print("\n========== 数据统计摘要 ==========")
    print(f"泵记录总数: {len(pump_data)}")
    print(f"HIS记录总数: {len(his_data)}")

    # 统计患者ID重叠
    pump_pids = set(p['patient_id'] for p in pump_data)
    his_pids = set(h['patient_id'] for h in his_data)
    overlap = pump_pids & his_pids
    print(f"患者ID重叠数: {len(overlap)} / (泵{len(pump_pids)} + HIS{len(his_pids)})")

    print("\n预期差异类型分布（基于生成逻辑）:")
    print("  正常配对: 约38对")
    print("  Type A（泵有HIS无）: 约5条")
    print("  Type B（HIS有泵无）: 约5条")
    print("  Type C（剂量不一致）: 约7对（配对后检测到）")


if __name__ == "__main__":
    main()