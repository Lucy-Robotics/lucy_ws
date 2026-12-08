# Lucy on an Android phone

Run Lucy in emulation on a phone, inside an Ubuntu container in Termux. Tested on a Pixel 7.

You need a 64-bit ARM phone, Android 12 or later, and about 8 GB of free storage.

## 1. Prepare the phone

1. Install Termux from its [GitHub releases](https://github.com/termux/termux-app/releases) (`arm64-v8a` APK). The Play Store version is outdated.
2. Stop Android from killing Lucy's processes:
   - Android 14+: Settings > System > Developer options > **Disable child process restrictions**.
   - Android 12 and 13, from a computer: `adb shell "settings put global settings_enable_monitor_phantom_procs false"`.

## 2. Install Ubuntu (in Termux)

```sh
pkg update && pkg install -y proot-distro
termux-wake-lock
proot-distro install ubuntu:24.04
proot-distro login ubuntu
```

`termux-wake-lock` keeps Lucy running when the screen is off.

## 3. Install Lucy (in Ubuntu)

```sh
apt update && apt install -y git curl python3
curl -fsSL https://pixi.sh/install.sh | bash
exec bash
git clone https://github.com/Lucy-Robotics/lucy_ws.git
cd lucy_ws
python3 install.py --no-simulation --no-visualisation --no-firmware
```

Answer yes when it offers to install tmux. The first install takes 10 to 30 minutes.

## 4. Run

```sh
python3 Lucy.py
```

Choose **Launch** with **Emulator** and **Control Panel**, then open http://localhost:4004 in the phone's browser.

Next time, open Termux and run `proot-distro login ubuntu`, then `cd lucy_ws && python3 Lucy.py`.

From another device on the same network, open `http://<phone IP>:4004`. Anyone on that network can then control the robot.
