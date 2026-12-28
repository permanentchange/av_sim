"""Fixed experiment recipes, written in consumption order."""

from .contracts import Step, validate


def reconstruction() -> tuple[Step, ...]:
    return (
        Step("convert", "ingest", ("recording", "calibration", "poses"),
             ("ncore",), "清单与分片可读，保留传感器 ID、时钟和射线"),
        Step("quality", "project", ("ncore",),
             ("projection_qa",), "投影和多帧叠加通过复核，失败则停止"),
        Step("aux", "preprocess", ("ncore", "projection_qa", "reconstruction"),
             ("training_bundle",), "原清单、原分片和辅助分片共同可读"),
        Step("train", "reconstruct", ("training_bundle", "reconstruction"),
             ("scene", "checkpoint", "resolved_config"), "核对场景包、配置与检查点"),
        Step("validate", "validate_scene",
             ("training_bundle", "checkpoint", "resolved_config"),
             ("scene_qa",), "检查留出视角和残影，禁止使用检测测试集调参"),
        Step("camera", "render_camera", ("scene", "scene_qa"),
             ("rgb",), "先复现原视角，保留帧时间和相机 ID"),
        Step("lidar", "render_lidar", ("scene", "scene_qa"),
             ("cloud",), "先验证首台支持的雷达，核对坐标与采样时间"),
    )


def replay(prefix: str = "") -> tuple[Step, ...]:
    return (
        Step(prefix + "prepare", "prepare", (prefix + "observations", "model"),
             (prefix + "prepared",), "点字段、相机槽位、时刻与模型输入匹配"),
        Step(prefix + "infer", "detect", (prefix + "prepared", "model"),
             (prefix + "predictions",), "核对帧覆盖率和异常帧，推理端不接收真值"),
    )


def sensor_ab() -> tuple[Step, ...]:
    steps = []
    for variant in ("a", "b"):
        p = variant + "/"
        steps.append(Step(p + "simulate", "simulate",
                          ("stage", "vehicle", "motion", "sensors_" + variant),
                          (p + "observations", p + "truth"),
                          "回读时序、轨迹与目标 ID，验证配置对应的可见性"))
        steps.extend(replay(p))
        steps.append(Step(p + "score", "evaluate",
                          (p + "predictions", p + "truth", "evaluation"),
                          (p + "metrics",), "逐帧对齐，区分无目标、无标注与漏帧"))
    steps.append(Step("compare", "compare", ("a/metrics", "b/metrics", "evaluation"),
                      ("comparison",), "检查配对样本、全场景分母和分距离差异"))
    return tuple(steps)


RECIPES = {
    "real2sim": (reconstruction, {"recording", "calibration", "poses", "reconstruction"}),
    "sensor_ab": (sensor_ab, {"stage", "vehicle", "motion", "sensors_a", "sensors_b",
                              "model", "evaluation"}),
    "replay": (replay, {"observations", "model"}),
}


def plan(spec: dict) -> tuple[Step, ...]:
    if not isinstance(spec, dict) or set(spec) != {"workflow", "inputs"}:
        raise ValueError("expected workflow and inputs")
    name = spec["workflow"]
    if not isinstance(name, str) or name not in RECIPES:
        raise ValueError(f"unknown workflow: {name}")
    factory, required = RECIPES[name]
    inputs = spec["inputs"]
    if not isinstance(inputs, dict) or set(inputs) != required:
        raise ValueError(f"{name} requires exactly {sorted(required)}")
    if any(not isinstance(v, str) or not v.strip() or v != v.strip()
           for v in inputs.values()):
        raise ValueError("input references must be nonempty, trimmed strings")
    if name == "sensor_ab" and inputs["sensors_a"] == inputs["sensors_b"]:
        raise ValueError("expected two distinct sensor profiles")
    steps = factory()
    validate(inputs, steps)
    return steps
