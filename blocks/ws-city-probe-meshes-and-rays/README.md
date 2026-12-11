# City probe (meshes and rays)

Test: loads the city pieces, counts their triangles by material and times lidar rays against them.

An [EsaSim](https://esacode.com/) blueprint block: it runs on a worker, in Python (`backend.py`, `def run(ctx)`).

| | |
|---|---|
| Block | `ws-city-probe-meshes-and-rays` · version 2 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |
| Runs on | Any worker |

## Inputs

| Port | Type | Description |
|---|---|---|
| `city` City | Files (glb) | Several connections. |

## Outputs

| Port | Type | Description |
|---|---|---|
| `result` Result | Metrics (json) |  |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
