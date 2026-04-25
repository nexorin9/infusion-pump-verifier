"""
HIS 给药记录数据模型
定义HIS系统中的给药/输液医嘱记录结构
"""

from datetime import datetime
from typing import Optional, Literal
from pydantic import BaseModel, Field


class HisMedicationSchema(BaseModel):
    """HIS 给药记录完整模型"""
    order_id: str = Field(..., description="医嘱ID")
    patient_id: str = Field(..., description="患者ID")
    patient_name: str = Field(..., description="患者姓名")
    bed_id: str = Field(..., description="床号")

    medication_name: str = Field(..., description="药品名称")
    dosage: float = Field(..., description="剂量")
    dosage_unit: str = Field(..., description="剂量单位")
    route: str = Field(..., description="给药途径")

    order_time: datetime = Field(..., description="医嘱下达时间")
    start_time: datetime = Field(..., description="开始执行时间")
    end_time: Optional[datetime] = Field(None, description="结束执行时间")

    actual_volume: Optional[float] = Field(None, description="实际执行体积 (ml)")

    nurse_id: Optional[str] = Field(None, description="护士ID")
    nurse_name: Optional[str] = Field(None, description="护士姓名")

    execution_status: Literal["pending", "completed", "cancelled", "modified"] = Field(..., description="执行状态")

    model_config = {
        "json_schema_extra": {
            "example": {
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
        }
    }
