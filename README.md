# RipShelf Converter

A lightweight, free Mac app for the music on your own CDs: **rip a CD to lossless ALAC**, **convert ALAC / FLAC to MP3 or AAC**, **fix ID3 tags**, and **add album art**, so even an old MP3 player shows everything properly.

![RipShelf Converter showing an album's tracks, tags and cover](docs/screenshot.png)

## What it does

**Rip CDs**
- Looks the disc up on [MusicBrainz](https://musicbrainz.org) and fills in album, artist and track names, which you can edit before ripping
- Finds a cover online; you decide whether to add it
- Saves lossless ALAC `.m4a` with tags and cover, into `~/Music/RipShelf/Artist/Album`, then opens that album
- A different disc with the same names goes to its own folder (`Unknown Album (2)`), so nothing is skipped by mistake
- Reads with [cd-paranoia](https://github.com/libcdio/libcdio-paranoia) error correction, or as a plain copy through macOS

**Convert**
- ALAC, FLAC, WAV and OGG to **MP3** (LAME `-V0`, `-V2`, `-V5`, or 320 / 192 / 128 kbps CBR) or **AAC-LC `.m4a`** at 256 / 192 / 128 kbps (Apple's encoder, built into macOS). The app remembers the format you picked
- Your originals are never changed, and existing files are never overwritten
- Subfolders are kept. A save folder you choose is remembered; in it, songs at the top of the opened folder go into a folder with that folder's name, so albums do not get mixed
- MP3 files are never re-encoded, and AAC files are never re-encoded to AAC. Converting other lossy files (AAC to MP3, OGG) shows a note first
- Sources that differ only in extension are all converted (`Song.mp3`, `Song (wav).mp3`)
- Every output is checked: length must match the source, and it is lowered just enough if it would clip
- 88.2 kHz and higher sources are resampled to 44.1 kHz; CD-quality files are not resampled
- Title, artist, album, album artist, year, track, disc, genre and cover are copied over

**Tag and organise**
- Edit tags for one track or many (MP3, M4A, FLAC, OGG)
- MP3 tags are written as ID3v2.3 / UTF-16, which older players read best
- Repair garbled Korean (CP949) and Japanese (Shift-JIS) tags
- Fill tags from filenames, rename files from tags, number tracks album by album
- Optionally copies originals to a hidden `.backup` folder before saving (off by default, turn it on in Settings)

**Everyday use**
- The last folder opens again when you start the app
- Find a track with the search box (⌘F); ⌘S saves, ⌘A selects everything shown
- In the table, Return and the arrow keys move between rows, and Shift-click selects a range
- **Revert** undoes the selected tracks, or everything if none of them changed
- Conversion shows progress, and **Show in Finder** opens the result

**Fix for old players** (Tools menu)
- Finds MP3 files whose tags are not ID3v2.3 (or still carry ID3v1), and MP3 or M4A covers that are PNG, progressive or larger than 500 px
- Rewrites only tags and covers, never the audio; applied when you press **Save**

**Album art and album info**
- Drop in an image, or search online
- Match a whole folder tree of albums at once, review each one, then apply
- Covers are saved to MP3 and M4A as baseline JPEG, 500 px at most

Nothing is written to your files until you press **Save**. The interface is in English or Korean.

## Download

For Apple Silicon Macs with macOS 13 or newer (tested only on macOS 27).

1. Download the `.dmg` from the [latest release](https://github.com/RangeAreaScent/ripshelf-converter/releases/latest)
2. Open it and drag **RipShelf Converter** to Applications

Everything the app needs is inside, so there is nothing else to install. The app is signed and notarized by Apple. CD ripping also needs a CD drive.

## Run from source

Use this on an Intel Mac, or if you want to change the code.

- Python 3.9 or newer (tested with 3.11)
- [Homebrew](https://brew.sh) packages `ffmpeg` and `lame`
- For CD ripping: a CD drive, and `libcdio-paranoia` for error correction

```bash
brew install ffmpeg lame libcdio-paranoia
```

```bash
git clone https://github.com/RangeAreaScent/ripshelf-converter.git
```

```bash
cd ripshelf-converter && bash setup.command
```

It creates a local Python environment and builds **RipShelf Converter.app** in the same folder. Double-click the app, or drag it to the Dock. Keep the app inside the folder.

## Use

1. To start from a CD, insert it and press **Rip CD…**. For files you already have, **Choose folder…** (or drag a folder from Finder onto the window)
2. Check tags and covers. Albums that need work are marked in the sidebar
3. **Match albums online…** or edit by hand, then **Save**
4. **Convert…**, pick MP3 or AAC, and **Start**

## Privacy and security

- The app runs on your Mac. There is no account and no telemetry.
- When you use an online search, the artist and album text is sent to Apple's iTunes Search API and Deezer, and cover images are downloaded from their servers.
- When you open **Rip CD…** with a disc in the drive, the disc's table of contents (track positions) is sent to MusicBrainz, identified by the app name and this project's address. If the disc is found, a cover search as above starts by itself.
- The window talks to a small server on `127.0.0.1`. It requires a random key created at each start, so web pages and other user accounts cannot use it.

## Good to know

- **CD ripping has not been tried on a real drive yet.** It was built and tested against simulated discs. If error correction fails on your drive, switch **Reading** to plain copy.
- **Rips are not verified** against AccurateRip or a second read, and the drive's read offset is not corrected. For scratched or irreplaceable discs, a dedicated ripper such as XLD can check the result.
- **Not yet verified on a physical player.** The output settings follow the published specs of the Sony NWZ-A728. Try a few songs on your device before converting a whole library.
- Audio settings follow encoder documentation, community consensus and measurements; no blind listening tests were done.
- **Album art belongs to its owners.** Apple's [Search API terms](https://performance-partners.apple.com/search-api) allow its artwork only to promote store content, and Deezer has its own terms. Whether to use downloaded covers is your decision; you can always drop in your own images.
- Keep a copy of anything you cannot replace. The software comes without warranty.

## For developers

```bash
.venv/bin/python -m unittest discover tests
```

`run.command` starts the app without the `.app` bundle, and `.venv/bin/python app.py --browser` opens it in a web browser. `packaging/build.sh` builds the self-contained app and the DMG: it compiles FFmpeg, LAME and cd-paranoia from source, and signs and notarizes if you give it a Developer ID identity (see the top of the script). Design notes and the reasons behind the audio settings are in [DESIGN.md](DESIGN.md) (Korean).

## License

[GPL-3.0-or-later](LICENSE). Free to use, change and share; shared changes must stay open source.

Uses [mutagen](https://github.com/quodlibet/mutagen) (GPL-2.0-or-later), [pywebview](https://github.com/r0x0r/pywebview) (BSD-3-Clause), [PyObjC](https://github.com/ronaldoussoren/pyobjc) (MIT) and [certifi](https://github.com/certifi/python-certifi) (MPL-2.0). The downloadable app also includes FFmpeg (LGPL), LAME (LGPL), libcdio-paranoia (GPL-3.0) and Python; see [packaging/THIRD_PARTY.md](packaging/THIRD_PARTY.md). When you run from source, `ffmpeg`, `lame` and `cd-paranoia` are installed separately.

Sony, Walkman, Apple, iTunes, Deezer and MusicBrainz are trademarks of their owners. This project is not affiliated with any of them.

---

## 한국어 안내

가지고 있는 CD의 음악을 정리하는 가벼운 무료 맥 앱입니다. **CD를 무손실 ALAC으로 리핑**하고(MusicBrainz에서 곡 정보를 가져옵니다), **ALAC·FLAC을 MP3나 AAC로 변환**하고, **ID3 태그를 고치고(깨진 한글 복구 포함)**, **앨범 커버를 넣어** 오래된 MP3 플레이어에서도 잘 보이게 해 줍니다. 이미 파일에 든 최신 형식의 태그와 큰 커버는 [도구] → [구형 플레이어 호환 정리]로 한 번에 맞출 수 있습니다. 화면은 설정에서 한국어로 바꿀 수 있습니다. 단축키는 ⌘F(곡 찾기), ⌘S(저장), ⌘A(모두 선택)이고, 표에서는 Return·화살표로 줄을 옮기고 Shift+클릭으로 범위를 선택합니다.

설치(Apple Silicon, macOS 13 이상): [릴리스](https://github.com/RangeAreaScent/ripshelf-converter/releases/latest)에서 `.dmg`를 받아 앱을 응용 프로그램 폴더로 끌어다 놓으면 끝입니다. 소스에서 실행하려면 `brew install ffmpeg lame libcdio-paranoia` → 이 폴더에서 `bash setup.command` → `RipShelf Converter.app` 실행.

CD 리핑은 실제 드라이브에서 아직 시험하지 않았고(가상 디스크로만 확인), 다른 리핑 결과와 비교하는 검증은 하지 않습니다. 실제 플레이어에서의 재생도 아직 확인하지 않았으니 몇 곡으로 먼저 시험해 주세요.
