# Third-party software in the RipShelf Converter app

RipShelf Converter is GPL-3.0-or-later. The downloadable app also contains the software below.
The license texts are in this folder.

The source archives of FFmpeg, LAME, libcdio and libcdio-paranoia are attached, unmodified, to the same
GitHub release as the app. `packaging/build.sh` builds the app from them.
https://github.com/RangeAreaScent/ripshelf-converter/releases

| Component | Version | License | Source |
|---|---|---|---|
| FFmpeg (`ffmpeg`, `ffprobe`; built without GPL parts) | 8.1.2 | LGPL-2.1-or-later | https://ffmpeg.org/releases/ffmpeg-8.1.2.tar.xz |
| LAME (`lame`) | 3.100 | LGPL-2.0-or-later | https://sourceforge.net/projects/lame/files/lame/3.100/ |
| libcdio | 2.4.0 | GPL-3.0-or-later | https://github.com/libcdio/libcdio/releases |
| libcdio-paranoia (`cd-paranoia`) | 10.2+2.0.2 | GPL-3.0 | https://github.com/libcdio/libcdio-paranoia/releases |
| Python | 3.11 | PSF License | https://www.python.org/downloads/source/ |
| mutagen | 1.x | GPL-2.0-or-later | https://github.com/quodlibet/mutagen |
| certifi | | MPL-2.0 | https://github.com/certifi/python-certifi |
| pywebview | 6.2.1 | BSD-3-Clause | https://github.com/r0x0r/pywebview |
| PyObjC | | MIT | https://github.com/ronaldoussoren/pyobjc |
| Bottle, proxy_tools, typing_extensions | | MIT / PSF | https://pypi.org |
| PyInstaller bootloader | 6.22.3 | GPL-2.0 with an exception that allows distribution | https://github.com/pyinstaller/pyinstaller |

AAC encoding uses `afconvert`, which is part of macOS and is not included in the app.
