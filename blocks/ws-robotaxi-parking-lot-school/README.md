# Robotaxi · parking lot school

The robotaxi practises in a walled parking lot from its own lidars and radars: reach a target and stop, without touching cones, posts, parked or moving cars

Wire the robotaxi model into Model. Each run trains for the hours set, through three stages (reach the target and stop; obstacles in the way; moving cars crossing, braking ahead, pulling out), moving on when 80% of runs arrive and no more than 5% touch anything; then a fixed test. Wire a previous lot_policy.pt into Policy to go on from it. The rewards and penalties come only from what the car senses: progress to the target (GNSS), any touch (larger when its lidar/radar had shown the thing in its path), time to collision from its lidar/radar, the speed limit, harsh motion.

An [EsaSim](https://esacode.com/) blueprint block: it runs on a worker, in Python (`backend.py`, `def run(ctx)`).

| | |
|---|---|
| Block | `ws-robotaxi-parking-lot-school` · version 10 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |
| Runs on | NVIDIA GPU |

## Inputs

| Port | Type | Description |
|---|---|---|
| `model` Model | Files (xml, obj, png) | motional_ioniq5.xml, its .obj meshes and the badge .png Several connections. |
| `policy` Policy | Files (pt, json) | optional: lot_policy.pt from an earlier run, to go on from it (its stage too) Several connections. Optional. |

## Outputs

| Port | Type | Description |
|---|---|---|
| `model` Policy | Files (pt, json) | lot_policy.pt (saved after every update) and lot_policy.json |
| `result` Report | Files (json, png) | report.json (the training's history and the test) and pictures of test runs from above |
| `lab` Lab | Files (json, py) | use = Give its parts to Robot Lab |

## Settings

| Key | Type | Default | Description |
|---|---|---|---|
| `use` Use | select | `"Practise in the parking lot"` |  |
| `hours` Train for | number | `8` | hours, the test included |
| `start_stage` Start at stage | number | `1` | 1 reach the target and stop; 2 obstacles in the way; 3 moving cars (a policy wired into Policy starts at its own stage) |
| `warmup_runs` Warm-up runs | number | `60` | runs driven by a simple driver (it too sees only through the car's sensors) for the policy to copy first, to get it moving; 0: none. Not with a policy wired into Policy |
| `rollout` Decisions an update | number | `2048` | practice decisions (5 a second) gathered before each learning step |
| `lr` Learning rate | number | `0.0003` |  |
| `test_runs` Test runs | number | `60` | fixed runs at the end, a third at each stage, with its own choices (no exploring) |
| `lab_robot` Robot in the lab | text | `"motional_ioniq5"` |  |
| `drag_cd` Drag coefficient (with the sensor kit) | number | `0.33` |  |
| `frontal_area_m2` Frontal area | number | `2.75` |  |
| `rolling_resistance` Rolling resistance | number | `0.011` |  |
| `seed` Seed | number | `1` | the practice runs' layout and the sensors' noise |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
