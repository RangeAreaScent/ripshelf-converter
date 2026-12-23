# RipShelf Converter

A lightweight, free Mac app for the music you ripped from your own CDs: **convert ALAC / FLAC to MP3 or AAC**, **fix ID3 tags**, and **add album art**, so even an old MP3 player shows everything properly.

![RipShelf Converter showing an album's tracks, tags and cover](docs/screenshot.png)

## What it does

**Convert**
- ALAC, FLAC, WAV and OGG to **MP3** (LAME `-V0`, `-V2` or 320 kbps CBR) or **AAC-LC 256 kbps `.m4a`** (Apple's encoder, built into macOS)
- Your originals are never changed, and existing files are never overwritten
- MP3 files are never re-encoded, and AAC files are never re-encoded to AAC
- Every output is checked: length must match the source, and it is lowered just enough if it would clip
- 88.2 kHz and higher sources are resampled to 44.1 kHz; CD-quality files are not resampled
- Title, artist, album, album artist, year, track, disc, genre and cover are copied over

**Tag and organise**
- Edit tags for one track or many (MP3, M4A, FLAC, OGG)
- MP3 tags are written as ID3v2.3 / UTF-16, which older players read best
- Repair garbled Korean (CP949) and Japanese (Shift-JIS) tags
- Fill tags from filenames, rename files from tags, number tracks
- Originals are backed up to a hidden `.backup` folder before saving (on by default)

**Album art and album info**
- Drop in an image, or search online
- Match a whole folder tree of albums at once, review each one, then apply
- Covers are saved to MP3 and M4A as baseline JPEG, 500 px at most

Nothing is written to your files until you press **Save**. The interface is in English or Korean.

## Requirements

- macOS (developed and tested on macOS 27)
- Python 3.9 or newer (tested with 3.11)
- [Homebrew](https://brew.sh) packages `ffmpeg` and `lame`

## Install

```bash
brew install ffmpeg lame
```

```bash
git clone https://github.com/RangeAreaScent/ripshelf-converter.git
```

```bash
cd ripshelf-converter && bash setup.command
```

It creates a local Python environment and builds **RipShelf Converter.app** in the same folder. Double-click the app, or drag it to the Dock. Keep the app inside the folder.

## Use

1. **Choose folder…** (or drag a folder from Finder onto the window)
2. Check tags and covers. Albums that need work are marked in the sidebar
3. **Match albums online…** or edit by hand, then **Save**
4. **Convert…**, pick MP3 or AAC, and **Start**

## Privacy and security

- The app runs on your Mac. There is no account and no telemetry.
- Only when you use an online search, the artist and album text is sent to Apple's iTunes Search API and Deezer, and cover images are downloaded from their servers.
- The window talks to a small server on `127.0.0.1`. It requires a random key created at each start, so web pages and other user accounts cannot use it.

## Good to know

- **It does not rip CDs.** Rip with a tool such as XLD or Apple Music, then use this app.
- **Not yet verified on a physical player.** The output settings follow the published specs of the Sony NWZ-A728. Try a few songs on your device before converting a whole library.
- Audio settings follow encoder documentation, community consensus and measurements; no blind listening tests were done.
- **Album art belongs to its owners.** Apple's [Search API terms](https://performance-partners.apple.com/search-api) allow its artwork only to promote store content, and Deezer has its own terms. Whether to use downloaded covers is your decision; you can always drop in your own images.
- Keep a copy of anything you cannot replace. The software comes without warranty.

## For developers

```bash
.venv/bin/python -m unittest discover tests
```

`run.command` starts the app without the `.app` bundle, and `.venv/bin/python app.py --browser` opens it in a web browser. Design notes and the reasons behind the audio settings are in [DESIGN.md](DESIGN.md) (Korean).

## License

[GPL-3.0-or-later](LICENSE). Free to use, change and share; shared changes must stay open source.

Uses [mutagen](https://github.com/quodlibet/mutagen) (GPL-2.0-or-later), [pywebview](https://github.com/r0x0r/pywebview) (BSD-3-Clause), [PyObjC](https://github.com/ronaldoussoren/pyobjc) (MIT) and [certifi](https://github.com/certifi/python-certifi) (MPL-2.0). `ffmpeg` and `lame` are installed separately and are not included.

Sony, Walkman, Apple, iTunes and Deezer are trademarks of their owners. This project is not affiliated with any of them.

---

## 한국어 안내

직접 리핑한 CD 음악을 정리하는 가벼운 무료 맥 앱입니다. **ALAC·FLAC을 MP3나 AAC로 변환**하고, **ID3 태그를 고치고(깨진 한글 복구 포함)**, **앨범 커버를 넣어** 오래된 MP3 플레이어에서도 잘 보이게 해 줍니다. 화면은 설정에서 한국어로 바꿀 수 있습니다.

설치: `brew install ffmpeg lame` → 이 폴더에서 `bash setup.command` → `RipShelf Converter.app` 실행.

CD 리핑 기능은 없고, 실제 플레이어에서의 재생은 아직 확인하지 않았으니 몇 곡으로 먼저 시험해 주세요.
