"""
输液泵事件数据模型
定义输液泵推注事件的结构，包括暂停事件、速率变化事件、报警事件等
"""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class PauseEvent(BaseModel):
    """暂停事件：输液过程中的暂停"""
    time: datetime = Field(..., description="暂停发生时间")
    reason: str = Field(..., description="暂停原因")
    resume_time: Optional[datetime] = Field(None, description="恢复时间（如果已恢复）")


class RateChangeEvent(BaseModel):
    """速率变化事件：输液速率的调整"""
    time: datetime = Field(..., description="速率变化时间")
    old_rate: float = Field(..., description="原速率 (ml/h)")
    new_rate: float = Field(..., description="新速率 (ml/h)")


class AlertEvent(BaseModel):
    """报警事件：输液泵产生的报警"""
    time: datetime = Field(..., description="报警发生时间")
    alert_type: str = Field(..., description="报警类型")
    alert_message: Optional[str] = Field(None, description="报警详情描述")


class PumpEventSchema(BaseModel):
    """输液泵事件完整模型"""
    pump_id: str = Field(..., description="输液泵设备ID")
    patient_id: str = Field(..., description="患者ID")
    patient_name: str = Field(..., description="患者姓名")
    bed_id: str = Field(..., description="床号")

    medication_name: str = Field(..., description="药品名称")
    concentration: Optional[str] = Field(None, description="药品浓度")

    start_time: datetime = Field(..., description="开始推注时间")
    end_time: Optional[datetime] = Field(None, description="结束推注时间")
    preset_total_volume: float = Field(..., ge=0, description="预设总体积 (ml)")

    pause_events: List[PauseEvent] = Field(default_factory=list, description="暂停事件列表")
    rate_change_events: List[RateChangeEvent] = Field(default_factory=list, description="速率变化事件列表")
    actual_infused_volume: float = Field(..., ge=0, description="实际输注量 (ml)")
    alert_events: List[AlertEvent] = Field(default_factory=list, description="报警事件列表")

    model_config = {
        "json_schema_extra": {
            "example": {
                "pump_id": "PUMP-001",
                "patient_id": "P20240001",
                "patient_name": "张三",
                "bed_id": "ICU-01-03",
                "medication_name": "生理盐水",
                "concentration": "0.9%",
                "start_time": "2024-01-15T08:00:00",
                "end_time": "2024-01-15T12:00:00",
                "preset_total_volume": 500.0,
                "pause_events": [
                    {
                        "time": "2024-01-15T09:30:00",
                        "reason": "患者需要检查",
                        "resume_time": "2024-01-15T09:45:00"
                    }
                ],
                "rate_change_events": [
                    {
                        "time": "2024-01-15T10:00:00",
                        "old_rate": 100.0,
                        "new_rate": 80.0
                    }
                ],
                "actual_infused_volume": 480.0,
                "alert_events": [
                    {
                        "time": "2024-01-15T11:00:00",
                        "alert_type": "OCCLUSION",
                        "alert_message": "管路阻塞报警"
                    }
                ]
            }
        }
    }
