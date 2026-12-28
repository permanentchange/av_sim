# 数据契约与文件交接

[分层设计](architecture.md) · [运行环境](runtime.md) · [实验验收](experiments.md)

下表描述目标接口。计划中的 `ncore`、`scene` 等是逻辑产物名。示例用 `clip_001` 表示一个片段。实际分片名、子目录和厂商参数以当前工具版本为准。项目约定的文件标为“自定义”。

## 1. 原始记录到重建场景

| 计划步骤 | 消费什么 | 工具与责任 | 交付给谁 |
|---|---|---|---|
| convert | 录包目录或已解包的分路原始文件、标定和轨迹 | 先盘点，支持的数据集用官方转换器。自有录包写读入映射，调用 NCore V4 Writer | `ncore` 含 `clip_001.json` 和所引用的 `*.zarr.itar`，给 quality 与 aux |
| quality | 完整 NCore 片段 | `ncore_vis` 与 `ncore_project_pc_to_img` 核对时间、投影、轨迹 | `projection_qa` 为检查记录。通过后原清单和分片继续给 aux |
| aux | 已通过的清单、分片与辅助项配置 | `nurec-tools-ga` 的 NCore 辅助数据预处理 | `training_bundle` 含原清单、原分片和 `*.aux.*.zarr.itar` 等实际生成物 |
| train | 完整训练包、重建配置 | `nurec-ga` 训练单场景 | `artifacts/last.usdz` 给渲染。`checkpoints/last.ckpt` 与 `config/parsed.yaml` 给 validate |
| validate | 训练包、检查点与解析后的配置 | NuRec 质量验证，检查留出视角 | `scene_qa` 关联 `val/metrics.yaml` 和人工复核结论 |
| camera | 通过检查的 `scene` | NuRec 原视角渲染 | `rgb`，独立目录下的 `color/<camera_id>/*.png` |
| lidar | 同一个 `scene` | NuRec 雷达渲染，独立调用 | `cloud`，独立目录下的 `lidar/<lidar_id>/*.ply` |

`training_bundle` 是一个逻辑输入集合。为满足同目录读取，可在阶段工作区把源清单与各分片按原相对路径只读挂载或独立复制，辅助输出写到新目录。检查引用和容器内路径，再将完整目录只读交给训练。禁止直接在原始数据目录追加或覆盖文件。

**第一段自采数据。** 若是 ROS 2 录包，在匹配消息类型的已有 ROS 环境先运行以下命令。只读盘点不会生成 NCore 数据。

```bash
ros2 bag info /path/to/recording
```

| 原始输入 | 接入适配器必须处理 | 落入 NCore 的语义 |
|---|---|---|
| 图像或压缩图像 | 设备 ID、编码、曝光时刻、尺寸和滚动快门 | 相机帧、时间、镜头与标定 |
| 每路雷达消息 | 消息类型、逐点时刻、扫描阶段、距离、强度、回波有效性 | 独立传感器、射线方向、逐射线时间、有效返回 |
| 标定 | 相机内参、畸变、外参方向、车体基准点 | 传感器模型及静态变换 |
| 定位轨迹 | 时间基准、朝向、插值范围和原点 | 相对世界的逐时刻车体位姿 |
| 标注或目标状态 | 动态场景需要时提供稳定实例 ID、类别、物体位姿和尺寸 | 时序物体轨迹 |

一份融合 PCD 无法唯一恢复各设备的发射时刻和未命中射线。保留原始分路记录，按下游需要另行生成融合点云。无法追溯的字段要标记缺失和降级用途。

只有合格 NCore 时从 quality 开始。只有兼容的场景包时可直接做基础回放，缺少检查点无法复现训练验证。当前三个计划示例尚未实现从中间产物恢复执行。

## 2. 两种场景格式互不替代

- `scene` 指 NuRec 神经表示及关联轨迹。普通 USDZ 文件仅凭后缀不能确认兼容。
- `stage` 指 Isaac Sim 可用的场景，已验证单位、坐标、自遮挡、材质、碰撞体与雷达命中表面。单有粒子场无法提供物理碰撞。
- 复用重建结果时，需要一条单独的兼容性检查。先对同一相机姿态比较图像，再用已知距离平面和遮挡物分别验证碰撞与 RTX 雷达。缺少几何时先用已有网格场景。
- NuRec 的 RGB 和 PLY 是基准回放。多台雷达、发射模式、新视角与时钟需要验证，不能直接把这两个目录当作整车同步训练数据。

## 3. 仿真与实采共用的感知入口

