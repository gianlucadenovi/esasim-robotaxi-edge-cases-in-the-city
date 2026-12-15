# Robotaxi student driver trainer

Trains a driver network from the robotaxi's own sensors (10 cameras, lidar grid, motion, next turn) by imitating the teacher

An [EsaSim](https://esacode.com/) blueprint block: it runs on a worker, in Python (`backend.py`, `def run(ctx)`).

| | |
|---|---|
| Block | `ws-robotaxi-student-driver-trainer` · version 18 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |
| Runs on | NVIDIA GPU |

## Inputs

| Port | Type | Description |
|---|---|---|
| `records` Records | Files (npz, json) | the record drives' results (shard_*.npz): each drive is kept whole in training or checking Several connections. |
| `init` Start from | Files (pt, json) | optional: a previous student (student_ts.pt) to go on training from, for a DAgger round Several connections. Optional. |

## Outputs

| Port | Type | Description |
|---|---|---|
| `model` Student | Files (pt) | student.pt: the weights with the best checking loss |
| `result` Training | Files (json, png) |  |

## Settings

| Key | Type | Default | Description |
|---|---|---|---|
| `epochs` Epochs | number | `10` |  |
| `batch` Batch | number | `16` | samples a step (each sample is ten pictures) |
| `lr` Learning rate | number | `0.0003` |  |
| `val_share` Drives kept for checking | number | `0.2` | share of the drives, never trained on |
| `pretrained` Start from ImageNet weights | select | `"true"` |  |
| `cuda_torch` Use the GPU (CUDA torch) | select | `"true"` | true: a CUDA build of torch from the worker's cache (data/cache/torch-cuda), installed there once if missing |
| `seed` Seed | number | `1` |  |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
