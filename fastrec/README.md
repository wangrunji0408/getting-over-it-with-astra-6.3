# Accelerated recording on Apple Silicon

This is the local capture setup for the Steam macOS 1.85 build. It needs the matching game, Xcode command line tools, FFmpeg with VideoToolbox and the private assets described below. The public inference demo does not require these files.

[Select2](select2.py) augments the original controller with short sequences retrieved by state and scored for sustained progress. Before retrieval, it checks 1.5 seconds of body and relative hammer motion. If both stay nearly still, it releases the contact and sweeps the hammer, alternating directions on retries. The adapter preserves the same cursor mode as the Linux input bridge. Even with identical inputs, tiny differences after loading a save can change later collisions; the seed does not specify a fixed movie.

## Prepare a local workspace

Run from the repository root. Place an independent copy of the app at `fastrec/Practice.app` and an isolated game profile under `fastrec/Library/Application Support/net.Foddy.GettingOverIt/SaveSystem/Cloud/local/profile.xml`. The builder checks the original Steam library hash and modifies the copy. Keep the checkout path short: the assembly stubs include absolute paths and have fixed size limits.

Put the action memories, terrain field and points191.json listed in the [main README](../README.md) in fastrec/, along with the starting save as origin.xml. Put plans.json in linux/seeds/. Build the extra route memory from your own training runs, from a directory containing points191.json:

```bash
python "$REPO/agent/route_fit.py" training_runs/first training_runs/second
```

Each input directory contains worker subdirectories with full rollout NPZ files (record and a). The output is models/general/sprint63/route.npz in the checkout. The builder refuses to overwrite an existing memory.

## Build and record

```bash
python fastrec/practice.py --checkpoints --check
python fastrec/practice.py --checkpoints
clang++ -std=c++17 -dynamiclib -fobjc-arc -fblocks fastrec/capture.mm \
  -framework Cocoa -framework QuartzCore -framework Metal -framework AudioUnit \
  -framework AudioToolbox -framework CoreAudio -o fastrec/capture.dylib
python fastrec/record14083.py
```

Run only one recorder per workspace. The launcher archives previous outputs, loads the starting save, then records 1080p60 HEVC and stereo audio. It stops the controller at Y > 472.598 or two game hours. If the height threshold was reached, it checks audio/video lengths and muxes Astra-6.3-full-run.mp4. Check the final frames for credits; the height threshold itself is not a credits event. The status log and run-14083.npz contain progress and the completed trajectory respectively.
