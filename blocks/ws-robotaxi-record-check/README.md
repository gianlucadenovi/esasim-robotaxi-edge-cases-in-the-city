# Robotaxi record check

Checks a robotaxi training record: pages of sample moments (ten cameras, lidar grid, inputs, teacher labels) and statistics

An [EsaSim](https://esacode.com/) blueprint block: it runs on a worker, in Python (`backend.py`, `def run(ctx)`).

| | |
|---|---|
| Block | `ws-robotaxi-record-check` · version 2 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |
| Runs on | Any worker |

## Inputs

| Port | Type | Description |
|---|---|---|
| `record` Record | Files (npz, json) | the drive's shard_*.npz and dataset.json Several connections. |

## Outputs

| Port | Type | Description |
|---|---|---|
| `pages` Pages | Files (jpg) |  |
| `stats` Stats | Files (json) |  |

## Settings

| Key | Type | Default | Description |
|---|---|---|---|
| `page_every` A page every | number | `50` | samples |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
