# Robotaxi · IONIQ 5 class (simplified)

A simplified robotaxi modeled on Motional's use case (not affiliated): 29 sensors and real drive units as parts, a MuJoCo test drive, and drives through the city with weather and traffic

A simplified robotaxi modeled on Motional's use case (not affiliated with or endorsed by Motional); its flank badges carry the EsaSim logo. Use: Give its parts to Robot Lab (Robot in the lab: motional_ioniq5) writes its 33 parts as lab components. Simulate drives it in MuJoCo with the parts in the loop: wire lab/motional_ioniq5/robots/motional_ioniq5/* into Model. A city drive (50 km/h, a lane change round a parked van, a stop for a pedestrian that the lidars and radars see; the controller knows the car's pose only from the GVPM) and the car's own figures against Hyundai's published ones (0-100 km/h, 100-0 km/h braking with ABS, turning circle). Writes drive.csv, report.json, drive.png and demo.json. The sensors' rays hit what is in geom group 0 (the road and the obstacles), never the car itself. DAgger: driver = student, cameras = record, takeover = on records the teacher's commands at the student's own states, the teacher taking the wheel when the student strays.

An [EsaSim](https://esacode.com/) blueprint block: it runs on a worker, in Python (`backend.py`, `def run(ctx)`).

| | |
|---|---|
| Block | `ws-motional-ioniq-5-robotaxi` · version 72 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |
| Runs on | Any worker |

## Inputs

| Port | Type | Description |
|---|---|---|
| `model` Model | Files (xml, obj, png) | Simulate, Drive the city: motional_ioniq5.xml, its .obj meshes and the badge .png Several connections. Optional. |
| `city` City | Files (glb) | Drive the city: the city pieces of the marketplace (procedural_city_5*.glb, new_york_city*.glb), and the traffic car models for the cameras Several connections. Optional. |
| `student` Student | Files (pt, json) | driver = student: the trained driver (student_ts.pt and student.json from the student driver trainer) Several connections. Optional. |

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
| `traffic_cars` City: cars driving | number | `14` | other cars driving round the robotaxi (changed live by the test ground's Settings: control traffic_cars) |
| `parked_cars` City: parked cars | number | `26` | parked cars along the kerbs near it (control parked_cars) |
| `weather` City: weather | select | `"clear"` | as the cameras and the lidars feel it: clouds and haze in the pictures, rain streaks, fog closing in to ~90 m; lidar returns lost and spurious ones close by in rain and fog (the teacher's own perception is not affected). Changed live: control weather; the 3D view of the test ground follows it |
| `driver` City: who drives | select | `"teacher"` | teacher: the rule-based driver (knows the map and the other cars). student: the trained network wired into Student, from the car's own sensors only (needs cameras check or record, at the size it learnt from); the scorecard goes in report.json, and live: what it perceives (channel perception) and its |
| `takeover` City: the teacher takes over | select | `"off"` | driver = student: when the student strays from its lane (takeover_lat_m) or its heading (takeover_head_deg), the teacher takes the wheel for takeover_s seconds and hands it back; counted in the scorecard. With cameras = record: a DAgger round, the teacher's commands recorded at the student's own sta |
| `takeover_lat_m` City: takeover when off its lane by | number | `1.5` | m from its lane's line |
| `takeover_head_deg` City: takeover when its heading is off by | number | `25` | deg from its lane's direction |
| `takeover_s` City: the teacher keeps the wheel for | number | `3` | s |
| `comfort` City: passenger comfort | select | `"on"` | on: the teacher plans gentle stops and curves, and a comfort layer smooths whoever drives: acceleration capped, jerk limited, hard braking only when needed. Comfort figures go in report.json, the scorecard, the score stream and drive.csv |
| `comfort_accel_mps2` City: most acceleration (comfort) | number | `1.5` | m/s2 |
| `comfort_decel_mps2` City: ordinary braking up to | number | `2` | m/s2: braking eases in up to this; beyond it (an emergency, a late stop) it is applied fast, with no cap |
| `comfort_jerk_mps3` City: jerk limit | number | `1.5` | m/s3: how fast the acceleration may change (braking eases in at twice this) |
| `cameras` City: cameras | select | `"off"` | check: the ten cameras rendered on the worker's GPU (OpenGL), a page of them saved every few seconds (cams_*.jpg). record: training samples for a student driver (shard_*.npz and dataset.json): the cameras, lidars, radars, the car's motion and the next turn, with the teacher's commands. Wire the four |
| `cam_hour` City: cameras' hour of the day | number | `15.5` | the sun and sky in the camera pictures; -1: a random daylight hour for each drive (changed live: control hour) |
| `cam_width` City: camera width | number | `480` | pixels |
| `cam_height` City: camera height | number | `270` | pixels |
| `cam_check_s` City: a camera page every | number | `15` | s of simulated time (check) |
| `rec_dt` City: a training sample every | number | `0.2` | s of simulated time (record; and the student's decisions) |
| `rec_per_shard` City: samples a shard | number | `200` | record: samples in each shard_*.npz |
| `drag_cd` Drag coefficient (with the sensor kit) | number | `0.33` | the IONIQ 5's own is 0.288 (Hyundai); the roof unit and pods add to it (assumed) |
| `frontal_area_m2` Frontal area | number | `2.75` | m2, with the roof unit (derived from the model) |
| `rolling_resistance` Rolling resistance | number | `0.011` | coefficient (assumed, low-rolling-resistance EV tyres) |
| `seed` Seed | number | `1` | the route, the lights' timing and the sensors' noise |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
