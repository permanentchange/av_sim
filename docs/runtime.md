# NVIDIA Docker 运行边界

[架构](architecture.md) · [输入输出](contracts.md) · [首轮验收](experiments.md)

## 已配置的四个角色

镜像标签以 [configs/images.json](../configs/images.json) 为准。所有运行时默认沿用本地版本。版本升级单独验证，避免实验过程中自动更新。

| 角色 | 本轮镜像基线 | 预期职责 | 已知边界 |
|---|---|---|---|
| cuda | `nvcr.io/nvidia/cuda:12.8.0-base-ubuntu24.04` | NVIDIA Container Toolkit 与单卡可见性检查 | base 镜像不能假定带 ROS、完整编译工具或 NCore |
| nurec_tools | `nvcr.io/nvidia/nre/nurec-tools-ga:26.10.00` | 从合格 NCore 生成辅助数据 | 自有录包仍需格式适配，图形掩码编辑不进入默认无界面流程 |
| nurec | `nvcr.io/nvidia/nre/nurec-ga:26.10.00` | 场景重建、验证、相机和雷达回放 | 各子命令与模型支持按实际 GA 镜像核对 |
| isaac | `nvcr.io/nvidia/isaac-sim:6.3.0` | 运行可控 USD 场景、RTX 传感器、Replicator 真值 | 独立进程和缓存，按实际配置验证网格、传感器与输出 |

## 先检查本机，避免先建镜像

使用本机 Docker 上下文，在仓库根目录执行。第一次可只运行前两条。

```bash
docker context show
python3 -m av_sim doctor
python3 -m av_sim doctor --gpu 0
```

- `doctor` 仅调用 `docker image inspect`。输出每个角色的实际镜像 ID、可用仓库摘要、启动入口、默认命令、用户和工作目录。不会拉取、构建镜像或启动已有容器。
- 指定 `--gpu 0` 时，额外使用已检查的本地 CUDA 镜像 ID 运行一次 `nvidia-smi`，仅暴露所选设备，禁用联网，无挂载，退出自动移除。检查返回一条设备记录。它只确认可见性，尚未验证 CUDA 计算、RTX、重建或多卡性能。
- 出现错误时返回非零退出码。即便某个镜像缺失，其他镜像的盘点结果仍然保留。镜像名和标签是配置，实际身份记录用完整 ID 或可用 digest。
- 如需留档，将标准输出保存到工作盘。报告可能含设备 UUID、启动参数或本地环境信息，避免直接贴到公开仓库。

```bash
mkdir -p .local
python3 -m av_sim doctor --gpu 0 > .local/doctor.json
```

### 已有 USDZ 时先测试预览

若本地已有运行中的 NuRec 容器和挂载好的样例，先保留现有目录和容器。以下命令只检查入口以及帮助信息。把容器名和文件路径改为本机实际值，文件路径按容器内部填写。

```bash
CONTAINER="your-running-nurec-container"
SCENE="/input/sample.usdz"
docker inspect --format '{{.Config.Image}} {{.Image}}' "$CONTAINER"
docker exec "$CONTAINER" test -r "$SCENE"
docker exec "$CONTAINER" /app/run viewer --help
```

若已有 viewer 在运行，直接检查它的画面即可。若没有运行且上述帮助确认支持对应选项，可在空闲端口启动预览。

```bash
docker exec -it "$CONTAINER" /app/run viewer \
  --artifact-path "$SCENE" --host 127.0.0.1 --port 8088
```

该地址是容器当前网络命名空间的回环地址。桥接网络下，宿主机不能仅靠映射端口访问容器内仅监听回环的服务。优先沿用已验证的本地访问方式。记录实际镜像 ID、场景包来源版本与预览结果。预览成功只覆盖该包的读取和显示，仍需分别测试自采数据重建、离线雷达输出和 Isaac 场景兼容性。

### 需要本地核实的版本差异

