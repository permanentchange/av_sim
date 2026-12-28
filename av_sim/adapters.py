"""Map operations to intended tools. No backend is launched by the planner."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Binding:
    tool: str
    role: str | None = None


BINDINGS = {
    "ingest": Binding("采集格式适配 → NCore V4 Writer"),
    "project": Binding("NCore 投影与序列检查工具"),
    "preprocess": Binding("NCore 辅助数据生成", "nurec_tools"),
    "reconstruct": Binding("NuRec 场景训练", "nurec"),
    "validate_scene": Binding("NuRec 重建验证", "nurec"),
    "render_camera": Binding("NuRec RGB 渲染", "nurec"),
    "render_lidar": Binding("NuRec LiDAR 渲染", "nurec"),
    "simulate": Binding("Isaac Sim / RTX / Replicator", "isaac"),
    "prepare": Binding("观测 → 感知模型输入"),
    "detect": Binding("外部感知 SDK"),
    "evaluate": Binding("真值对齐与评测器"),
    "compare": Binding("配对结果比较"),
}
