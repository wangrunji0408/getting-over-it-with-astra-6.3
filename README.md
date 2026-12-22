# Getting Over It with Astra 6.3

English · [简体中文](README-CN.md)

Astra 6.3 autonomously trained this AI model to beat *Getting Over It with Bennett Foddy* on its own.

![The model’s climb from the start to the credits, with a close-up of the hammer and a full-map trace](assets/ascent.gif)

**08:59.92 · 10× replay.** The close-up tracks the body in cyan and the hammerhead in orange. The map on the right shows the full route, including falls and retries. Both traces come from recorded physics positions, not predicted targets.

**What runs from a fresh clone?** The inference demo runs both networks on a synthetic observation without launching Unity. The full controller also needs the Linux game, route, terrain and examples of successful actions. These are not distributed here.

## Try the networks

Use Python 3.10 or newer. PyTorch is only needed for training.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python agent/demo.py
```

The first line gives a target relative to the body `(x, y)` and a cap on input magnitude. The second gives two progress estimates at different horizons and a fall score. The score is not a calibrated probability. The demo uses an empty terrain field, so its output tests inference, not climbing ability.

## How it climbs

1. [Navigation](agent/navigation.py) selects a waypoint using the current position and progress. The goal can change after a fall.
2. The [policy](agent/general_policy.py) encodes motion, the relative goal and local terrain into 111 features. Three 320-unit SiLU layers predict eight possible action modes. The policy samples a target and an input cap at 10 Hz.
3. The [controller](agent/controller.py) can replace that proposal with an action from a similar successful state. A [critic](agent/critic.py) scores candidate outcomes. Unlike the local policy, the full controller uses map coordinates and region-specific recovery rules. [Flight](agent/flight.py) handles coasting near the summit.
4. The [runner](agent/run.py) holds the target for 12 physics ticks. At 120 Hz it recomputes the error between the desired target and the in-game cursor and sends a capped `(dx, dy)` to the [Linux adapter](native/).

The [macOS recorder](fastrec/) uses the Select2 controller and captures accelerated Unity gameplay with sound. A recorded run with seed 14083 reached the finish in **15:45.78** and showed the credits.

## Waypoint map

Read from the bottom up. The cyan line connects climbing waypoints **1–183**. The controller can target **183** on approach to the flight zone. Once in flight, it aims directly at **191**. The dashed line shows the target direction, not a prescribed path. Unused points **184–190** are omitted.

[![Waypoint map from the foot of the mountain to the finish](assets/waypoints.svg)](assets/waypoints.svg)

## How the training data was generated

**Run short climbs in parallel.** Multiple Linux instances of the original Unity game ran without graphics or sound. We loaded saves near waypoints and varied starting positions, hammer angles or action sampling seeds. For difficult moves, we also started one ledge earlier or replayed a promising approach and tried different swings from there.

**Record the state and action together.** We logged body, hammerhead and cursor positions at 120 Hz. Every 12 physics ticks, we stored 20 observations (positions, velocities, recent mouse inputs and relative goal) and three action values (relative target coordinates and an input cap). The training code uses the recorded positions to sample terrain around the body and hammerhead.

**Select examples by outcome.** [Strict samples](agent/strict_pack.py) require entering the next waypoint's radius. Some hard-section searches also accepted landing at a later waypoint. [Moving transitions](agent/chain_data.py) capture arrivals with momentum followed by another hit. [Recovery examples](agent/progress_data.py) are scored by route progress over the next 0.5–5 seconds. A failed run can still contain useful moves.

## How the model learned to climb

1. **Learn from successful moves.** We checked waypoint hits against the recorded positions, removed duplicate and idle rows from the extra hard-section samples, and balanced sampling across sections. Recovery examples account for 40% of the policy's training draws, not necessarily 40% of the raw data.
2. **Preserve different ways to move.** The [policy](agent/train_travel.py) was trained from scratch for 14 epochs by maximizing the likelihood of demonstrated actions under an eight-component Gaussian mixture. If a push and a pull can both work, the model can represent both instead of averaging them into a weak movement.
3. **Learn from setbacks too.** The [critic](agent/critic.py) trained for 10 epochs on outcomes from actual runs, including failures. At six offsets from 0.4 to 5.8 seconds, we measured route progress and checked whether the player was more than seven units below the starting height. The critic learns two progress estimates and a fall score.
4. **Test the whole controller.** We indexed successful actions by state, tested difficult sections separately, then ran uninterrupted climbs. The results below measure the policy, critic, action retrieval and navigation together. The two neural networks alone were not evaluated as the complete agent.

## Full-game results

In six uninterrupted runs from the start, the hybrid controller reached the credits within 60 minutes of **simulated game time**. There were no mid-run reloads or manual interventions.

| Batch | Run 1 | Run 2 | Run 3 |
| :--- | ---: | ---: | ---: |
| 1 | 12:41.48 | 17:05.70 | 21:46.39 |
| 2 | 34:39.99 | 08:59.92 | 17:45.88 |

The runs shared a seed for the first three minutes of closed-loop control, then used different seeds. These are six observations, not a guarantee of success. They were measured before the code was reorganized for publication. The published controller matched all 5,400 decisions when fed the recorded states from one run. This checks decision replay, not a new physics simulation.

## Running with private assets

Use a separate working directory. Set `REPO` to the absolute path of this checkout before changing directories. The following commands assume you already have the following compatible inputs:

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

The adapter targets a specific Linux x86-64 IL2CPP build. Check the offsets in [tick.inc](native/tick.inc) against your build. Use an isolated game copy with `UnityPlayer.so`, `GameAssembly.so` and `GettingOverIt_Data/`. Create the data symlink only if absent. Choose a new output directory for each run.

```bash
ln -s GettingOverIt_Data game/Official_Data
g++ -std=c++17 -O2 "$REPO/native/lab.cpp" -pthread -ldl -Lgame -l:UnityPlayer.so \
  -Wl,-rpath,'$ORIGIN' -o game/Official.x86_64
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python "$REPO/agent/run.py" runs/attempt --seed 1715 --seconds 3600
python "$REPO/tools/hour_check.py" runs/attempt
python "$REPO/agent/replay.py" runs/attempt/1-1715.npz
```

[hour_check.py](tools/hour_check.py) checks the start, timing, trajectory continuity and credits event. Large position jumps require matching in-game teleporter evidence. [replay.py](agent/replay.py) recomputes decisions offline from saved observations.

## Training on your own data

### Collect new samples

In the Linux workspace above, use an existing policy and a matching checkpoint. This example samples ordered waypoint hits with a different seed for each attempt:

```bash
python "$REPO/agent/collect_sections.py" trials --start 1 --save seeds/origin.xml --attempts 3 --seconds 16
python "$REPO/agent/strict_pack.py" trials
python "$REPO/agent/chain_data.py" trials
python "$REPO/agent/progress_data.py" trials
```

The extractors produce `strict_add.npz`, `chain_data.npz` and `trials_good.npz`. The second reports when no moving transition qualifies. Change `--start` and `--save` together. [Cleaning](agent/clean191.py) also requires historical hard-section, segment and terrain archives. These datasets, saves and some early search scripts are not distributed, so the example alone cannot regenerate the full training set.

### Train the networks

```bash
python -m pip install torch
python "$REPO/agent/train_travel.py"
python "$REPO/agent/critic_data.py" outcomes1 ./training_rollouts
python "$REPO/agent/critic.py"
```

[train_travel.py](agent/train_travel.py) fits the policy on weighted successful actions. It expects `field.npz`, `clean191.npz`, `strict_add.npz`, `recoveryData1_good.npz` and `originRecover1_good.npz`. See the script for the array keys and sampling weights.

[critic_data.py](agent/critic_data.py) derives progress and fall targets from `training_rollouts/<worker>/*.npz`. Each archive needs a JSON `record` with `ok` set to true and an `a` matrix with 20 observation and 3 action columns. The critic reserves the last 50,000 eligible rows for validation, so you need more than that to train.

Training writes `travel1.npz` and `risk1.npz` in the working directory. Inference reads [weights/](weights/) (1.10 MiB total). The weights contain only network parameters. Training does not rebuild the separate action memories; see [episodic.py](agent/episodic.py), [cross_memory.py](agent/cross_memory.py) and the `*_fit.py` scripts for their construction.
