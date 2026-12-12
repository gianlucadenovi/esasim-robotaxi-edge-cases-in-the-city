<!-- esasim: cover -->
![Robotaxi edge cases in the city](assets/cover.svg)
<!-- /esasim: cover -->

<div align="center">

<!-- Banner: upload a picture named banner.png under Data › Readme pictures; it shows here. -->

# Robotaxi edge cases in the city

**Motional's IONIQ 5 robotaxi, with its 29 sensors and real drive units, driving a route through a city with traffic, pedestrians and traffic lights, at every hour and in every weather: synthetic data, a vision system trained on it, and a map of where it fails.**

![type](https://img.shields.io/badge/type-Autonomous%20vehicles-blue) ![language](https://img.shields.io/badge/language-Python-3776AB) ![runs on](https://img.shields.io/badge/runs%20on-CPU-6f42c1) [![made with](https://img.shields.io/badge/made%20with-EsaSim-0b7285)](https://esacode.com/)

<!-- More badges: ![licence](https://img.shields.io/badge/licence-MIT-green) — label, value and colour, written in the address. -->

</div>

## Flows

- **2 · Drive the city**: The robotaxi drives a route through the city with its 29 sensors in the loop: traffic, pedestrians, traffic lights, any hour and weather.
- **Maintenance · Probe the city**: Scratch: the city pieces' triangles and lidar ray speed.

## What you need

- A computer with the EsaSim worker (Project > Compute).
- Python packages, installed by the worker the first time: `torch`, `mujoco>=3.3,<4`, `numpy`, `matplotlib`, `trimesh`, `open3d`, `pillow`, `scipy`.

## How to run it

1. Under **Compute**, check that a worker is available for this project.
2. Press **Run**, choose the worker, and follow the run on the flow's **View** page.
3. The files it made are under **Results**; they stay on the worker until you save or download them.

## What you get

- On the **View** page: *The robotaxi (marketplace: Motional IONIQ 5 robotaxi)* (2 · Drive the city), *The city (marketplace: Procedural City 5, New York City)* (2 · Drive the city), *Live* (2 · Drive the city), *The robotaxi in the city* (2 · Drive the city), *City map · click to send the robotaxi* (2 · Drive the city), *Drive* (2 · Drive the city), *City pieces* (Maintenance · Probe the city).

<!-- esasim: files of the project -->

---

An [EsaSim](https://esacode.com/) project of the workspace Gianluca De Novi's workspace (Autonomous vehicles).

### Blueprints in this repository

- [2 · Drive the city](blueprints/2-drive-the-city.json) · 7 blocks · version 4
- [Maintenance · Probe the city](blueprints/maintenance-probe-the-city.json) · 2 blocks · version 1

### Workspace blocks it uses

- [Motional IONIQ 5 robotaxi](blocks/ws-motional-ioniq-5-robotaxi) · version 14
- [City map · click to go](blocks/ws-city-map-click-to-go) · version 4
- [City probe (meshes and rays)](blocks/ws-city-probe-meshes-and-rays) · version 2

### Assets

The files the project's views draw with (3D models, textures, sounds), in [assets/](assets/); the large ones are files of the release `esasim-files`:

- [LICENSE_437391185](assets/LICENSE_437391185) · 1.2 KB
- [LICENSE_581303388](assets/LICENSE_581303388) · 1.2 KB
- [LICENSE_787685573](assets/LICENSE_787685573) · 1.2 KB
- [LICENSE_885498901](assets/LICENSE_885498901) · 1.2 KB
- [README_787685573.md](assets/README_787685573.md) · 4.8 KB
- [battery-hyundai-e-gmp-77-4-kwh.component_787685573.json](assets/battery-hyundai-e-gmp-77-4-kwh.component_787685573.json) · 2.6 KB
- [brakes-hyundai-ioniq-5-with-abs.component_787685573.json](assets/brakes-hyundai-ioniq-5-with-abs.component_787685573.json) · 2.7 KB
- [camera-automotive-8-mp-cam-bumper-left.component_787685573.json](assets/camera-automotive-8-mp-cam-bumper-left.component_787685573.json) · 1.8 KB
- [camera-automotive-8-mp-cam-bumper-right.component_787685573.json](assets/camera-automotive-8-mp-cam-bumper-right.component_787685573.json) · 1.9 KB
- [camera-automotive-8-mp-cam-fender-left.component_787685573.json](assets/camera-automotive-8-mp-cam-fender-left.component_787685573.json) · 1.8 KB
- [camera-automotive-8-mp-cam-fender-right.component_787685573.json](assets/camera-automotive-8-mp-cam-fender-right.component_787685573.json) · 1.9 KB
- [camera-automotive-8-mp-cam-front-mid.component_787685573.json](assets/camera-automotive-8-mp-cam-front-mid.component_787685573.json) · 1.8 KB
- [camera-automotive-8-mp-cam-front-narrow.component_787685573.json](assets/camera-automotive-8-mp-cam-front-narrow.component_787685573.json) · 1.8 KB
- [camera-automotive-8-mp-cam-front-wide.component_787685573.json](assets/camera-automotive-8-mp-cam-front-wide.component_787685573.json) · 1.8 KB
- [camera-automotive-8-mp-cam-left-front.component_787685573.json](assets/camera-automotive-8-mp-cam-left-front.component_787685573.json) · 1.8 KB
- [camera-automotive-8-mp-cam-left-rear.component_787685573.json](assets/camera-automotive-8-mp-cam-left-rear.component_787685573.json) · 1.8 KB
- [camera-automotive-8-mp-cam-rear-left.component_787685573.json](assets/camera-automotive-8-mp-cam-rear-left.component_787685573.json) · 1.8 KB
- [camera-automotive-8-mp-cam-rear-right.component_787685573.json](assets/camera-automotive-8-mp-cam-rear-right.component_787685573.json) · 1.8 KB
- [camera-automotive-8-mp-cam-right-front.component_787685573.json](assets/camera-automotive-8-mp-cam-right-front.component_787685573.json) · 1.8 KB
- [camera-automotive-8-mp-cam-right-rear.component_787685573.json](assets/camera-automotive-8-mp-cam-right-rear.component_787685573.json) · 1.8 KB
- [cmp_battery_hyundai_e_gmp_77_4_kwh_787685573.py](assets/cmp_battery_hyundai_e_gmp_77_4_kwh_787685573.py) · 4.4 KB
- [cmp_brakes_hyundai_ioniq_5_with_abs_787685573.py](assets/cmp_brakes_hyundai_ioniq_5_with_abs_787685573.py) · 5.7 KB
- [cmp_camera_automotive_8_mp__cam_bumper_left_787685573.py](assets/cmp_camera_automotive_8_mp__cam_bumper_left_787685573.py) · 3.9 KB
- [cmp_camera_automotive_8_mp__cam_bumper_right_787685573.py](assets/cmp_camera_automotive_8_mp__cam_bumper_right_787685573.py) · 3.9 KB
- [cmp_camera_automotive_8_mp__cam_fender_left_787685573.py](assets/cmp_camera_automotive_8_mp__cam_fender_left_787685573.py) · 3.9 KB
- [cmp_camera_automotive_8_mp__cam_fender_right_787685573.py](assets/cmp_camera_automotive_8_mp__cam_fender_right_787685573.py) · 3.9 KB
- [cmp_camera_automotive_8_mp__cam_front_mid_787685573.py](assets/cmp_camera_automotive_8_mp__cam_front_mid_787685573.py) · 3.9 KB
- [cmp_camera_automotive_8_mp__cam_front_narrow_787685573.py](assets/cmp_camera_automotive_8_mp__cam_front_narrow_787685573.py) · 3.9 KB
- [cmp_camera_automotive_8_mp__cam_front_wide_787685573.py](assets/cmp_camera_automotive_8_mp__cam_front_wide_787685573.py) · 3.9 KB
- [cmp_camera_automotive_8_mp__cam_left_front_787685573.py](assets/cmp_camera_automotive_8_mp__cam_left_front_787685573.py) · 3.9 KB
- [cmp_camera_automotive_8_mp__cam_left_rear_787685573.py](assets/cmp_camera_automotive_8_mp__cam_left_rear_787685573.py) · 3.9 KB
- [cmp_camera_automotive_8_mp__cam_rear_left_787685573.py](assets/cmp_camera_automotive_8_mp__cam_rear_left_787685573.py) · 3.9 KB
- [cmp_camera_automotive_8_mp__cam_rear_right_787685573.py](assets/cmp_camera_automotive_8_mp__cam_rear_right_787685573.py) · 3.9 KB
- [cmp_camera_automotive_8_mp__cam_right_front_787685573.py](assets/cmp_camera_automotive_8_mp__cam_right_front_787685573.py) · 3.9 KB
- [cmp_camera_automotive_8_mp__cam_right_rear_787685573.py](assets/cmp_camera_automotive_8_mp__cam_right_rear_787685573.py) · 3.9 KB
- [cmp_drive_unit_hyundai_e_gmp__drive_front_787685573.py](assets/cmp_drive_unit_hyundai_e_gmp__drive_front_787685573.py) · 7.6 KB
- [cmp_drive_unit_hyundai_e_gmp__drive_rear_787685573.py](assets/cmp_drive_unit_hyundai_e_gmp__drive_rear_787685573.py) · 7.6 KB
- [cmp_gnss_imu_aptiv_gvpm_787685573.py](assets/cmp_gnss_imu_aptiv_gvpm_787685573.py) · 5.7 KB
- [cmp_lidar_hesai_qt128__lidar_fender_left_787685573.py](assets/cmp_lidar_hesai_qt128__lidar_fender_left_787685573.py) · 6.0 KB
- [cmp_lidar_hesai_qt128__lidar_fender_right_787685573.py](assets/cmp_lidar_hesai_qt128__lidar_fender_right_787685573.py) · 6.0 KB
- [cmp_lidar_ouster_alpha_prime_vls_128_787685573.py](assets/cmp_lidar_ouster_alpha_prime_vls_128_787685573.py) · 6.0 KB
- [cmp_radar_aptiv_corner_radar_srr_class__radar_fender_left_787685573.py](assets/cmp_radar_aptiv_corner_radar_srr_class__radar_fender_left_787685573.py) · 6.7 KB
- [cmp_radar_aptiv_corner_radar_srr_class__radar_fender_right_787685573.py](assets/cmp_radar_aptiv_corner_radar_srr_class__radar_fender_right_787685573.py) · 6.7 KB
- [cmp_radar_aptiv_corner_radar_srr_class__radar_front_left_787685573.py](assets/cmp_radar_aptiv_corner_radar_srr_class__radar_front_left_787685573.py) · 6.7 KB
- [cmp_radar_aptiv_corner_radar_srr_class__radar_front_right_787685573.py](assets/cmp_radar_aptiv_corner_radar_srr_class__radar_front_right_787685573.py) · 6.7 KB
- [cmp_radar_aptiv_corner_radar_srr_class__radar_rear_787685573.py](assets/cmp_radar_aptiv_corner_radar_srr_class__radar_rear_787685573.py) · 6.7 KB
- [cmp_radar_aptiv_corner_radar_srr_class__radar_rear_left_787685573.py](assets/cmp_radar_aptiv_corner_radar_srr_class__radar_rear_left_787685573.py) · 6.7 KB
- [cmp_radar_aptiv_corner_radar_srr_class__radar_rear_right_787685573.py](assets/cmp_radar_aptiv_corner_radar_srr_class__radar_rear_right_787685573.py) · 6.7 KB
- [cmp_radar_aptiv_corner_radar_srr_class__radar_roof_left_787685573.py](assets/cmp_radar_aptiv_corner_radar_srr_class__radar_roof_left_787685573.py) · 6.7 KB
- [cmp_radar_aptiv_corner_radar_srr_class__radar_roof_rear_787685573.py](assets/cmp_radar_aptiv_corner_radar_srr_class__radar_roof_rear_787685573.py) · 6.7 KB
- [cmp_radar_aptiv_corner_radar_srr_class__radar_roof_right_787685573.py](assets/cmp_radar_aptiv_corner_radar_srr_class__radar_roof_right_787685573.py) · 6.7 KB
- [cmp_radar_aptiv_flr4_imaging_787685573.py](assets/cmp_radar_aptiv_flr4_imaging_787685573.py) · 6.7 KB
- [cmp_steering_hyundai_r_mdps_787685573.py](assets/cmp_steering_hyundai_r_mdps_787685573.py) · 4.9 KB
- [cover_787685573.webp](assets/cover_787685573.webp) · 36 KB
- [demo_787685573.json](assets/demo_787685573.json) · 175 KB
- [drive-unit-hyundai-e-gmp-drive-front.component_787685573.json](assets/drive-unit-hyundai-e-gmp-drive-front.component_787685573.json) · 4.2 KB
- [drive-unit-hyundai-e-gmp-drive-rear.component_787685573.json](assets/drive-unit-hyundai-e-gmp-drive-rear.component_787685573.json) · 4.2 KB
- [drive_787685573.csv](assets/drive_787685573.csv) · 185 KB
- [drive_787685573.png](assets/drive_787685573.png) · 85 KB
- [gnss-imu-aptiv-gvpm.component_787685573.json](assets/gnss-imu-aptiv-gvpm.component_787685573.json) · 3.1 KB
- and 121 more

Keys pasted in blocks (secret settings) are not saved here, nor are the team and the results of runs.
