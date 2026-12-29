# Tux Weather

A colorful 7-day weather forecast that sits on your Linux or Windows desktop. The sky changes with the weather and the time of day, rain and snow fall, and you can drag it to any screen. It also shows the phase of the moon and, in the United States, severe weather warnings.

![Tux Weather showing seven days of made-up weather](docs/assets/day.png)

![Tux Weather on a clear night](docs/assets/night.png)

![Tux Weather with a made-up winter storm warning](docs/assets/warning.png)

## Install on Linux

1. Download `tux-weather_1.2.1_all.deb` from the [newest release](https://github.com/sclarady/tux-weather/releases/latest).
2. Double-click it and choose Install, or run this in the folder that holds it:

   ```sh
   sudo apt install ./tux-weather_1.2.1_all.deb
   ```

3. Open **Tux Weather** from the applications menu, click **Choose your town**, and type your town or ZIP code.

It is made for Debian-based systems that have PyQt6, such as Ubuntu and Kubuntu. It has been tested on Ubuntu 26.04 with the KDE Plasma desktop.

## Install on Windows

1. Download the file ending in `_windows_setup.exe` from the [newest release](https://github.com/sclarady/tux-weather/releases/latest).
2. Double-click it. Windows may say "Windows protected your PC", because the file is not signed by a paid certificate. If you downloaded it from the page above, click **More info**, then **Run anyway**.
3. Leave **Open Tux Weather** checked at the end, click **Choose your town**, and type your town or ZIP code.

It does not need an administrator password. It is made for 64-bit Windows 11, and Windows 10 version 1809 or later. It has been tested automatically on Windows Server 2025, but not yet on a Windows 10 or 11 PC.

## Use

The [user guide](docs/tux-weather-guide.pdf) explains everything with pictures. It also comes with the program: click the gear and choose **User guide**.

- **Move it:** drag it anywhere, on any screen. It remembers its place, and shrinks to fit a narrow screen.
- **See more about a day:** click its tile. It goes back to today after half a minute.
- **Change it:** click the gear, or right-click, for the town, Fahrenheit or Celsius, size, moving scenery, and starting when you log in.
- **Read a warning:** a red bar appears when there is a severe weather warning or watch for your town. Click it for the full text.
- **Hide it:** click the gear and choose **Hide until I point at its icon**. An icon appears in the panel or taskbar. Point at it and the forecast comes out on top of your windows for 6 seconds, or longer while you are clicking in it. Choose another time under **Stay visible for**. A new weather warning also brings it out once.
- **See which version you have:** click the gear and choose **About Tux Weather**.
- **Close it:** right-click it and choose Close Tux Weather.

The forecast is refreshed every half hour. When you are offline it keeps showing the last one. Settings are saved in `~/.config/tux-weather`, or `%APPDATA%\tux-weather` on Windows.

### Good to know

- Severe weather warnings cover the United States and its territories only. They are checked every five minutes, so do not rely on this widget alone in dangerous weather.
- Pointing at the icon works on KDE Plasma 6. After installing or updating, log out and back in once so that KDE loads the icon. On other desktops you may have to click the icon instead. Opening Tux Weather again from the applications menu always brings it out.
- On Windows, a new icon starts out behind the small **^** arrow at the right end of the taskbar. Drag it from there onto the taskbar, so that you can point at it.

## What it sends

- To [Open-Meteo](https://open-meteo.com/), which supplies the weather: what you type in the town search, and your town's position rounded to about a kilometer. There is no account.
- To the [US National Weather Service](https://www.weather.gov/), every five minutes, for towns in the United States only: the same rounded position. To turn this off, click the gear and clear **Severe weather warnings**.
- To GitHub, at most once a day: a question about the newest version number. If there is a newer one, a small message appears. On Linux, click **Update now** and it downloads the new version, checks it, asks for your password and installs it. Nothing is installed until you click it. On Windows, **Download** opens the page with the new installer. To check right away, or to turn this off, click the gear and choose **New versions**.

## Build from source

Run `./build.sh` to make the .deb in `dist/`. On Windows, install Python and [Inno Setup 6](https://jrsoftware.org/isinfo.php), then make the installer with:

```bat
python -m pip install -r packaging/windows/requirements.txt
python packaging/windows/build.py
```

The user guide is made from `docs/guide`. For a new version, run `docs/guide/make.sh` first, which needs Chromium.

To run the tests:

```sh
python3 -m unittest discover -s tests
```

## Remove

On Linux:

```sh
sudo apt remove tux-weather
```

On Windows, open **Settings > Apps > Installed apps**, find Tux Weather, and choose Uninstall.

## Support

If this app helped you, you can [buy me a coffee on Ko-fi](https://ko-fi.com/sclarady).

## License

Copyright (C) 2026 Shawn M. Clarady. GPL-3.0; see [LICENSE](LICENSE). No warranty. Weather data by [Open-Meteo.com](https://open-meteo.com/). Warnings by the US National Weather Service. The moon is worked out on your computer.
