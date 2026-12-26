"""Builds dist/tux-weather_<version>_windows_setup.exe. Run it on Windows, with requirements.txt and Inno Setup 6 installed."""
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOP = HERE.parent.parent
BUILD = TOP / "build/windows"
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(TOP))
from PyQt6.QtCore import QBuffer, QIODevice

import tux_weather

VERSION_INFO = """VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable("040904B0", [
      StringStruct("CompanyName", "Shawn M. Clarady"),
      StringStruct("FileDescription", "Tux Weather"),
      StringStruct("FileVersion", "{version}"),
      StringStruct("LegalCopyright", "Copyright (C) 2026 Shawn M. Clarady. GPL-3.0."),
      StringStruct("OriginalFilename", "Tux Weather.exe"),
      StringStruct("ProductName", "Tux Weather"),
      StringStruct("ProductVersion", "{version}")])]),
    VarFileInfo([VarStruct("Translation", [1033, 1200])])])
"""


def write_icon(path, sizes=(16, 20, 24, 32, 40, 48, 64, 128, 256)):
    """An .ico file is a short table followed by the pictures, which may be PNGs."""
    pictures = []
    for size in sizes:
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        if not tux_weather.app_icon(size).save(buffer, "PNG"):
            sys.exit("could not draw the %d icon" % size)
        pictures.append(bytes(buffer.data()))
    table, at = struct.pack("<HHH", 0, 1, len(sizes)), 6 + 16 * len(sizes)
    for size, picture in zip(sizes, pictures):
        table += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(picture), at)
        at += len(picture)
    path.write_bytes(table + b"".join(pictures))


def main():
    app = tux_weather.QApplication([])
    version = tux_weather.VERSION
    shutil.rmtree(BUILD, ignore_errors=True)
    BUILD.mkdir(parents=True)
    icon, info = BUILD / "tux-weather.ico", BUILD / "version.txt"
    write_icon(icon)
    numbers = tuple(([int(n) for n in version.split(".")] + [0] * 4)[:4])
    info.write_text(VERSION_INFO.format(numbers=numbers, version=version), encoding="utf-8")
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--onedir", "--noupx",
                    "--name", "Tux Weather", "--icon", str(icon), "--version-file", str(info),
                    "--distpath", str(BUILD / "app"), "--workpath", str(BUILD / "work"), "--specpath", str(BUILD),
                    "--add-data", str(TOP / "docs" / tux_weather.GUIDE) + os.pathsep + ".",
                    str(TOP / "tux_weather.py")], check=True)
    compiler = shutil.which("ISCC") or Path(os.environ["ProgramFiles(x86)"]) / "Inno Setup 6/ISCC.exe"
    subprocess.run([str(compiler), "/Qp", "/DVersion=" + version, str(HERE / "setup.iss")], check=True)
    del app


if __name__ == "__main__":
    main()
