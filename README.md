# av_sim

面向多车型、多传感器配置的自动驾驶仿真实验工程。主要研究两个问题。

- 在装车前，能否通过同条件对比，筛掉有盲区或漏检风险的配置？
- 在未参与重建和训练的真实路段上，加入合成样本能否提高检测效果或减少标注量？

**当前进度为架构设计与实验规划。** 已提供计划检查、Docker 镜像盘点和可选单卡探测。图中的转换、重建、仿真、推理与评测是目标流程，尚未接通执行器。

## 三个独立入口

```mermaid
flowchart TD
    raw["实车原始记录 + 标定 + 轨迹"] --> nc["NCore 转换与投影检查"]
    nc --> aux["NuRec Tools · 辅助数据"]
    aux --> nr["NuRec · 场景重建与验证"]
    nr --> rgb["原视角 RGB 与点云"]
    nr -. "另验格式、网格、材质" .-> usd["可用 USD 场景"]
    usd --> isaac["Isaac Sim · 同一场景切换 A / B"]
    isaac --> obs["观测序列"]
    isaac --> gt["独立真值"]
    rgb -. "补齐时间、标定和设备信息" .-> obs
    real["已有合规实车序列"] --> obs
    obs --> prep["感知输入适配"]
    prep --> sdk["现有感知 SDK"]
    sdk --> score["预测与真值配对评测"]
    gt --> score
    score --> verify["候选实车复核"]
```

| 想回答的问题 | 从这里进入 | 必要前提 | 计划终点 |
|---|---|---|---|
| 采集数据能否重建？ | [real2sim](experiments/real2sim.json) | 分路原始数据、轨迹、标定 | 场景质量记录、原配置图像与首路雷达回放 |
| 换传感器会漏掉谁？ | [sensor_ab](experiments/sensor_ab.json) | 可用 USD、固定运动轨迹、两套配置、同一模型 | 分配置预测、真值与配对差异 |
| 现有实车数据能否跑模型？ | [replay](experiments/replay.json) | 合规观测序列与可用模型 | 预测结果，无真值时止于回放 |

选一条即可。已有可控场景时，传感器对比无需先重建。需要验证泛化时，另接训练数据导出与独立实车测试。

## 开始使用

在仓库根目录运行。宿主机仅需 Python 3.10+ 标准库，环境检查另需本地 Docker。

```bash
python3 -m av_sim plan experiments/real2sim.json
python3 -m av_sim plan experiments/sensor_ab.json
python3 -m av_sim plan experiments/replay.json
python3 -m unittest discover -s tests -v
```

`plan` 只校验逻辑引用并显示工具分工。示例中的 `example-*` 是占位标识，不会访问私有数据、拉取镜像或分配 GPU。

```bash
# 只读查询四个镜像，默认不启动容器
python3 -m av_sim doctor

# 可选，额外启动一次 CUDA 临时容器，检查宿主机 0 号 GPU
python3 -m av_sim doctor --gpu 0
```

## 代码与设计

| 位置 | 职责 |
|---|---|
| [experiments/](experiments/) | 一个文件描述一次实验需要的逻辑输入 |
| [av_sim/contracts.py](av_sim/contracts.py) | 步骤与文件依赖检查 |
| [av_sim/workflows.py](av_sim/workflows.py) | 业务顺序、分支和验收点 |
| [av_sim/adapters.py](av_sim/adapters.py) | 操作到外部工具的绑定表 |
| [av_sim/runtime.py](av_sim/runtime.py) 与 [configs/images.json](configs/images.json) | 本地 Docker 盘点、GPU 探测、唯一镜像配置 |
| [av_sim/__main__.py](av_sim/__main__.py) | 命令行入口，组装上述模块 |

推荐按顺序阅读 [分层与依赖](docs/architecture.md) → [数据与文件交接](docs/contracts.md) → [NVIDIA 容器运行方案](docs/runtime.md) → [首轮实验与验收](docs/experiments.md)。

原始数据、场景、标定、权重、运行报告和本地凭据留在工作盘。提交的实验示例只使用虚构标识。
