# Tux Weather

A colorful 7-day weather forecast that sits on your Linux desktop. The sky changes with the weather and the time of day, rain and snow fall, and you can drag it to any screen.

![Tux Weather showing seven days of made-up weather](docs/assets/day.png)

![Tux Weather on a clear night](docs/assets/night.png)

## Install

1. Download `tux-weather_1.0.0_all.deb` from the [newest release](https://github.com/sclarady/tux-weather/releases/latest).
2. Double-click it and choose Install, or run this in the folder that holds it:

   ```sh
   sudo apt install ./tux-weather_1.0.0_all.deb
   ```

3. Open **Tux Weather** from the applications menu, click **Choose your town**, and type your town or ZIP code.

It is made for Debian-based systems that have PyQt6, such as Ubuntu and Kubuntu. It has been tested on Ubuntu 26.04 with the KDE Plasma desktop.

## Use

- **Move it:** drag it anywhere, on any screen. It remembers its place, and shrinks to fit a narrow screen.
- **See more about a day:** click its tile. It goes back to today after half a minute.
- **Change it:** click the gear, or right-click, for the town, Fahrenheit or Celsius, size, moving scenery, and starting when you log in.
- **Close it:** right-click it and choose Close Tux Weather.

The forecast is refreshed every half hour. When you are offline it keeps showing the last one. Settings are saved in `~/.config/tux-weather`.

## What it sends

- To [Open-Meteo](https://open-meteo.com/), which supplies the weather: what you type in the town search, and your town's position rounded to about a kilometer. There is no account.
- To GitHub, at most once a day: a question about the newest version number. If there is a newer one, a small message with a Download button appears. Nothing is installed by itself. To check right away, or to turn this off, click the gear and choose **New versions**.

## Build from source

Run `./build.sh` to make the .deb in `dist/`. To run the tests:

```sh
python3 -m unittest discover -s tests
```

## Remove

```sh
sudo apt remove tux-weather
```

## Support

If this app helped you, you can [buy me a coffee on Ko-fi](https://ko-fi.com/sclarady).

## License

Copyright (C) 2026 Shawn M. Clarady. GPL-3.0; see [LICENSE](LICENSE). No warranty. Weather data by [Open-Meteo.com](https://open-meteo.com/).
