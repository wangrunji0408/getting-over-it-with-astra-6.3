# Getting Over It with Astra 6.3

[English](README.md) · 简体中文

**miniExact 是由 Astra 6.3 自主训练的《掘地求升》通关模型**，能从山脚出发，自己挥锤爬到片尾。

[8.78 MB 的模型文件](weights/miniExact.npz)包含压缩后的动作示范、路线和风险评分网络。运行时无需另备动作记忆库、地形文件或策略网络权重。

![历史通关轨迹：身体、锤头与完整路线](assets/ascent.gif)

动图是早期版本 08:59.92 通关的 10 倍速回放。青色表示身体，橙色表示锤头。miniExact 的实测成绩见下文。

## 试跑模型

安装 Git LFS 和 Python 3.10 或更新版本，在仓库根目录执行：

```bash
git lfs install
git lfs pull
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python agent/demo.py
```

演示先输入一条已知状态，再略微移动身体位置，分别测试精确匹配和相似状态检索。输出的三个数是相对于身体的目标位置和输入力度上限。这个测试不需要安装游戏。

## 实测表现

在 Linux 原版游戏中，从同一个山脚存档连续攀爬，三局分别用时 **17:38、21:32、17:05**，平均 **18:45**。三局的初始与后续随机种子分别为 (803743, 1734)、(803744, 1735)、(803745, 1736)。目前尚未达到平均 15 分钟的目标。

另一次测试从 1,000 个身体和锤头均已停稳的姿态中无放回随机抽取 100 个，NumPy 种子为 71239405。**79 个起点在 60 分钟游戏时间内通关**，成功局中位用时 19:57，失败按 60 分钟计入后平均 31:03。基线也通过了完全相同的 79 个起点。

## 模型是怎么学会攀爬的

1. **用原版游戏生成数据。** 多个游戏进程关闭画面和声音，从路线附近的存档出发，改变锤头位置、接近落点时的速度和动作，记录[短程尝试](agent/collect_sections.py)中的成功攀爬、打滑和跌落。
2. **学习哪些动作值得尝试。** 从连续运动中[提取有效动作](agent/chain_data.py)，按状态建立索引。用成功和失败轨迹中[后续的进展与跌落](agent/critic_data.py)训练[风险评分网络](agent/critic.py)。通过数值量化和重叠片段共享，整个模型压缩到 8,775,522 字节。
3. **记住快速开局。** 从一局快速通关示范中提取 5,647 对状态和动作。三局实测均在第 97.2 秒首次偏离示范。精确匹配失败时，[控制器](agent/controller.py)检索相似状态，给候选动作打分，遇到卡顿也会尝试脱困。

[miniExact](agent/mini.py)使用地图绝对坐标、运动状态、锤头和光标位置、近期输入及分区规则。它没有动作策略网络，也没有单独的失重区控制器。[运行器](agent/run.py)每秒决策 10 次，每秒根据目标和光标位置计算 120 次鼠标位移。

[![训练关键点地图](assets/waypoints.svg)](assets/waypoints.svg)

地图展示训练和评测时使用的参考路线，实际挥锤动作由当前状态决定。

## 运行 Linux 游戏

将 REPO 设为仓库的绝对路径，切换到独立实验目录。将兼容的 Linux x86-64 IL2CPP 游戏副本放入 game/，将起始存档放在 seeds/origin.xml。请核对[适配器偏移](native/tick.inc)与游戏版本。仅在数据链接不存在时创建，每次运行使用新输出目录。

```bash
ln -s GettingOverIt_Data game/Official_Data
g++ -std=c++17 -O2 "$REPO/native/lab.cpp" -pthread -ldl -Lgame -l:UnityPlayer.so \
  -Wl,-rpath,'$ORIGIN' -o game/Official.x86_64
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python "$REPO/agent/run.py" runs/attempt
python "$REPO/tools/hour_check.py" runs/attempt
python "$REPO/agent/replay.py" runs/attempt/1-1734.npz
```

校验脚本检查物理步长、轨迹连续性和片尾事件。离线回放根据已记录的状态重新计算决策，建议使用录制时的平台，跨平台数值差异可能改变检索结果。Mac 录制和可选叠图见[录像说明](fastrec/)。

仓库不包含游戏、存档或训练数据。分段采样还需要含关键点半径的 points191.json。现有脚本展示了训练流程，仅凭仓库无法还原全部历史数据。
