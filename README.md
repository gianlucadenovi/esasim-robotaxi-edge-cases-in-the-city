<!-- esasim: cover -->
![Robotaxi edge cases in the city](assets/cover.jpg)
<!-- /esasim: cover -->

<div align="center">

<!-- Banner: upload a picture named banner.png under Data › Readme pictures; it shows here. -->

# Robotaxi edge cases in the city

**Motional's IONIQ 5 robotaxi, with its 29 sensors and real drive units, driving a route through a city with traffic, pedestrians and traffic lights, at every hour and in every weather: synthetic data, a vision system trained on it, and a map of where it fails.**

![type](https://img.shields.io/badge/type-Autonomous%20vehicles-blue) ![language](https://img.shields.io/badge/language-Python-3776AB) ![runs on](https://img.shields.io/badge/runs%20on-CPU-6f42c1) [![made with](https://img.shields.io/badge/made%20with-EsaSim-0b7285)](https://esacode.com/)

<!-- More badges: ![licence](https://img.shields.io/badge/licence-MIT-green) — label, value and colour, written in the address. -->

</div>

## Overview

_What the project does, for whom, and what it shows. A picture of a result helps: ![result](pictures/result.png)._

## Flows

- **2 · Drive the city**: The robotaxi drives a route through the city with its 29 sensors in the loop: traffic, pedestrians, traffic lights, any hour and weather.
- **Maintenance · Probe the city**: Scratch: the city pieces' triangles and lidar ray speed.

## What you need

- A computer with the EsaSim worker (Project > Compute).
- Python packages, installed by the worker the first time: `torch`, `mujoco>=3.3,<4`, `numpy`, `matplotlib`, `trimesh`, `open3d`, `pillow`, `scipy`.
- _Accounts to make, if any (where, and which setting they go to)._

## How to run it

1. Under **Compute**, check that a worker is available for this project.
2. Press **Run**, choose the worker, and follow the run on the flow's **View** page.
3. The files it made are under **Results**; they stay on the worker until you save or download them.

## What you get

- On the **View** page: *The robotaxi (marketplace: Motional IONIQ 5 robotaxi)* (2 · Drive the city), *The city (marketplace: Procedural City 5, New York City)* (2 · Drive the city), *Live* (2 · Drive the city), *The robotaxi in the city* (2 · Drive the city), *City map · click to send the robotaxi* (2 · Drive the city), *Drive* (2 · Drive the city), *City pieces* (Maintenance · Probe the city).
- _The results to look at first, and how to read them._

## Data and licences

- _Where the data comes from, its licence, and how to credit it._
- _The models used and their licences._

## Notes

_Limits, known issues, what to try next._

<!-- esasim: files of the project -->

---

An [EsaSim](https://esacode.com/) project of the workspace Gianluca De Novi's workspace (Autonomous vehicles).

### Blueprints in this repository

- [2 · Drive the city](blueprints/2-drive-the-city.json) · 7 blocks · version 9
- [3 · Train the student driver](blueprints/3-train-the-student-driver.json) · 26 blocks · version 5
- [4 · Test the student driver](blueprints/4-test-the-student-driver.json) · 16 blocks · version 1

### Workspace blocks it uses

- [Motional IONIQ 5 robotaxi](blocks/ws-motional-ioniq-5-robotaxi) · version 63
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
- and 395 more

Keys pasted in blocks (secret settings) are not saved here, nor are the team and the results of runs.
