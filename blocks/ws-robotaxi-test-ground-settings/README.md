# Robotaxi test ground settings

The world the trained driver is tested in: weather, hour, cars driving and parked, route; starts a test drive and changes the world live while it goes on

Wire the drive's live stream (a Telemetry block with the env channel) into Data. Start a test drive starts a run of the flow with these settings on the drive node (setting Drive node). While the run goes on, a change of weather, hour or traffic is sent to the drive at once.

An [EsaSim](https://esacode.com/) blueprint block: a view that draws in the browser, in JavaScript (`frontend.js`, `function render(ctx)`).

| | |
|---|---|
| Block | `ws-robotaxi-test-ground-settings` · version 2 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |

## Inputs

| Port | Type | Description |
|---|---|---|
| `data` Data | Stream | the drive's live stream (env channel: what it has now) Optional. |

## Settings

| Key | Type | Default | Description |
|---|---|---|---|
| `node` Drive node | text | `"drive"` | the id of the robotaxi node in the flow the settings go to |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
