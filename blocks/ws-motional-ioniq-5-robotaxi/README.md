# Motional IONIQ 5 robotaxi

The robotaxi as a system of parts (VLS-128 + 2 QT128 lidars, FLR4+ and 10 corner radars, 13 cameras, GVPM, E-GMP drive units, ABS brakes, R-MDPS steering, 77.4 kWh pack): Robot Lab files, a MuJoCo tes

Use: Give its parts to Robot Lab (Robot in the lab: motional_ioniq5) writes its 33 parts as lab components. Simulate drives it in MuJoCo with the parts in the loop: wire lab/motional_ioniq5/robots/motional_ioniq5/* into Model. A city drive (50 km/h, a lane change round a parked van, a stop for a pedestrian that the lidars and radars see; the controller knows the car's pose only from the GVPM) and the car's own figures against Hyundai's (0-100 km/h, 100-0 km/h braking with ABS, turning circle). Writes drive.csv, report.json, drive.png and demo.json. The sensors' rays hit what is in geom group 0 (the road and the obstacles), never the car itself.

An [EsaSim](https://esacode.com/) blueprint block: it runs on a worker, in Python (`backend.py`, `def run(ctx)`).

| | |
|---|---|
| Block | `ws-motional-ioniq-5-robotaxi` · version 28 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |
| Runs on | Any worker |

## Inputs

| Port | Type | Description |
|---|---|---|
| `model` Model | Files (xml, obj, png) | Simulate, Drive the city: motional_ioniq5.xml, its .obj meshes and the logo .png Several connections. Optional. |
| `city` City | Files (glb) | Drive the city: the city pieces of the marketplace (procedural_city_5*.glb, new_york_city*.glb) Several connections. Optional. |

## Outputs

| Port | Type | Description |
|---|---|---|
| `lab` Lab | Files (json, py) | Its parts for Robot Lab |
| `result` Drive | Files (csv, json, png, geojson) | Simulate: drive.csv, report.json, drive.png, demo.json. Drive the city: drive.csv, report.json, route.geojson |

## Settings

| Key | Type | Default | Description |
|---|---|---|---|
| `use` Use | select | `"Give its parts to Robot Lab"` | Give: its parts for Robot Lab. Simulate: a test drive and the car's own figures in MuJoCo with the parts in the loop. Drive the city: a route through the city, live, with traffic lights (wire the city pieces into City) |
| `lab_robot` Robot in the lab | text | `"motional_ioniq5"` | The robot's folder in Robot Lab (lab/ROBOT) |
| `city_speed_kmh` Simulate: city speed | number | `50` | km/h |
| `drive_s` Simulate: longest drive | number | `40` | s |
| `route_m` City: route length | number | `3000` | m: the route goes from intersection to intersection until it is this long |
| `drive_min` City: drive for | number | `0` | minutes of simulated time; 0: until you stop the run (rides one after another) |
| `live_speed` City: live speed | number | `1` | 1: real time in the 3D view; 2: twice as fast; 0: as fast as the worker goes, nothing live |
| `lidar_in_view` City: lidar points in the view | select | `"true"` | the three lidars' points, once a second, in the 3D view |
| `model_yaw_deg` City: the 3D model's heading | number | `90` | deg about z from the simulation's heading to the view's model (its glTF faces along -y) |
| `outside_c` City: outside temperature | number | `9` | deg C, for the dashboard and the battery |
| `drag_cd` Drag coefficient (with the sensor kit) | number | `0.33` | the IONIQ 5's own is 0.288 (Hyundai); the roof unit and pods add to it (assumed) |
| `frontal_area_m2` Frontal area | number | `2.75` | m2, with the roof unit (derived from the model) |
| `rolling_resistance` Rolling resistance | number | `0.011` | coefficient (assumed, low-rolling-resistance EV tyres) |
| `seed` Seed | number | `1` | the route, the lights' timing and the sensors' noise |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
