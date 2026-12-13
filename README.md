<!-- esasim: cover -->
![Robotaxi edge cases in the city](assets/cover.jpg)
<!-- /esasim: cover -->

<div align="center">

# Robotaxi edge cases in the city

**A simplified robotaxi system modeled on Motional's robotaxi use case. An IONIQ 5-class car with 29 sensors and real drive units drives a city with traffic, traffic lights, parked cars, any hour and any weather. A rule-based teacher drives and records; a student network learns to drive from the car's own sensors only, lesson by lesson, and is tested on a test ground where you change the world live.**

![type](https://img.shields.io/badge/type-Autonomous%20vehicles-blue) ![language](https://img.shields.io/badge/language-Python%20%C2%B7%20PyTorch-3776AB) ![runs on](https://img.shields.io/badge/runs%20on-GPU%20worker%20%28CUDA%20%2B%20OpenGL%29-6f42c1) ![status](https://img.shields.io/badge/student-in%20training-orange) [![made with](https://img.shields.io/badge/made%20with-EsaSim-0b7285)](https://esacode.com/)

*An independent research simulation, not affiliated with, sponsored or endorsed by Motional or Hyundai.*

![The robotaxi in the rain, in the Drive the city view](pictures/drive-the-city-rain.jpg)

</div>

## Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [The car and its sensors](#the-car-and-its-sensors)
- [The city and its world](#the-city-and-its-world)
- [The two drivers](#the-two-drivers)
- [Flows](#flows)
- [Training the student](#training-the-student)
- [Results so far](#results-so-far)
- [Blocks, assets and datasets](#blocks-assets-and-datasets)
- [What you need](#what-you-need)
- [How to run it](#how-to-run-it)
- [Known issues and next steps](#known-issues-and-next-steps)
- [Data and licences](#data-and-licences)

## Overview

The project has three working flows:

| Flow | What it does | What you see |
|---|---|---|
| **2 · Drive the city** | The robotaxi drives rides one after another through the city, live, with the rule-based teacher at the wheel. Click the map to send it somewhere. | 3D view of the car in the city, city map, speed, power, body motion and events. |
| **3 · Train the student driver** | Twelve teacher drives record what the sensors read and what the teacher does. A network learns to drive from them with a skills curriculum. An exam drive tests it on an unseen route. | The teacher drives live, record pages, loss and validation charts, the student's guesses on unseen drives, the exam. |
| **4 · Test the student driver** | The test ground: the trained student drives the city from its own sensors. Change the weather, the hour and the traffic live from a settings dialog. | 3D view, all ten cameras, the student's perception page, its scorecard (car hits, red lights, kerbs, steering difference from the teacher). |

**The rule of the project.** The student knows only what the car senses: the cameras, the lidars, the radars, the GNSS/IMU and the navigation route it computes from them. It never sees the map, the other cars' positions or the lights' states. Map knowledge appears only as training labels (lane offset, light state, stop-line distance), never as an input.

| Night, chase camera: street lamps found on the city's poles light the road | Night, driver's seat: the dashboard, the HUD and the rain on the glass |
|---|---|
| ![Night drive under orange street lights](pictures/night-street.jpg) | ![Night drive from the driver's seat, with the dashboard](pictures/night-cockpit.jpg) |

## Architecture

![Architecture](pictures/architecture.png)

Everything runs inside one workspace block, **Robotaxi · IONIQ 5 class (simplified)** (`ws-motional-ioniq-5-robotaxi`). It holds the car (33 part blocks wired inside it), the world (streets, traffic, lights, weather, hour) and two drivers. In *Drive the city* mode it:

1. builds the city from the marketplace pieces: the street graph, a 0.2 m ground map for the physics (streets, kerbs, sidewalks, posts, buildings), the street lamps found on the city's poles, the traffic lights;
2. steps the car's physics with its parts in the loop: drive units, ABS brakes, steering, battery, body roll and pitch, kerb contact;
3. reads its sensors: cameras rendered with OpenGL on the worker's GPU, lidar and radar rays cast in the city, GNSS/IMU with its error;
4. lets a driver (teacher or student) choose steering, drive, brake and a target speed;
5. streams telemetry to the views and, when recording, writes training samples in shards.

The views and the drive talk both ways: the drive sends telemetry (`car`, `lights`, `site`, `nav`, `event`, `traffic`, `env`, `lidar`, `cams`, `perception`, `score`), and the views send controls back on the `control` channel (weather, hour, traffic, parked cars, a goal on the map, reset).

## The car and its sensors

A simplified IONIQ 5-class robotaxi (AWD, 4,655 x 1,890 mm, 3,000 mm wheelbase, about 2,180 kg with the sensor kit), with a sensor suite modeled on Motional's public robotaxi use case. It is a simulation model, not Motional's vehicle or software. Its flank badges carry the EsaSim logo.

![The simplified robotaxi with its EsaSim badge](pictures/robotaxi-esasim-badge.png)

| Part | Block | In the simulation |
|---|---|---|
| Roof lidar | Ouster Alpha Prime VLS-128 | 128 beams; with the fender lidars, a top view grid of 128 x 128 cells of 0.5 m (16 m behind, 48 m ahead, ±32 m sideways) |
| 2 fender lidars | Hesai QT128 | close-range coverage round the car |
| Front radar | Aptiv FLR4+ (imaging) | long range ahead |
| 10 corner radars | Aptiv corner radar (SRR class) | front, fenders, roof and rear corners |
| 13 cameras | front narrow / mid / wide, left and right front and rear, rear left / right, fenders, bumpers | 10 views are rendered for the student at 256 x 144 (narrow, front, wide, left, right, left back, right back, rear, bumper L, bumper R), with the weather in the picture |
| GNSS/IMU | Aptiv GVPM | the pose, with a slowly drifting error (~0.5 m, 0.6°) |
| Drive units | Hyundai E-GMP | front 74 kW / 255 Nm, rear 165 kW / 350 Nm |
| Brakes | IONIQ 5 with ABS | |
| Steering | Hyundai R-MDPS | |
| Battery | E-GMP 77.4 kWh | state of charge and power on the dashboard |

The same block can also hand its parts to Robot Lab, or run a MuJoCo test drive that checks the car's figures against Hyundai's (0-100 km/h, 100-0 km/h braking with ABS, turning circle).

**What the cameras see, in three weathers** (record pages from run 1923: the ten cameras, the lidar grid, and the sample's inputs and labels as text):

![Cameras, clear](pictures/cameras-clear.jpg)
![Cameras, rain](pictures/cameras-rain.jpg)
![Cameras, fog](pictures/cameras-fog.jpg)

## The city and its world

- **Streets.** Procedural City 5 and New York City pieces from the marketplace: about 2.3 M triangles, 119 intersections, 194 street segments, 97 of them with traffic lights.
- **Traffic.** Cars driving round the robotaxi (`traffic_cars`, default 14) and cars parked along the kerbs near it (`parked_cars`, default 26), drawn in the cameras with four car models.
- **Hour.** Any hour: the sky, the sun, the street lamps and the cameras' light follow it.
- **Weather.** How the cameras and the lidars feel it (the teacher's own perception is not affected):

| Weather | Clouds | Haze | Rain streaks | Fog | Lidar returns kept | Lidar range | Spurious close returns |
|---|---|---|---|---|---|---|---|
| clear | 0.15 | 0.0012 | - | - | 100 % | 200 m | 0 |
| cloudy | 0.75 | 0.0020 | - | - | 100 % | 200 m | 0 |
| drizzle | 0.88 | 0.0050 | 0.3 | 0.15 | 93 % | 120 m | 15 |
| rain | 0.97 | 0.0080 | 0.85 | - | 80 % | 80 m | 60 |
| fog | 0.92 | 0.0350 | - | 1.0 | 85 % | 45 m | 25 |

## The two drivers

**The teacher** (`driver = teacher`) is rule-based and knows the map, the lights and the other cars. It follows the route lane by lane and stops at red and yellow lights. It waits behind blocked lanes, goes round obstacles when the other lane is free, and backs up when it is too close. After 45 s stuck it is placed back on the route. While recording it is **pushed off its line on purpose** every 5-11 s (a steering offset of 0.05-0.14 rad for 0.5-1.4 s, or a late brake), so the student also sees how to recover. The labels stay the teacher's own commands.

**The student** (`driver = student`) is the trained network, loaded as TorchScript (`student_ts.pt` + `student.json`). Every step it gets:

| Input | What it is |
|---|---|
| `cams` | the 10 camera pictures, 256 x 144 |
| `bev` | the lidar top view grid, 2 channels (height, returns), with the weather's losses and clutter |
| `ego` | wheel speed and acceleration ahead (the yaw rate, the lateral acceleration and the steering angle are masked, so it cannot just repeat its own steering) |
| `nav` | the next turn (straight, left, right, arrive), metres to it, metres to the destination |
| `route` | the navigation's route ahead: 8 points 5 m apart, placed from the GNSS/IMU pose with its error |

It answers with **steering, drive, brake and a target speed**, and also says what it believes: the light for its lane, the distance to the stop line and to the obstacle in its path, its lane offset and heading error. These are shown on its perception page.

![The student network](pictures/network.png)

## Flows

### 2 · Drive the city

| Node | Block | Settings |
|---|---|---|
| The robotaxi model | Project assets | `motional_ioniq5.xml`, its `.obj` meshes and the EsaSim badge texture |
| The city | Project assets | `procedural_city_5_*.glb`, `new_york_city_*.glb` |
| The robotaxi drives the city | Robotaxi · IONIQ 5 class (simplified) | use *Drive the city*, route 3,000 m, drive until stopped, live speed 1, seed 1 |
| Live | Telemetry | channels `car, lights, site, nav, event, traffic`, every 0.2 s |
| The robotaxi in the city | 3D scene | `scenes/city.scene.json`: chase, driver's seat and camera views, sound, weather, brightness, *go here*, *swerve to the kerb*, *emergency stop*, *reset* |
| City map · click to send the robotaxi | City map | the route and the car; click a street to send it there |
| Drive | Timeline | speed, target, limit, battery power and charge, what is in the path, body roll and pitch |

### 3 · Train the student driver

![Flows 3 and 4](pictures/pipeline.png)

| Node | What it does |
|---|---|
| rec1-rec12 | Twelve teacher drives (seeds 11-22, 8 min each, a sample every 0.3 s, cameras 256 x 144 at the time of day of the drive). Easy (1-4): no traffic, clear or cloudy. Ordinary (5-8): 8-14 cars, clear, drizzle, cloudy. Hard (9-12): rain with 18 cars, clear with 28, fog with 14, cloudy with 24. |
| check | Record check: statistics of the whole record set and a page every 200 samples. |
| train | The student driver trainer: 8 epochs, batch 16, learning rate 3e-4, 2 drives kept aside for checking, skills curriculum. |
| keep_student | Saves `student_ts.pt` and `student.json` to dataset 81, *Robotaxi student*. |
| exam | The student drives an unseen route (seed 101) for 4 minutes. |

Views: the teacher's drives live, the record pages, the loss, validation, steering error and light accuracy charts, pictures of the student's guesses on the checking drives, and the exam.

### 4 · Test the student driver

The test ground. The latest student from dataset 81 drives seed 201 at 10:00 in clear weather with 14 cars and 26 parked. Every setting can be changed live:

| Node | What it does |
|---|---|
| student_in | Dataset 81, latest version (`student_ts.pt`, `student.json`) |
| drive | The robotaxi with `driver = student`, camera pages every 30 s, lidar points in the view |
| main | 3D scene `scenes/testground.scene.json`; its sky and weather follow the drive's `env` stream |
| settings | **Settings dialog**: weather, hour, cars driving, parked cars. It changes a running drive live, or starts a new one |
| map | City map |
| v_cams | All ten cameras as the student sees them |
| v_pv | **The student's perception page**: the lidar grid with its path and the teacher's, the light it reads, the stop line and the obstacle it sees, its commands next to the teacher's |
| v_speed, v_steer, v_score | Speed (student vs teacher target), steering difference, and the scorecard: km driven, car hits, red lights run, kerb touches |

## Training the student

**Samples.** Each sample holds the ten camera JPEGs, the lidar grid, the radar returns, the car's motion, the navigation and the GPS route (inputs). It also holds the teacher's commands, the light, the stop line, the obstacle, the lane offset and the heading error (labels), and flags for a hit, a kerb touch or a recovery after a push. Samples are not recorded for 3 s after a reset, or while waiting more than 6 s for an obstacle.

**Record set of run 1923** (12 drives, 22.8 km):

| | |
|---|---|
| Samples | 17,966 in 98 shards (10 drives train: 14,761; 2 check: 3,202) |
| Standing still | 36 % of samples |
| Next turn | straight 64 %, left 19 %, right 11 %, arrive 6 % |
| Light for its lane | red 57 %, green 31 %, yellow 4 %, none 8 % |
| Pushes off its line | 20-41 per drive, about 400 in all |
| Samples with a car hit / on a kerb | 3 / 4 (left out of training) |

**Weights.** Standing-still samples count x0.3 and recoveries x2; samples with a hit are left out.

**Skills curriculum.** The order a driving instructor would teach. Each epoch is one lesson: the samples that fit it are drawn four times as often. The hard drives join from the traffic-light lesson on.

![The skills curriculum](pictures/curriculum.png)

While it trains, the trainer streams the loss every 5 s and a quick validation every 2 minutes, then runs a full validation each epoch and keeps the best epoch. Every 45 s it also sends a picture of the student's guesses next to the teacher's.

## Results so far

**First student (run 1916, before the curriculum).** It trained well on paper: steering error 1.0°, target speed error 1.4 km/h, the light read right 87-90 % of the time, checking loss 0.385. On the road it did not hold up. It drove a sensible minute in the exam, then flipped at a crossing. On the test ground it did not keep its lane, did not avoid obstacles, ignored the GPS route and hit other cars. The causes were:

- no recoveries in the data;
- copying its own steering (the steering angle and yaw rate were inputs);
- no lane labels;
- no route input.

All four are fixed in the current round.

![Training curves of the first student](pictures/first-student-curves.png)
![The first student's guesses on unseen drives](pictures/student-samples.jpg)

**Current round (run 1923, 13 December 2026).** The 12 drives are recorded and the skills curriculum is training on the RTX 3070. The exam and test-ground results will be added here.

## Blocks, assets and datasets

| Block | Version | Role |
|---|---|---|
| `ws-motional-ioniq-5-robotaxi` (*Robotaxi · IONIQ 5 class, simplified*) | v66 | The car, its 33 parts, the city, traffic, weather, the teacher and student drivers, the cameras and the recorder |
| `ws-robotaxi-student-driver-trainer` | v12 | Reads the shards, trains the network (PyTorch, CUDA), exports TorchScript |
| `ws-robotaxi-record-check` | v1 | Statistics and pages of a record set |
| `ws-robotaxi-test-ground-settings` | v1 | The test ground's settings dialog (a view that controls a running drive) |
| `ws-city-map-click-to-go` | | The city map view |
| Part blocks | v1 | GNSS/IMU, battery, 2 drive units, brakes, steering, 3 lidars, 11 radars, 13 cameras |

| Asset | What it is |
|---|---|
| `assets/motional_ioniq5*` | The robotaxi model from the marketplace (MJCF, meshes); its badge texture replaced by the EsaSim badge. The file names are the marketplace item's own |
| `assets/procedural_city_5_*.glb`, `assets/new_york_city_*.glb` | The city pieces from the marketplace |
| `scenes/city.scene.json` | The 3D scene of *Drive the city* (`look.js` sky, sun, lamps and hour; `weather.js` rain, fog, wet roads) |
| `scenes/testground.scene.json`, `scenes/env.js` | The test ground's scene; `env.js` makes the sky and weather follow the drive's `env` stream |
| `scenes/logo.js`, `esasim_badge.png` | Puts the EsaSim badge on the car's flanks in both 3D scenes |

| Dataset | What it holds |
|---|---|
| 81 · Robotaxi student | The latest trained student (`student_ts.pt`, `student.json`), one version per training run |

## What you need

- An EsaSim worker with an **NVIDIA GPU**: OpenGL 3.3 for the cameras, CUDA for training. It was developed on an RTX 3070 (8 GB) worker with 2 slots, running two drives at a time.
- **Disk space**: about 1.6 GB for a training run's records (12 drives of 90-165 MB of camera pictures each), plus 2.6 GB for CUDA PyTorch the first time.
- Python packages, installed by the worker the first time: `torch`, `mujoco>=3.3,<4`, `numpy`, `matplotlib`, `trimesh`, `open3d`, `pillow`, `scipy`, `moderngl`.

## How to run it

1. Under **Compute**, check that the GPU worker is available.
2. **Drive the city:** open flow 2, press **Run** and watch the **View** page. Click the map to send the robotaxi somewhere, and use the 3D view's buttons for the weather, the camera and the tests.
3. **Train:** run flow 3 on the GPU worker with up to 480 minutes. Recording takes about 45 minutes and training about 2 hours, then the exam drive. The student goes to dataset 81.
4. **Test:** run flow 4. Open **Settings** on the View page to change the weather, the hour and the traffic while the student drives, and watch its perception page and scorecard.
5. The files a run made are under **Results** and stay on the worker until you save or download them.

## Known issues and next steps

**Known issues**

- **The View page of a training run can stay on "Queued".** The page first asks for all of the run's live data. The recording drives send camera pages often, and with that backlog the server answers with an error. Training runs anyway; this platform fix is pending. The drives will also send fewer camera pages.
- **A low barrier near (-115, -240) blocks the teacher.** The teacher's obstacle map misses it, so it waits until it is reset. Those waits are kept out of the training data.
- **The first student flipped its car** at (222, 133) on the exam route; this is not yet investigated.
- **Give way at crossings has few examples** (392 samples), too few to teach precedence well.

**Next steps**

1. Test the curriculum student on the test ground (seeds 201-203, all weathers).
2. **DAgger:** the student drives while the teacher's corrections are recorded, so it learns from its own mistakes.
3. Drives built round unsignalled crossings, to teach giving way.
4. **Reinforcement learning** with penalties for kerbs, car hits and red lights.

## Data and licences

- This is an independent, simplified simulation **modeled on Motional's robotaxi use case**. It is not affiliated with, sponsored or endorsed by Motional, Hyundai, or the makers of the sensors it models. Product names are used only to describe the specifications the models follow, and remain the trademarks of their owners. The car carries the EsaSim logo, not Motional's.
- The robotaxi model, Procedural City 5 and New York City come from the EsaSim marketplace; see their marketplace pages for licences and credits.
- The student's camera encoder starts from torchvision's ResNet-18 ImageNet weights (BSD-3-Clause).
- All driving data is synthetic and made by the flows of this project.

<!-- esasim: files of the project -->

---

An [EsaSim](https://esacode.com/) project of the workspace Gianluca De Novi's workspace (Autonomous vehicles).

### Blueprints in this repository

- [2 · Drive the city](blueprints/2-drive-the-city.json) · 7 blocks · version 10
- [3 · Train the student driver](blueprints/3-train-the-student-driver.json) · 26 blocks · version 5
- [4 · Test the student driver](blueprints/4-test-the-student-driver.json) · 16 blocks · version 1

### Workspace blocks it uses

- [Robotaxi · IONIQ 5 class (simplified)](blocks/ws-motional-ioniq-5-robotaxi) · version 66
- [City map · click to go](blocks/ws-city-map-click-to-go) · version 4
- [Robotaxi record check](blocks/ws-robotaxi-record-check) · version 1
- [Robotaxi student driver trainer](blocks/ws-robotaxi-student-driver-trainer) · version 12
- [Robotaxi test ground settings](blocks/ws-robotaxi-test-ground-settings) · version 1

### Assets

The files the project's views draw with (3D models, textures, sounds), in [assets/](assets/); the large ones are files of the release `esasim-files`:

- [LICENSE_224596058](assets/LICENSE_224596058) · 1.2 KB
- [LICENSE_437391185](assets/LICENSE_437391185) · 1.2 KB
- [LICENSE_439646052](assets/LICENSE_439646052) · 1.2 KB
- [LICENSE_501325669](assets/LICENSE_501325669) · 1.2 KB
- [LICENSE_581303388](assets/LICENSE_581303388) · 1.2 KB
- [LICENSE_787685573](assets/LICENSE_787685573) · 1.2 KB
- [LICENSE_885498901](assets/LICENSE_885498901) · 1.2 KB
- [LICENSE_938280821](assets/LICENSE_938280821) · 1.2 KB
- [README_224596058.md](assets/README_224596058.md) · 3.6 KB
- [README_439646052.md](assets/README_439646052.md) · 3.5 KB
- [README_501325669.md](assets/README_501325669.md) · 3.7 KB
- [README_787685573.md](assets/README_787685573.md) · 4.8 KB
- [README_938280821.md](assets/README_938280821.md) · 3.6 KB
- [battery-hyundai-e-gmp-77-4-kwh.component_787685573.json](assets/battery-hyundai-e-gmp-77-4-kwh.component_787685573.json) · 2.6 KB
- [bmw_x7.lab_439646052.json](assets/bmw_x7.lab_439646052.json) · 951 B
- [bmw_x7_439646052.preview.glb](assets/bmw_x7_439646052.preview.glb) · 13 MB
- [bmw_x7_439646052.profile.json](assets/bmw_x7_439646052.profile.json) · 2.4 KB
- [bmw_x7_439646052.xml](assets/bmw_x7_439646052.xml) · 22 KB
- [bmw_x7__Emblema_texture_439646052.png](assets/bmw_x7__Emblema_texture_439646052.png) · 55 KB
- [bmw_x7__badges_439646052.png](assets/bmw_x7__badges_439646052.png) · 6.9 KB
- [bmw_x7__baked_Back_lights_439646052.png](assets/bmw_x7__baked_Back_lights_439646052.png) · 131 KB
- [bmw_x7__baked_Back_seat_439646052.png](assets/bmw_x7__baked_Back_seat_439646052.png) · 451 KB
- [bmw_x7__baked_Potolok_439646052.png](assets/bmw_x7__baked_Potolok_439646052.png) · 447 KB
- [bmw_x7__baked_Tire_439646052.png](assets/bmw_x7__baked_Tire_439646052.png) · 315 KB
- [bmw_x7__baked_Torpeda_mtl_439646052.png](assets/bmw_x7__baked_Torpeda_mtl_439646052.png) · 474 KB
- [bmw_x7__baked_dveri_439646052.png](assets/bmw_x7__baked_dveri_439646052.png) · 465 KB
- [bmw_x7__baked_front_seats_439646052.png](assets/bmw_x7__baked_front_seats_439646052.png) · 520 KB
- [bmw_x7__baked_steering_wheel_tonel_mtl_439646052.png](assets/bmw_x7__baked_steering_wheel_tonel_mtl_439646052.png) · 539 KB
- [bmw_x7__chassis__Back_lights_emissive_439646052.obj](assets/bmw_x7__chassis__Back_lights_emissive_439646052.obj) · 99 KB
- [bmw_x7__chassis__Chome_R_439646052.obj](assets/bmw_x7__chassis__Chome_R_439646052.obj) · 304 KB
- [bmw_x7__chassis__Chrome_S_439646052.obj](assets/bmw_x7__chassis__Chrome_S_439646052.obj) · 786 KB
- [bmw_x7__chassis__Emblema_texture_439646052.obj](assets/bmw_x7__chassis__Emblema_texture_439646052.obj) · 28 KB
- [bmw_x7__chassis__Front_Lights_emissive_439646052.obj](assets/bmw_x7__chassis__Front_Lights_emissive_439646052.obj) · 9.2 KB
- [bmw_x7__chassis__Front_lights_glass_439646052.obj](assets/bmw_x7__chassis__Front_lights_glass_439646052.obj) · 63 KB
- [bmw_x7__chassis__Front_lights_mat_black_439646052.obj](assets/bmw_x7__chassis__Front_lights_mat_black_439646052.obj) · 181 KB
- [bmw_x7__chassis__Front_lights_mat_blue_439646052.obj](assets/bmw_x7__chassis__Front_lights_mat_blue_439646052.obj) · 82 KB
- [bmw_x7__chassis__Kuzov_1_439646052.obj](assets/bmw_x7__chassis__Kuzov_1_439646052.obj) · 1.3 MB
- [bmw_x7__chassis__Kuzov_black_439646052.obj](assets/bmw_x7__chassis__Kuzov_black_439646052.obj) · 213 KB
- [bmw_x7__chassis__MEtal_R_439646052.obj](assets/bmw_x7__chassis__MEtal_R_439646052.obj) · 65 KB
- [bmw_x7__chassis__Mirror_439646052.obj](assets/bmw_x7__chassis__Mirror_439646052.obj) · 2.8 KB
- [bmw_x7__chassis__Mirror_lights_mat_439646052.obj](assets/bmw_x7__chassis__Mirror_lights_mat_439646052.obj) · 4.6 KB
- [bmw_x7__chassis__Nomera_439646052.obj](assets/bmw_x7__chassis__Nomera_439646052.obj) · 4.0 KB
- [bmw_x7__chassis__Panarama_glass_439646052.obj](assets/bmw_x7__chassis__Panarama_glass_439646052.obj) · 23 KB
- [bmw_x7__chassis__Windows_glass_439646052.obj](assets/bmw_x7__chassis__Windows_glass_439646052.obj) · 84 KB
- [bmw_x7__chassis__badges_439646052.obj](assets/bmw_x7__chassis__badges_439646052.obj) · 152 KB
- [bmw_x7__chassis__baked_Back_lights_439646052.obj](assets/bmw_x7__chassis__baked_Back_lights_439646052.obj) · 25 KB
- [bmw_x7__chassis__baked_Back_seat_439646052.obj](assets/bmw_x7__chassis__baked_Back_seat_439646052.obj) · 124 KB
- [bmw_x7__chassis__baked_Potolok_439646052.obj](assets/bmw_x7__chassis__baked_Potolok_439646052.obj) · 369 KB
- [bmw_x7__chassis__baked_Torpeda_mtl_439646052.obj](assets/bmw_x7__chassis__baked_Torpeda_mtl_439646052.obj) · 148 KB
- [bmw_x7__chassis__baked_dveri_439646052.obj](assets/bmw_x7__chassis__baked_dveri_439646052.obj) · 677 KB
- [bmw_x7__chassis__baked_front_seats_439646052.obj](assets/bmw_x7__chassis__baked_front_seats_439646052.obj) · 404 KB
- [bmw_x7__chassis__baked_steering_wheel_tonel_mtl_439646052.obj](assets/bmw_x7__chassis__baked_steering_wheel_tonel_mtl_439646052.obj) · 185 KB
- [bmw_x7__chassis__carpaint_439646052.obj](assets/bmw_x7__chassis__carpaint_439646052.obj) · 1.9 MB
- [bmw_x7__chassis__chassis_439646052.obj](assets/bmw_x7__chassis__chassis_439646052.obj) · 429 KB
- [bmw_x7__chassis__light_439646052.obj](assets/bmw_x7__chassis__light_439646052.obj) · 8.7 KB
- [bmw_x7__chassis__light_glass_439646052.obj](assets/bmw_x7__chassis__light_glass_439646052.obj) · 20 KB
- [bmw_x7__chassis__red_emiss_439646052.obj](assets/bmw_x7__chassis__red_emiss_439646052.obj) · 23 KB
- [bmw_x7__knuckle_fl__Koleso_support_439646052.obj](assets/bmw_x7__knuckle_fl__Koleso_support_439646052.obj) · 68 KB
- [bmw_x7__knuckle_fr__Koleso_support_439646052.obj](assets/bmw_x7__knuckle_fr__Koleso_support_439646052.obj) · 69 KB
- [bmw_x7__knuckle_rl__Koleso_support_439646052.obj](assets/bmw_x7__knuckle_rl__Koleso_support_439646052.obj) · 66 KB
- and 397 more

Keys pasted in blocks (secret settings) are not saved here, nor are the team and the results of runs.
