# SPDX-License-Identifier: GPL-3.0-or-later
"""오디오 CD: 디스크 찾기, MusicBrainz 디스크 ID, 트랙 읽기. 태그·저장은 app.py가 맡는다. (근거: DESIGN.md)"""
import base64
import glob
import hashlib
import os
import plistlib
import re
import shutil
import subprocess
import wave

VOLUMES = "/Volumes"
SECTOR_FRAMES = 588     # CD 한 섹터 = 44.1 kHz 스테레오 588 샘플


def parse_toc(data):
    """macOS가 오디오 CD 볼륨에 넣어 주는 .TOC.plist → 목차. 블록 번호에는 150 프레임 프리갭이 이미 들어 있다.
    첫 세션만 쓴다 (CD-Extra의 데이터 세션은 디스크 ID에도 리핑에도 들어가지 않는다)."""
    session = plistlib.loads(data)["Sessions"][0]
    entries = sorted(session["Track Array"], key=lambda t: t["Point"])
    leadout = session["Leadout Block"]
    ends = [t["Start Block"] for t in entries[1:]] + [leadout]
    tracks = [{"no": t["Point"], "start": t["Start Block"], "sectors": end - t["Start Block"], "audio": not t.get("Data")}
              for t, end in zip(entries, ends)]
    return {"first": entries[0]["Point"], "last": entries[-1]["Point"], "leadout": leadout, "tracks": tracks}


def disc_id(toc):
    """MusicBrainz 디스크 ID (https://musicbrainz.org/doc/Disc_ID_Calculation)."""
    start = {t["no"]: t["start"] for t in toc["tracks"]}
    text = "%02X%02X%08X" % (toc["first"], toc["last"], toc["leadout"]) + "".join("%08X" % start.get(n, 0) for n in range(1, 100))
    return base64.b64encode(hashlib.sha1(text.encode()).digest()).decode().translate(str.maketrans("+/=", "._-"))


def toc_param(toc):
    """디스크 ID를 모를 때 MusicBrainz가 비슷한 목차를 찾는 데 쓰는 값."""
    return " ".join(str(v) for v in (toc["first"], toc["last"], toc["leadout"], *(t["start"] for t in toc["tracks"])))


def releases(data, did, n_tracks):
    """MusicBrainz discid 응답 → [{artist, album, year, country, disc, discs, tracks}]."""
    def credit(parts):
        return "".join(p["name"] + p.get("joinphrase", "") for p in parts or [])

    out = []
    for r in data.get("releases", []):
        media = r.get("media", [])
        m = (next((m for m in media if any(d["id"] == did for d in m.get("discs", []))), None)
             or next((m for m in media if m.get("track-count") == n_tracks), None))
        if not m:
            continue
        out.append({"artist": credit(r.get("artist-credit")), "album": r.get("title", ""), "year": (r.get("date") or "")[:4],
                    "country": r.get("country") or "", "disc": m.get("position", 1), "discs": len(media),
                    "tracks": [{"no": t["position"], "title": t["title"], "artist": credit(t.get("artist-credit"))}
                               for t in m.get("tracks", [])]})
    return out


def device_of(volume):
    p = subprocess.run(["diskutil", "info", "-plist", volume], capture_output=True, check=True)
    return plistlib.loads(p.stdout)["DeviceNode"]


def find_disc():
    for toc in sorted(glob.glob(os.path.join(VOLUMES, "*", ".TOC.plist"))):
        volume = os.path.dirname(toc)
        with open(toc, "rb") as f:
            found = parse_toc(f.read())
        return {**found, "volume": volume, "device": device_of(volume)}
    return None


def has_paranoia():
    return bool(shutil.which("cd-paranoia"))


def unmount(disc):      # cd-paranoia는 장치를 직접 읽으므로 Finder 마운트를 잠시 푼다
    if os.path.isdir(disc["volume"]):
        subprocess.run(["diskutil", "unmount", disc["volume"]], capture_output=True, check=True)


def mount(disc):
    subprocess.run(["diskutil", "mount", disc["device"]], capture_output=True)


def aiff_of(volume, no):
    """macOS가 보여 주는 '1 Audio Track.aiff' 같은 파일."""
    for name in os.listdir(volume):
        m = re.match(r"(\d+)\D.*\.aiff?$", name, re.I)
        if m and int(m.group(1)) == no:
            return os.path.join(volume, name)
    raise FileNotFoundError(f"track {no}: no AIFF file in {volume}")


def read_track(disc, track, wav, method, on_process=lambda p: None):
    """트랙 하나를 16비트 WAV로 읽는다. method: paranoia(오류 보정) / copy(macOS가 보여 주는 AIFF 복사).
    on_process: 중단할 수 있도록 실행 중인 프로세스를 넘겨준다."""
    if method == "paranoia":
        # -X: 제대로 못 읽은 부분이 있으면 조용히 넘기지 않고 실패시킨다
        # raw 장치(rdisk): libcdio macOS 드라이버가 쓰는 형태 (버퍼 캐시를 거치지 않는다)
        cmd = ["cd-paranoia", "-d", disc["device"].replace("/dev/disk", "/dev/rdisk"), "-X", "-q", str(track["no"]), wav]
    else:
        cmd = ["ffmpeg", "-v", "error", "-nostdin", "-i", aiff_of(disc["volume"], track["no"]), "-c:a", "pcm_s16le", wav]
    # libcdio는 경고를 stdout으로 내보낸다 → 두 출력을 함께 받아야 실패 이유가 남는다
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    on_process(p)
    err = p.communicate()[0]
    if p.returncode or not os.path.exists(wav):
        raise RuntimeError(f"{cmd[0]}: " + (err.decode(errors="replace").strip()[-300:] or f"exit {p.returncode}"))
    with wave.open(wav) as w:
        frames = w.getnframes()
    if abs(frames - track["sectors"] * SECTOR_FRAMES) > SECTOR_FRAMES:      # 잘린 결과를 저장하지 않는다
        raise RuntimeError(f"length mismatch: {frames} samples, the disc says {track['sectors'] * SECTOR_FRAMES}")
