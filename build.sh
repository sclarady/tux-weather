#!/bin/sh
# Builds dist/tux-weather_<version>_all.deb. Needs dpkg-deb and python3-pyqt6.
set -eu
umask 022
cd -- "$(dirname -- "$0")"
version=$(sed -n 's/^VERSION = "\(.*\)"$/\1/p' tux_weather.py)
root=build/package
rm -rf build
mkdir -p "$root/DEBIAN" "$root/usr/bin" "$root/usr/lib/tux-weather" "$root/usr/share/applications" \
    "$root/usr/share/doc/tux-weather" dist
sed "s/@VERSION@/$version/" packaging/control > "$root/DEBIAN/control"
install -m 644 tux_weather.py about.py alerts.py art.py forecast.py moon.py panel.py update_now.py updates.py "$root/usr/lib/tux-weather/"
install -m 644 docs/tux-weather-guide.pdf "$root/usr/lib/tux-weather/"
applet="$root/usr/share/plasma/plasmoids/io.github.sclarady.tuxweather"       # the panel icon for KDE
mkdir -p "$applet/contents/ui"
sed "s/@VERSION@/$version/" packaging/plasmoid/metadata.json > "$applet/metadata.json"
install -m 644 packaging/plasmoid/contents/ui/main.qml "$applet/contents/ui/"
install -m 644 packaging/copyright "$root/usr/share/doc/tux-weather/copyright"
printf '#!/bin/sh\nexec /usr/bin/python3 -I /usr/lib/tux-weather/tux_weather.py "$@"\n' > "$root/usr/bin/tux-weather"
chmod 755 "$root/usr/bin/tux-weather"
cat > "$root/usr/share/applications/tux-weather.desktop" <<'END'
[Desktop Entry]
Type=Application
Name=Tux Weather
Comment=Colorful 7-day forecast on the desktop
Icon=tux-weather
Exec=tux-weather
Terminal=false
Categories=Utility;
Keywords=weather;forecast;temperature;widget;
END
python3 packaging/icons.py "$root/usr/share/icons/hicolor"
dpkg-deb --root-owner-group --build "$root" "dist/tux-weather_${version}_all.deb"
