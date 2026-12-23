# Getting Over It with Astra 6.3

English · [简体中文](README-CN.md)

Astra 6.3 autonomously trained **miniExact**, a model that plays *Getting Over It with Bennett Foddy* from the foot of the mountain to the credits.

[One 8.78 MB file](weights/miniExact.npz) contains the compressed action demonstrations, route and neural risk scorer. The demo and game runner need no separate action library, terrain file or policy weights.

![Historical climb with body, hammerhead and full route](assets/ascent.gif)

The 10× animation shows an earlier controller's 08:59.92 run. Cyan tracks the body and orange tracks the hammerhead. The miniExact measurements are below.

## Try the controller

Install Git LFS and Python 3.10+ first. From the checkout:

```bash
git lfs install
git lfs pull
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python agent/demo.py
```

The demo looks up a recorded state, then moves it slightly to exercise ordinary retrieval. Each output is a target relative to the body and a limit on input magnitude. No Unity installation is needed for this check.

## Results

Three uninterrupted Linux trials from the original save reached the credits in **17:38, 21:32 and 17:05** (mean **18:45**). The initial and later seed pairs were (803743, 1734), (803744, 1735) and (803745, 1736). These three trials do not establish a 15-minute average.

In a separate test, **79 of 100** randomly selected settled poses reached credits within 60 simulated minutes. The median successful time was 19:57. Counting failures as 60 minutes, the mean was 31:03. The sample was drawn without replacement from 1,000 body-and-hammer poses with NumPy seed 71239405. The baseline passed exactly the same 79 poses.

## How the model learned

1. Multiple headless instances of the original Unity game ran [short attempts](agent/collect_sections.py) from saves around the route. Varying hammer positions, approach velocities and actions produced successful climbs, slips and falls.
2. We [extracted moving transitions](agent/chain_data.py), indexed demonstrations by state and trained a [risk scorer](agent/critic.py) on [progress and falls](agent/critic_data.py) from both successes and failures. Quantization and shared overlapping clips keep the complete package at 8,775,522 bytes.
3. A fast training run contributed 5,647 exact state/action pairs. This effectively memorizes the opening. All three measured runs first diverged at 97.2 seconds. On a miss the [controller](agent/controller.py) retrieves similar states, scores candidates and can recover from stalls.

[miniExact](agent/mini.py) uses absolute map coordinates, motion, hammer and cursor state, recent inputs and region-specific rules. It has no action policy network or separate flight controller. The [runner](agent/run.py) chooses actions at 10 Hz and converts the target to cursor deltas at 120 Hz.

[![Training waypoint map](assets/waypoints.svg)](assets/waypoints.svg)

The map shows the route used to organize training and evaluation. It does not prescribe a sequence of movements.

## Run the Linux game

Set REPO to the absolute checkout path and switch to a separate lab directory. Supply your own compatible Linux x86-64 IL2CPP copy under game/ and a starting save at seeds/origin.xml. Check [adapter offsets](native/tick.inc) against your build. Create the data link only if absent and use a fresh output directory.

```bash
ln -s GettingOverIt_Data game/Official_Data
g++ -std=c++17 -O2 "$REPO/native/lab.cpp" -pthread -ldl -Lgame -l:UnityPlayer.so \
  -Wl,-rpath,'$ORIGIN' -o game/Official.x86_64
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python "$REPO/agent/run.py" runs/attempt
python "$REPO/tools/hour_check.py" runs/attempt
python "$REPO/agent/replay.py" runs/attempt/1-1734.npz
```

The audit checks physics timing, continuity and the credits event. Replay verifies decisions on saved observations; use the original platform because numerical differences can change retrieval. See [macOS recording](fastrec/) for capture and optional overlays.

The game, saves and training datasets are excluded. Sampling new sections also requires points191.json with waypoint radii. The scripts illustrate the training pipeline; the original dataset cannot be rebuilt from this checkout alone.
