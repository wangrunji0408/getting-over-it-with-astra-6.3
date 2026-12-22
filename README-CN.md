# Getting Over It with Astra 6.3

[English](README.md) · 简体中文

这是一个由 Astra 6.3 自主训练的 AI 模型，能独立通关《掘地求升》。

![模型从起点到片尾字幕的完整轨迹，左侧放大显示挥锤动作，右侧显示全图进度](assets/ascent.gif)

**通关用时 08:59.92 · 10 倍速回放。** 左图用青色标出身体、橙色标出锤头，右图显示全图进度，保留了跌落和重试。两条轨迹都来自游戏物理帧记录的实际位置，不是模型预测的目标位置。

**克隆后能直接运行什么？** 推理示例用一条合成观测运行两个神经网络，无需启动 Unity。完整通关还依赖 Linux 版游戏、路线、地形和成功动作样本，这些文件不随仓库发布。

## 快速体验

使用 Python 3.10 或更高版本。只有训练时需要 PyTorch。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python agent/demo.py
```

第一行是相对身体的目标位置 `(x, y)` 和输入幅度上限。第二行是短期进展、较长期进展和跌落评分。跌落评分不是经过校准的概率。示例使用空白地形，只用于检查推理流程，不能衡量攀爬能力。

## 如何攀爬

1. [导航模块](agent/navigation.py)根据当前位置和路线进度选择关键点。发生跌落后，控制器可以重新选择目标。
2. [策略网络](agent/general_policy.py)把运动状态、相对目标和周围地形编码为 111 个特征。三层各含 320 个单元的 SiLU 隐藏层预测 8 种动作模式，每秒采样 10 次目标位置和输入幅度上限。
3. [控制器](agent/controller.py)检索相似状态下的成功动作，必要时替换策略网络的提议。[评价网络](agent/critic.py)估计候选动作的后果。局部策略使用相对信息，完整控制器还会使用地图坐标和分区恢复规则。接近终点时，[飞行模块](agent/flight.py)判断何时靠惯性滑行。
4. [运行脚本](agent/run.py)将目标保持 12 个物理帧。每帧以 120 Hz 的物理频率重新计算目标与游戏内光标的偏差，限制输入幅度，再将 `(dx, dy)` 发给 [Linux 游戏适配器](native/)。

[macOS 录制工具](fastrec/) 使用 Select2 控制器，在 Unity 加速运行时同步录制画面与音效。种子 14083 的一次实录用时 **15:45.78** 到达终点，画面中已确认出现片尾字幕。

## 关键点地图

从下往上看，青色实线连接 **1–183 号**关键点。接近失重区时，控制器可能选取 **183 号**作为目标。进入失重区后，控制器直接瞄准终点 **191**。橙色虚线表示目标方向，实际轨迹见页首动图。图中省略了不参与导航的 **184–190 号**。点击可放大查看。

[![从山脚到终点的关键点地图](assets/waypoints.svg)](assets/waypoints.svg)

## 训练数据是怎么生成的

**在原版游戏里并行试爬。** 我们把路线拆成短段，在 Linux 上同时运行多个关闭画面和声音的 Unity 实例。每次从关键点附近的存档出发，改变初始位置、锤子角度或动作采样的随机种子。对成功率低的路段，也会从前一个平台起跳，或重放一段有效动作后改试不同的下一锤。

**记录每一锤的前因后果。** 游戏每秒记录 120 次身体、锤头和光标的位置。每隔 12 个物理步保存一条决策：20 个观测值（位置、速度、最近的鼠标输入和目标偏移）加 3 个动作值（相对目标坐标和输入幅度上限）。训练时再根据位置从地形图读取身体和锤头周围的地形。

**按用途筛选。** [严格样本](agent/strict_pack.py)要求角色实际进入下一关键点的目标半径。部分难点补采也接受直接越过该点、落到更后面的关键点。[连续动作](agent/chain_data.py)取自带着速度通过一个点并接着到达下一个点的片段。[恢复动作](agent/progress_data.py)则看接下来 0.5–5 秒沿路线前进了多少。一次试爬即使最终失败，中间有效的动作仍可用于学习。

## 模型是怎么学会攀爬的

1. **从成功动作中学习。** 根据实际位置核对是否到达目标点，剔除难点补采数据中重复和静止无动作的记录，再按路段平衡采样。策略训练时，40% 的抽样来自恢复轨迹。这个比例是训练时的采样配额，不是原始数据占比。
2. **保留多种解法。** [策略网络](agent/train_travel.py)从头训练 14 轮，用含 8 个分量的高斯混合分布拟合示范动作，训练目标是最大化这些动作的似然。同一处岩壁既能撑起身体也能勾住向上拉时，模型可以分别学会两种动作，避免把方向相反的动作平均掉。
3. **也从失败中学习。** [评价网络](agent/critic.py)用包含失败尝试的实战记录训练 10 轮。我们在动作后 0.4 至 5.8 秒之间选取 6 个时间点，计算沿路线的进展，并检查是否比动作开始时低了超过 7 个单位。网络据此学习预测短期进展、较长期进展和跌落风险。
4. **把各部分放回游戏验证。** 按游戏状态为成功动作建立检索索引，先单独测试难点，再从起点连续跑完整局。下表是策略网络、评价网络、动作检索和导航共同工作的成绩，不能据此推断只用两份网络权重也能通关。

## 整局测试

混合控制器从起点连续运行 6 局，全部在 **60 分钟模拟游戏时间**内触发片尾字幕。测试期间没有中途读档或人工接管。

| 批次 | 第 1 局 | 第 2 局 | 第 3 局 |
| :--- | ---: | ---: | ---: |
| 1 | 12:41.48 | 17:05.70 | 21:46.39 |
| 2 | 34:39.99 | 08:59.92 | 17:45.88 |

各局前 3 分钟使用相同随机种子，控制器仍实时读取状态并决策；之后使用不同种子。6 局结果不能保证每次都能通关。表中成绩来自公开整理代码前的测试。用其中一局记录的状态复算，公开版控制器的 5,400 次决策全部匹配。这验证的是决策一致性，没有重新运行整局物理模拟。

## 使用本地文件运行游戏

先将 `REPO` 设为本仓库的绝对路径，再切换到单独的工作目录。以下命令假设目录中已有与代码匹配的文件：

```text
game/
seeds/origin.xml
seeds/plans.json
points191.json
field.npz
joint1.npz
durable2.npz
safe2.npz
episodic1.npz
elites.npz
cross1.npz
```

适配器针对特定的 Linux x86-64 IL2CPP 构建。请对照本机版本核对 [tick.inc](native/tick.inc) 中的偏移量。使用独立的游戏副本，包含 `UnityPlayer.so`、`GameAssembly.so` 和 `GettingOverIt_Data/`。仅在数据目录链接不存在时创建它，每次测试都指定新的输出目录。

```bash
ln -s GettingOverIt_Data game/Official_Data
g++ -std=c++17 -O2 "$REPO/native/lab.cpp" -pthread -ldl -Lgame -l:UnityPlayer.so \
  -Wl,-rpath,'$ORIGIN' -o game/Official.x86_64
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python "$REPO/agent/run.py" runs/attempt --seed 1715 --seconds 3600
python "$REPO/tools/hour_check.py" runs/attempt
python "$REPO/agent/replay.py" runs/attempt/1-1715.npz
```

[hour_check.py](tools/hour_check.py) 检查起点、时间步长、轨迹连续性和字幕事件。出现大幅位置跳变时，需要对应的游戏内传送事件作为证据。[replay.py](agent/replay.py) 根据保存的观测离线复算决策。

## 使用自己的数据训练

### 采集新样本

在上面的 Linux 工作目录中，用已有策略和匹配的起点存档试采。以下命令演示按顺序命中关键点的采样流程，每次尝试使用不同的随机种子：

```bash
python "$REPO/agent/collect_sections.py" trials --start 1 --save seeds/origin.xml --attempts 3 --seconds 16
python "$REPO/agent/strict_pack.py" trials
python "$REPO/agent/chain_data.py" trials
python "$REPO/agent/progress_data.py" trials
```

三种提取器分别生成 `strict_add.npz`、`chain_data.npz` 和 `trials_good.npz`。若没有满足条件的连续过点片段，第二个提取器会提示没有可用样本。换起点时，`--start` 和 `--save` 必须对应。[清洗脚本](agent/clean191.py)还需要历史难点、分段和地形采样文件。仓库不含这些数据、存档或早期搜索实验的全部脚本；上面的示例不能单独重建完整训练集。

### 训练网络

```bash
python -m pip install torch
python "$REPO/agent/train_travel.py"
python "$REPO/agent/critic_data.py" outcomes1 ./training_rollouts
python "$REPO/agent/critic.py"
```

[train_travel.py](agent/train_travel.py) 使用加权成功动作训练策略网络。它读取 `field.npz`、`clean191.npz`、`strict_add.npz`、`recoveryData1_good.npz` 和 `originRecover1_good.npz`。数组键名和采样权重见脚本。

[critic_data.py](agent/critic_data.py) 从 `training_rollouts/<worker>/*.npz` 提取进展和跌落标签。每个文件需要包含 `ok` 为真的 JSON 记录 `record`，以及由 20 列观测和 3 列动作组成的矩阵 `a`。评价网络预留最后 50,000 条有效样本用于验证，训练时需要超过这个数量。

训练脚本在工作目录生成 `travel1.npz` 和 `risk1.npz`。推理默认读取 [weights/](weights/) 下的权重，合计 1.10 MiB，仅包含网络参数。动作记忆库需要单独构建，相关代码见 [episodic.py](agent/episodic.py)、[cross_memory.py](agent/cross_memory.py) 和 `*_fit.py` 系列脚本。
