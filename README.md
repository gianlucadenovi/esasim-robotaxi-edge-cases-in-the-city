<!-- esasim: cover -->
![Robotaxi edge cases in the city](assets/cover.jpg)
<!-- /esasim: cover -->

<div align="center">

# Robotaxi edge cases in the city

**A simplified robotaxi system modeled on Motional's robotaxi use case. An IONIQ 5-class car with 29 sensors and real drive units drives a city with traffic, traffic lights, parked cars, any hour and any weather. A rule-based teacher drives and records; a student network learns to drive from the car's own sensors only, lesson by lesson, and is tested on a test ground where you change the world live.**

![type](https://img.shields.io/badge/type-Autonomous%20vehicles-blue) ![language](https://img.shields.io/badge/language-Python%20%C2%B7%20PyTorch-3776AB) ![runs on](https://img.shields.io/badge/runs%20on-GPU%20worker%20%28CUDA%20%2B%20OpenGL%29-6f42c1) ![status](https://img.shields.io/badge/student-DAgger%20round%202%20%C2%B7%20comfort-orange) [![made with](https://img.shields.io/badge/made%20with-EsaSim-0b7285)](https://esacode.com/)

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

The project has four working flows:

| Flow | What it does | What you see |
|---|---|---|
| **2 · Drive the city** | The robotaxi drives rides one after another through the city, live, with the rule-based teacher at the wheel. Click the map to send it somewhere. | 3D view of the car in the city, city map, speed, power, body motion and events. |
| **3 · Train the student driver** | Twelve teacher drives record what the sensors read and what the teacher does. A network learns to drive from them with a skills curriculum. An exam drive tests it on an unseen route. | The teacher drives live, record pages, loss and validation charts, the student's guesses on unseen drives, the exam. |
| **4 · Test the student driver** | The test ground: the trained student drives the city from its own sensors. Change the weather, the hour and the traffic live from a settings dialog. | 3D view, all ten cameras, the student's perception page, its scorecard (car hits, red lights, kerbs, steering difference from the teacher). |
| **5 · Teach the student from its mistakes (DAgger)** | The student drives while the teacher watches and takes the wheel when it strays or does not brake. The teacher's corrections, recorded at the student's own states, join twelve teacher drives, and the student trains on from where it was. Then an exam. | The drives live, record pages, the training charts, the student's guesses, the exam. |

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

**The teacher** (`driver = teacher`) is rule-based and knows the map, the lights and the other cars. It follows the route lane by lane and stops at red and yellow lights. It waits behind blocked lanes, goes round obstacles when the other lane is free, and backs up when it is too close. After 45 s stuck it is placed back on the route. While recording it is **pushed off its line on purpose** every 5-11 s (a steering offset of 0.05-0.14 rad for 0.5-1.4 s, or a late brake), so the student also sees how to recover. The labels stay the teacher's own commands. Since drive block v71 it also **drives for the passenger's comfort**: it plans its stops at 1.5 m/s², slows for curves earlier and speeds up at most 1.5 m/s² (see *Passenger comfort layer* under the results).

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

The test ground. The latest student from dataset 81 (now version 4, from run 1950; version 3 is the round 1 student) drives seed 201, with the comfort layer on, at 10:00 in clear weather with 14 cars and 26 parked. Every setting can be changed live:

| Node | What it does |
|---|---|
| student_in | Dataset 81, latest version (`student_ts.pt`, `student.json`) |
| drive | The robotaxi with `driver = student`, camera pages every 30 s, lidar points in the view |
| main | 3D scene `scenes/testground.scene.json`; its sky and weather follow the drive's `env` stream |
| settings | **Settings dialog**: weather, hour, cars driving, parked cars. It changes a running drive live, or starts a new one |
| map | City map |
| v_cams | All ten cameras as the student sees them |
| v_pv | **The student's perception page**: the lidar grid with its path and the teacher's, the light it reads, the stop line and the obstacle it sees, its commands next to the teacher's |
| v_speed, v_steer | Speed (student vs teacher target) and the steering difference from the teacher |
| v_comfort | **Passenger comfort**: the acceleration along the car (braking below 0) and across it, the strongest of each second; ordinary driving stays within ±2 m/s² |
| v_score | The scorecard: car hits, red lights run, kerb touches, seconds of hard braking (over 2 m/s²) and speed surges |

### 5 · Teach the student from its mistakes (DAgger)

The first student copied the teacher well on the teacher's own drives, but on the road it drifted into states the teacher never shows: off its lane, too close to the car ahead. DAgger fixes this: **the student drives, and the teacher labels what it would do in the student's place.**

| Node | What it does |
|---|---|
| student_in | Dataset 81, latest version: the student to improve |
| rec1-rec12 | The same twelve teacher drives as flow 3 (a sample every 0.3 s) |
| dag1-dag8 | Eight **student drives with the teacher watching** (seeds 31-38, 8 min, a sample every 0.2 s): clear, cloudy, drizzle, rain, fog; 0 to 24 cars. Every sample stores the teacher's commands at the student's state. The teacher **takes the wheel for 3 s** when the car is more than 1.5 m off its lane, its heading is more than 25° off on a straight (not inside a turn), or it does not brake (something less than 20 m ahead, the teacher brakes, the student does not). Each drive ends with the student's scorecard: takeovers per km, takeovers for braking, red lights, kerbs, car hits, share of time the teacher drove |
| check | Record check of all 20 drives |
| train | Trains **on from the previous student** (its weights are loaded first): 6 epochs, learning rate 1e-4, the skills curriculum; the moments the student was off its line count double |
| keep_student | A new version of dataset 81 |
| exam | Seed 101, 4 minutes, the teacher counting its takeovers |

The DAgger settings are on the drive block: `takeover` (on/off), `takeover_lat_m`, `takeover_head_deg`, `takeover_s`.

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

**Where it stands (14 December 2026).** The student drives the city from its own sensors, finishes its rides and mostly keeps its lane. With the comfort layer its braking is gentle (no braking over 3 m/s² and no hard jerks in the last exam). Its weak points are braking in time behind other cars, especially in rain and fog, steering that does not yet carry over well to drives it has not seen, and sideways comfort in turns. The best student so far is the round 1 DAgger student (dataset 81, version 3); round 2 drives more gently but is not yet safer.


**First student (run 1916, before the curriculum).** It trained well on paper: steering error 1.0°, target speed error 1.4 km/h, the light read right 87-90 % of the time, checking loss 0.385. On the road it did not hold up. It drove a sensible minute in the exam, then flipped at a crossing. On the test ground it did not keep its lane, did not avoid obstacles, ignored the GPS route and hit other cars. The causes were:

- no recoveries in the data;
- copying its own steering (the steering angle and yaw rate were inputs);
- no lane labels;
- no route input.

All four are fixed in the current round.

![Training curves of the first student](pictures/first-student-curves.png)
![The first student's guesses on unseen drives](pictures/student-samples.jpg)

**Curriculum student (run 1923, 13 December 2026).** 12 teacher drives, 17,966 samples, 22.8 km, 8 epochs with the skills curriculum. The best epoch (8) had a checking loss of 0.371, a steering error of 1.12°, a target-speed error of 1.56 km/h and read the light right 89.8 % of the time. In the exam (seed 101) it finished its 867 m ride with no car hits and one red light. On the test ground (seed 201) it drove sensibly at first, then took some curves too fast, drifted into the wrong lane and ran into the back of a car on a straight.

**DAgger round (run 1930, 13 December 2026).** Eight student drives with the teacher watching measured where the curriculum student fails:

![The DAgger round: takeovers per km before training, and the checking loss per epoch](pictures/dagger-round.png)

| | |
|---|---|
| Distance | 12.6 km in 8 drives |
| Teacher takeovers | 53, **4.2 per km** (0.7 per km in clear weather with 10 cars, 7.8 in fog) |
| ...for not braking behind something | 31 (58 %), with the car ahead 4-14 m away at 4-43 km/h |
| Red lights run | 14 (7 of them creeping over the same line) |
| Car hits | 9, all in fog and heavy traffic |

The record set grew to 36,965 samples (38.8 km), with 6,801 samples of the student coming back to its line. Training went on from the curriculum student (all 152 weight tensors carried over) for 6 epochs:

| Epoch | Lesson | Checking loss | Steering error | Target-speed error | Light read right |
|---|---|---|---|---|---|
| 1 | obstacles | 0.530 | 1.91° | 2.50 km/h | 93.6 % |
| 2 | lane | 0.528 | 1.89° | 2.29 km/h | 93.1 % |
| 3 | route | 0.509 | 1.95° | 2.18 km/h | 94.8 % |
| 4 | lights | 0.467 | 1.79° | 2.13 km/h | 93.8 % |
| 5 | give way | 0.440 | 1.62° | 1.83 km/h | 93.9 % |
| 6 (kept) | all driving | **0.429** | **1.60°** | **1.74 km/h** | 93.9 % |

The checking drives now include the student's own messy drives in fog and heavy traffic, so these errors are not directly comparable with run 1923's.

**Exam** (seed 101, clear, 14 cars, the same route as before):

| | Curriculum student | After DAgger |
|---|---|---|
| Ride | 867 m, finished | 857 m, finished |
| Teacher takeovers | not measured | 1 (1.5 m off its lane), 1.2 per km |
| ...for braking | not measured | 0 |
| Red lights run | 1 | 0 |
| Kerb touches / car hits | - / 0 | 0 / 0 |
| Steering difference from the teacher | 1.69° | 1.77° |

**Test ground, ride comfort (run 1948, seed 201, clear, 14 cars).** The student kept its lane and drove well, but a passenger would feel it. Its accelerations were worked out from the car's speed and heading every 0.1 s (8.7 minutes, 2.0 km):

| | Student | Teacher (2.4-min sample) | Target for a passenger |
|---|---|---|---|
| Speed in turns, typical / fast end | 15 / 19 km/h | 15 / 17 km/h | |
| Lateral acceleration, 95 % of the time under / peak | 1.5 / 2.5 m/s² | 1.6 / 2.5 m/s² | up to about 2 m/s² in town; passengers accept up to about 4 m/s² in a predictable turn |
| Hardest braking | 3.4 m/s² | 6.4 m/s² (one emergency stop) | about 1-1.5 m/s² for ordinary stops |
| Time braking harder than 2 m/s² | 13 s | about 2 s | none outside emergencies |
| Jerk above 2 m/s³ | 13 s | 7.5 s | about 1 m/s³ |
| Speed-up then brake within 3 s | 3 a minute | 1.6 a minute | |

The turns are within comfort; the **braking is too hard and the speed pulses**. The student copies the teacher, which was written to drive correctly, not gently.

**Passenger comfort layer (drive block v71-v72).** Every drive now has comfort limits, set on the drive block (`comfort`, `comfort_accel_mps2`, `comfort_decel_mps2`, `comfort_jerk_mps3`):

| | |
|---|---|
| Acceleration | at most 1.5 m/s², changing at most 1.5 m/s³ |
| Ordinary braking | eased in (3 m/s³) up to 2 m/s²; beyond that (an emergency, a late stop) applied fast and never capped |
| The teacher | plans its stops at 1.5 m/s², slows for curves at 1.6 m/s² sideways and brakes for them at 1.2 m/s², stops for a yellow light only if 2.5 m/s² is enough |
| Whoever drives | the same limits smooth the student's commands too, like a drive-by-wire's rate limits; it uses no knowledge of the world |
| Measured | acceleration along and across the car, jerk, seconds of hard braking, speed surges: in `report.json`, the scorecard, the `score` stream and `drive.csv`; the test ground has a chart of them |

The heading takeover also no longer fires inside a turn (where the route bends more than about 11° within 18 m). A check on seed 201 with the same student: hardest braking 2.6 m/s² instead of 3.4, braking over 2 m/s² 4.4 s in 5 minutes instead of 13 s in 8.7, jerk over 2 m/s³ 0.6 s instead of 13 s, sideways at most 1.8 m/s².

**DAgger round 2 (run 1950, 14 December 2026), with the comfort layer.** The gentle teacher's 12 drives: acceleration at most 1.3 m/s²; ordinary braking within 2 m/s²; 0-5 s of harder braking per 8-minute drive, all emergency stops for something seen late (up to 9.8 m/s²); sideways 2.4-3.3 m/s² at the peak, over 2 m/s² for 0.6-2.7 s a drive. The student's 8 drives with the teacher watching:

| | Round 1 (run 1930) | Round 2 (run 1950) |
|---|---|---|
| Distance | 12.6 km | 12.4 km |
| Teacher takeovers | 53, 4.2 per km | 33, 2.7 per km |
| ...for not braking behind something | 31 | 16 |
| Red lights run | 14 | 8 |
| Car hits | 9 | 11 (5 in rain, 3 in drive 8) |

![DAgger round 2: takeovers per km in each student drive, and the steering error per epoch](pictures/dagger-round2.png)

Training went on from the round 1 student for 6 epochs. The worker stopped answering once during epoch 4, so training started again from the beginning:

| Epoch | Lesson | Checking loss | Steering error | Target-speed error | Light read right |
|---|---|---|---|---|---|
| before | | 0.83 | 4.35° | 4.03 km/h | 93.9 % |
| 1 | obstacles | 0.762 | 4.52° | 2.75 km/h | 93.7 % |
| 2 | lane | 0.802 | 4.38° | 3.35 km/h | 93.9 % |
| 3 | route | 0.768 | 4.29° | 2.93 km/h | 94.1 % |
| 4 | lights | 0.691 | 4.13° | 2.33 km/h | 94.2 % |
| 5 | give way | 0.687 | 4.01° | 2.25 km/h | 94.0 % |
| 6 (kept) | all driving | **0.680** | **4.00°** | **2.22 km/h** | 94.1 % |

The pedals are learnt much better than before (accelerator error 0.019, a third of round 1's), but the steering error on the checking drives hardly moves. One of the three checking drives (student drive 7) is spoilt: after its first ride the new route started about 40 m away from the car, so the teacher drove it through the city and its steering labels for the rest of the drive are wrong (a mean steering difference of 9.5°, against 1.4-2.6° in the other drives). That drive is a large part of the flat steering error.

**Exam** (seed 101, clear, 14 cars):

| | Round 1 student | Round 2 student |
|---|---|---|
| Ride | 857 m, finished | 866 m, finished |
| Teacher takeovers | 1 (off its lane) | 1 (did not brake: a 5 kN bump at 11 km/h) |
| Red lights run / car hits | 0 / 0 | 1 / 1 |
| Steering difference from the teacher | 1.77° | 1.94° |
| Hardest braking / braking over 2 m/s² | not measured | 2.8 m/s² / 3.0 s |
| Jerk over 2 m/s³ | not measured | 0 s |
| Sideways, peak / time over 2 m/s² | not measured | 4.5 m/s² / 3.6 s |

The braking is now gentle, but this student is not yet better than round 1's: it is version 4 of dataset 81. Version 3 is the round 1 student.

## Blocks, assets and datasets

| Block | Version | Role |
|---|---|---|
| `ws-motional-ioniq-5-robotaxi` (*Robotaxi · IONIQ 5 class, simplified*) | v72 | The car, its 33 parts, the city, traffic, weather, the teacher and student drivers, the cameras and the recorder |
| `ws-robotaxi-student-driver-trainer` | v14 | Reads the shards, trains the network (PyTorch, CUDA), exports TorchScript; can start from a previous student (`init`) |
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
| 81 · Robotaxi student | The latest trained student (`student_ts.pt`, `student.json`), one version per training run: v2 the curriculum student (run 1923), v3 after DAgger (run 1930), v4 after DAgger round 2 with comfort (run 1950) |

## What you need

- An EsaSim worker with an **NVIDIA GPU**: OpenGL 3.3 for the cameras, CUDA for training. It was developed on an RTX 3070 (8 GB) worker with 2 slots, running two drives at a time.
- **Disk space**: about 1.6 GB for a training run's records (12 drives of 90-165 MB of camera pictures each), plus 2.6 GB for CUDA PyTorch the first time.
- Python packages, installed by the worker the first time: `torch`, `mujoco>=3.3,<4`, `numpy`, `matplotlib`, `trimesh`, `open3d`, `pillow`, `scipy`, `moderngl`.

## How to run it

1. Under **Compute**, check that the GPU worker is available.
2. **Drive the city:** open flow 2, press **Run** and watch the **View** page. Click the map to send the robotaxi somewhere, and use the 3D view's buttons for the weather, the camera and the tests.
3. **Train:** run flow 3 on the GPU worker with up to 480 minutes. Recording takes about 45 minutes and training about 2 hours (longer if the PC is busy with other work), then the exam drive. The student goes to dataset 81.
4. **Improve:** run flow 5 (DAgger) with up to 480 minutes. The student drives with the teacher watching, then trains on from where it was; the improved student is a new version of dataset 81.
5. **Test:** run flow 4. Open **Settings** on the View page to change the weather, the hour and the traffic while the student drives, and watch its perception page, the passenger-comfort chart and the scorecard. The comfort limits can be changed on the drive node (`comfort`, `comfort_accel_mps2`, `comfort_decel_mps2`, `comfort_jerk_mps3`).
6. The files a run made are under **Results** and stay on the worker until you save or download them.

## Known issues and next steps

**Known issues**

- **The View page of a training run can stay on "Queued".** The page first asks for all of the run's live data, and with a large backlog the server answered with an error. The drives now send a camera page every 10 s of drive time when they are not shown live; the platform fix is pending.
- **The training charts stay empty until training starts.** In flow 5 the drives come first (about 1.5 hours); only the drives' view fills during that time.
- **Low barriers on the street at y ≈ -242** (for example at (71.5, -244.2) and (-125, -242)) block the teacher. Its obstacle map misses them, so it waits 45 s until it is reset. Those waits are kept out of the training data.
- **A new ride can start its route far from the car.** In run 1950 (student drive 7) the route of the second ride began about 40 m away; the teacher then drove through the city to it, and that drive's labels are wrong from there on.
- **Sideways comfort in turns is not limited yet**: the teacher peaks at 2.4-3.3 m/s², the students up to 4.5-5 m/s².
- **Training slows down when the PC is busy**: on the RTX 3070, epochs took from 19 to 145 minutes in run 1930 and 20 to 50 in run 1950, with nothing else of EsaSim on the machine; in run 1950 the worker also stopped answering for 3 minutes and the training started again.
- **The first student flipped its car** at (222, 133) on the exam route; this is not yet investigated.
- **Give way at crossings has few examples** (777 samples in run 1930), too few to teach precedence well.

**Next steps**

1. **Steering that carries to new drives**: score steering separately on teacher and student drives, give steering more weight in training, augment the camera pictures (brightness, small shifts); retrain on the drives already recorded.
2. **Fix the new-ride route** that can start far from the car, and leave spoilt drives out of training and checking.
3. **Sideways comfort**: a limit on the teacher's lateral acceleration in turns (about 2 m/s²).
4. Test the students in rain, fog and heavy traffic; the teacher's obstacle map to see low barriers; drives built round unsignalled crossings, to teach giving way.
5. **Reinforcement learning** with penalties for kerbs, car hits, red lights and discomfort.

## Data and licences

- This is an independent, simplified simulation **modeled on Motional's robotaxi use case**. It is not affiliated with, sponsored or endorsed by Motional, Hyundai, or the makers of the sensors it models. Product names are used only to describe the specifications the models follow, and remain the trademarks of their owners. The car carries the EsaSim logo, not Motional's.
- The robotaxi model, Procedural City 5 and New York City come from the EsaSim marketplace; see their marketplace pages for licences and credits.
- The student's camera encoder starts from torchvision's ResNet-18 ImageNet weights (BSD-3-Clause).
- All driving data is synthetic and made by the flows of this project.

<!-- esasim: files of the project -->

---

An [EsaSim](https://esacode.com/) project of the workspace Gianluca De Novi's workspace (Autonomous vehicles).

### Blueprints in this repository

- [2 · Drive the city](blueprints/2-drive-the-city.json) · 7 blocks · version 11
- [3 · Train the student driver](blueprints/3-train-the-student-driver.json) · 26 blocks · version 6
- [4 · Test the student driver](blueprints/4-test-the-student-driver.json) · 17 blocks · version 6
- [5 · Teach the student from its mistakes (DAgger)](blueprints/5-teach-the-student-from-its-mistakes-dagger.json) · 35 blocks · version 3
- [6 · Parking lot school](blueprints/6-parking-lot-school.json) · 8 blocks · version 4
- [tmp · lane and speed audit](blueprints/tmp-lane-and-speed-audit.json) · 5 blocks · version 1
- [tmp · new record check](blueprints/tmp-new-record-check.json) · 7 blocks · version 1

### Workspace blocks it uses

- [Robotaxi · IONIQ 5 class (simplified)](blocks/ws-motional-ioniq-5-robotaxi) · version 99
- [City map · click to go](blocks/ws-city-map-click-to-go) · version 4
- [Robotaxi record check](blocks/ws-robotaxi-record-check) · version 2
- [Robotaxi student driver trainer](blocks/ws-robotaxi-student-driver-trainer) · version 18
- [Robotaxi test ground settings](blocks/ws-robotaxi-test-ground-settings) · version 2
- [Robotaxi · parking lot school](blocks/ws-robotaxi-parking-lot-school) · version 10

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
- [blog-robotaxi-cameras-rain.jpg](assets/blog-robotaxi-cameras-rain.jpg) · 70 KB
- [blog-robotaxi-comfort.png](assets/blog-robotaxi-comfort.png) · 83 KB
- [blog-robotaxi-network.png](assets/blog-robotaxi-network.png) · 224 KB
- [blog-robotaxi-night-street.jpg](assets/blog-robotaxi-night-street.jpg) · 69 KB
- [blog-robotaxi-rain-street.jpg](assets/blog-robotaxi-rain-street.jpg) · 121 KB
- [blog-robotaxi-robotaxi-cover.jpg](assets/blog-robotaxi-robotaxi-cover.jpg) · 234 KB
- [blog-robotaxi-robotaxi-esasim-badge.png](assets/blog-robotaxi-robotaxi-esasim-badge.png) · 320 KB
- [blog-robotaxi-rounds.png](assets/blog-robotaxi-rounds.png) · 49 KB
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
- and 428 more

Keys pasted in blocks (secret settings) are not saved here, nor are the team and the results of runs.
