# City map · click to go

A live map of a driving simulation's city (streets, lights, route, car): click a street to send the vehicle there.

Wire a Telemetry block's stream (channels site, car, lights, nav, as the robotaxi's Drive the city sends them) into Data. Click a street: the destination goes to the running drive on the control channel ({control: goal, value: [x, y]}). Anywhere: a random destination. Wheel to zoom, drag to move, Follow to keep the car in the middle.

An [EsaSim](https://esacode.com/) blueprint block: a view that draws in the browser, in JavaScript (`frontend.js`, `function render(ctx)`).

| | |
|---|---|
| Block | `ws-city-map-click-to-go` · version 3 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |

## Inputs

| Port | Type | Description |
|---|---|---|
| `data` Data | Stream | the drive's live channels: site, car, lights, nav |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