```mermaid
flowchart TD
    sim["场景对象状态"] --> gt["真值 truth"]
    sim --> obs["多路观测 observations"]
    rec["已整理实采"] --> obs
    obs --> adapt["按模型输入规范变换和配对"]
    adapt --> prepared["prepared 目录"]
    prepared --> sdk["SDK 推理"]
    sdk --> pred["predictions"]
    pred --> ev["按序列与参考时刻匹配"]
    gt --> ev
    ev --> metrics["按工况汇总 metrics"]
```

| 交接物 | 内容 | 消费方 |
|---|---|---|
| `observations` | 原图、每路点云、时间索引、采样窗口、设备 ID、位姿、标定和配置版本 | prepare 或独立训练导出器 |
| `truth` | 自定义 `gt.jsonl`，按序列、配置、参考时间记录来源、3D 框、类别、实例 ID、可见性与忽略原因 | 仅评测与训练标签通道 |
| `prepared` | `runtime.yaml`、`jobs.yaml`、`*.frame.yaml`、Float32 XYZIH 点文件与有效图像引用 | 已有感知 SDK |
| `predictions` | `detections.jsonl`，可选逐帧 `*.bev.png` | 评测器 |
| `metrics` | 自定义 `metrics.json` 与失败帧索引，保留分母和规则版本 | 配对比较 |
| `comparison` | 自定义 `comparison.csv` 与待实车复核事件列表 | 方案评审、后续实验 |

真实回放没有可靠真值时停在 predictions。若已有合格 prepared，直接调用现有运行器即可。不要把预测作为评测真值。训练数据由原始观测加独立标签导出，避免从模型预处理后的输入倒推原始标定。

## 4. 跨工具必须一致的约定

1. 内部时间用明确时基的整数纳秒，同时保留原始值、单位与时钟来源。进入 NCore 时按字段转为微秒，记录舍入策略并检查同刻冲突。SDK 使用纳秒。接收时间不能替代曝光或发射时刻。
2. 车体轴向取前、左、上，米和弧度。`T_target_from_source` 将源点变换到目标系，采用列向量。核对实际车体原点与 NCore 定义的后轴中心地面投影，记录固定变换。相机光学轴单独处理。
3. 对尚未做运动补偿的点，以采样时刻变换到世界系，再转入推理参考时刻的模型坐标系。已经补偿的输入记录参考时刻，禁止重复补偿。相机不强行覆盖为雷达时间。
4. 模型输入点字段为 `x, y, z, intensity, has_intensity`。末项是有效标志。强度量纲不确定时保留原字段及有效性，不把材质数值直接当实测强度。相机按模型声明的槽位、形状和预处理配对。
5. 目标框使用几何中心和 `length, width, height`，车体正前方为零航向，绕正 Z 轴逆时针为正。缺失标签、有效空帧和失效帧分开编码。相同轨迹在不同配置下的物理目标 ID 保持稳定，可见性按配置重算。

## 5. 追溯信息（自定义，接入执行器后落盘）

每次运行写一份 `run.json`，保存实验定义快照、代码提交、输入版本、执行参数、镜像 ID 与可用摘要、GPU 型号与驱动、随机种子、各阶段状态及产物相对路径。阶段状态区分未执行、执行失败、待验收、验收失败、通过。通过前不向下一阶段发布。运行记录留在工作盘，不提交私有路径与设备标识。

## 对照资料

- NCore [已有转换器](https://nvidia.github.io/ncore/conversions/index.html)、[转换接口](https://nvidia.github.io/ncore/apis/data_converter.html)、[文件格式](https://nvidia.github.io/ncore/data/formats)、[坐标与时间](https://nvidia.github.io/ncore/data/conventions)、[投影](https://nvidia.github.io/ncore/tools/data_vis.html) 与 [序列查看](https://nvidia.github.io/ncore/tools/ncore_vis.html)。
- NuRec 26.10 [输入](https://docs.nvidia.com/nurec/26.10/data/prepare-data-for-use-with-nurec)、[辅助数据](https://docs.nvidia.com/nurec/26.10/data/generate-auxiliary-data)、[训练](https://docs.nvidia.com/nurec/26.10/reconstruct/reconstruct-an-av-scene-with-nurec)、[验证](https://docs.nvidia.com/nurec/26.10/reconstruct/run-nurec-validation) 与 [离线渲染](https://docs.nvidia.com/nurec/26.10/render/use-the-render-command)。
- Isaac Sim 6.3 [神经场景与网格](https://docs.isaacsim.omniverse.nvidia.com/6.3.0/assets/usd_assets_nurec.html)。