1. **NuRec 的显存要求有两种官方口径。** [NGC 26.10 镜像页](https://catalog.ngc.nvidia.com/orgs/nvidia/nre/containers/nurec-ga/26.10)列出最低 24 GB、推荐 48 GB 以上，而 [26.10 硬件页](https://docs.nvidia.com/nurec/26.10/setup/hardware)要求至少一张卡大于 24 GB。24 GB 设备列为边界试验。先用官方小样本记录峰值、失败阶段和耗时。多张卡的显存不能直接相加判断单任务可用性。
2. NGC 的 [Tools](https://catalog.ngc.nvidia.com/orgs/nvidia/nre/containers/nurec-tools-ga/26.10) 与主镜像面向结构化旋转雷达等输入。非重复扫描雷达应单独验证模型与时序支持。首轮优先从可匹配的主雷达开始，再考虑其他设备。
3. [NuRec 26.10 软件说明](https://docs.nvidia.com/nurec/26.10/setup/software)中的 `nurec_dev bazelisk ...` 是源码开发环境的入口。GA 镜像应先核对实际 Entrypoint、Cmd、可执行文件和帮助输出，再锁定命令及参数。不能假定随镜像附带同名宿主机函数。
4. [Isaac Sim 6.3 系统需求](https://docs.isaacsim.omniverse.nvidia.com/6.3.0/installation/requirements.html)给出最低 16 GB、理想 48 GB 显存。Linux x86_64 表中的驱动 595.58.03 是测试版本。单独核对现有驱动并做无界面渲染，不能以 CUDA 探测成功代替 RTX 验证。
5. [Isaac 容器文档](https://docs.isaacsim.omniverse.nvidia.com/6.3.0/installation/install_container.html)说明默认用户为 `1234:1234`。按镜像实际用户检查工作盘、缓存目录的写权限。许可由操作者确认，项目不自动设置接受协议或数据收集选项。

## 接入策略

保持重型引擎容器的原始环境。使用独立的短任务，经文件交接，先不部署常驻服务。

```mermaid
flowchart TD
    host["宿主机 · 实验定义、计划、日志"] --> IO["独立接入环境 · 录包解码与 NCore"]
    IO --> data["已检查的 NCore"]
    data --> tools["nurec-tools-ga"]
    tools --> bundle["完整训练包"]
    bundle --> train["nurec-ga"]
    host --> sim["isaac-sim"]
    sim --> disk["工作盘 · 分阶段输出"]
    train --> disk
    disk --> ext["独立 SDK 或训练环境"]
```

- **接入环境。** 先核对已有采集工具与 NCore 读取能力。ROS 2 Humble 原生解码使用已有匹配环境，尤其是自定义消息。若 NCore 依赖不兼容，先导出分路、标定与位姿，再由独立 Python 环境转换。优先复用厂商可用接口，确认缺失后再维护最小派生镜像，避免把 ROS 和训练依赖装进 Isaac。
- **重建环境。** 先在两个 GA 镜像里分别核实辅助数据工具和重建入口。核对包内 NCore 版本，选一份能跨镜像读回的样本，再固定接入端依赖。文档中子命令名称是能力描述，实际 argv 由后续适配器生成。
- **仿真环境。** 使用官方 Isaac 内置 Python 和扩展，默认无界面。先跑官方样例，之后将团队脚本与必要场景只读挂载，不假定能复用宿主机 Python 包。
- **感知与训练环境。** 沿用已有 SDK、TensorRT 和训练器的匹配环境。按文件协议调用，分别验证模型兼容性。

## 运行目录约定（执行器接入时采用）

| 工作盘位置 | 容器内逻辑位置 | 权限和用途 |
|---|---|---|
| `raw/<recording>/` | `/input/raw` | 原始记录只读 |
| `assets/<version>/` | `/input/assets` | 模型、场景或标定只读 |
| 前置步骤已通过的产物目录 | `/input/<role>` | 仅挂载本步需要的内容 |
| `runs/<run>/<step>/<attempt>/` | `/output` | 每次独占，保留日志和审计信息 |
| `cache/<image>/<worker>/` | 由镜像适配器指定 | 可重建缓存，避免并发争写 |
| 版本化的容器内脚本 | `/workspace/av_sim` | 按工具最小只读挂载 |

这些是逻辑路径，厂商有固定路径时由适配器翻译。显式传入所需 GPU、挂载和环境变量。避免共享宿主机整个家目录、Docker 套接字或默认使用高权限模式。数据准备、重建、仿真、推理可分时占用同一张卡，默认不并发争抢显存。

参考 [Docker 镜像检查](https://docs.docker.com/reference/cli/docker/image/inspect/)、[Docker 运行选项](https://docs.docker.com/reference/cli/docker/container/run/) 和 [NVIDIA 容器 GPU 检查](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/sample-workload.html)。
