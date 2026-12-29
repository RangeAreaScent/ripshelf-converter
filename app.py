#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""RipShelf Converter: 음악 변환·태그·커버 관리 앱 (로컬 웹 UI). 설계 근거는 DESIGN.md 참고."""
import base64
import json
import math
import os
import re
import secrets
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import uuid
import webbrowser
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import Request, urlopen

import certifi
import mutagen
from mutagen.flac import FLAC, Picture
from mutagen.id3 import APIC, ID3, ID3NoHeaderError, TALB, TCON, TIT2, TPE1, TPE2, TPOS, TRCK, TYER
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4, MP4Cover, MP4FreeForm

import disc
import match

os.environ["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "")
if getattr(sys, "frozen", False):      # 배포용 앱(packaging/build.sh)은 안에 담은 도구를 먼저 쓴다
    os.environ["PATH"] = os.path.join(sys._MEIPASS, "bin") + os.pathsep + os.environ["PATH"]

APP_NAME = "RipShelf Converter"
USER_AGENT = "RipShelfConverter"
MB_AGENT = "RipShelfConverter/1.0 ( https://github.com/RangeAreaScent/ripshelf-converter )"   # MusicBrainz는 연락처를 요구한다
RIP_DIR = "~/Music/RipShelf"
HOST, PORT = "127.0.0.1", int(os.environ.get("PORT", 8765))
HERE = os.path.dirname(os.path.abspath(__file__))
TOKEN = secrets.token_urlsafe(16)    # 실행할 때마다 새로 만드는 접속 열쇠. 이 앱이 연 화면만 API를 쓸 수 있다
AUDIO_EXT = {".mp3", ".m4a", ".flac", ".wav", ".ogg"}
FIELDS = ("title", "artist", "album", "albumartist", "year", "track", "disc", "genre")
ID3_FRAMES = {"title": TIT2, "artist": TPE1, "album": TALB, "albumartist": TPE2,
              "track": TRCK, "disc": TPOS, "genre": TCON}
EASY_KEYS = {"title": "title", "artist": "artist", "album": "album", "albumartist": "albumartist",
             "year": "date", "track": "tracknumber", "disc": "discnumber", "genre": "genre"}

# --- 변환 설정 (근거: DESIGN.md) ---
PRESETS = {"V0": ["-V0"], "V2": ["-V2"], "V5": ["-V5"],       # LAME → .mp3
           "CBR320": ["-b", "320"], "CBR192": ["-b", "192"], "CBR128": ["-b", "128"]}
AAC_PRESETS = {"AAC256": 256000, "AAC192": 192000, "AAC128": 128000}   # Apple AAC-LC 제한 VBR → .m4a (macOS 내장 afconvert)
AAC_RATES = {44100, 48000}  # 32 kHz에서는 256 kbps 설정이 거부됨(실측) → 44.1k로 리샘플
NATIVE_RATES = {32000, 44100, 48000}              # NWZ-A728 지원 샘플레이트. 그 외는 44.1k로 리샘플
RESAMPLE_AF = "aresample=44100:filter_size=128"   # swr 기본(32)보다 통과대역·alias 차단이 훨씬 좋음
CLIP_OK_DB = -0.05                                # 인코딩 후 디코딩 피크가 이 값 미만이면 통과
CLIP_TARGET_DB = -0.3                             # 재인코딩 시 목표 피크
COVER_MAX_PX = 500                                # 구형 플레이어용 커버 장변 상한

ROOTS = set()      # 스캔한 폴더(realpath). 이 밖의 파일은 읽기/쓰기 거부
COVERS = {}        # 준비된(베이스라인 JPEG) 커버 임시 저장소: id -> bytes
SSL_CTX = ssl.create_default_context(cafile=certifi.where())   # python.org 맥 파이썬엔 루트 인증서가 없어 certifi 사용


LANG = "en"        # 화면이 요청마다 X-Lang 헤더로 알려 준다 (설정 창에서 바꿈)


def tr(en, ko):
    return ko if LANG == "ko" else en


def inside(path, root=None):
    """스캔한 폴더 안인지. root를 주면 그 폴더 안이어야 한다 (상대 경로로 백업·출력 위치를 정하므로)."""
    rp = os.path.realpath(path)
    return any(rp == r or rp.startswith(r + os.sep) for r in ([root] if root else ROOTS))


# ============================================================ 태그 읽기
def _txt(frame):
    if frame is None:
        return ""
    vals = frame.genres if hasattr(frame, "genres") else frame.text
    return "; ".join(str(v) for v in vals)


def read_tags(path):
    t = {k: "" for k in FIELDS}
    if path.lower().endswith(".mp3"):
        try:
            tags = ID3(path)          # v2가 없으면 ID3v1을 자동으로 읽음
        except ID3NoHeaderError:
            return t
    else:
        f = mutagen.File(path, easy=True)
        if f is None or f.tags is None:
            return t
        if not isinstance(f.tags, ID3):          # WAV는 easy 모드가 없어 ID3 프레임이 그대로 온다
            for k, ek in EASY_KEYS.items():
                v = f.tags.get(ek)
                t[k] = "; ".join(v) if v else ""
            t["year"] = t["year"][:4]
            return t
        tags = f.tags
    for k, cls in ID3_FRAMES.items():
        t[k] = _txt(tags.get(cls.__name__))
    t["year"] = _txt(tags.get("TDRC") or tags.get("TYER"))[:4]
    return t


def cover_data(f):
    """mutagen 객체에서 커버 이미지 바이트. 없으면 None."""
    if f is None or f.tags is None:
        return None
    if isinstance(f.tags, ID3):                  # MP3, WAV
        pics = sorted(f.tags.getall("APIC"), key=lambda a: a.type != 3)   # 앞표지(3) 우선
        return pics[0].data if pics else None
    if isinstance(f, MP4):
        c = f.tags.get("covr")
        return bytes(c[0]) if c else None
    if isinstance(f, FLAC):
        return f.pictures[0].data if f.pictures else None
    pics = f.tags.get("metadata_block_picture")  # OGG
    return Picture(base64.b64decode(pics[0])).data if pics else None


def get_cover(path):
    return cover_data(mutagen.File(path))


def load(path, root):
    d = {"path": path, "rel": os.path.relpath(path, root), "tags": {k: "" for k in FIELDS},
         "format": "", "kbps": 0, "sr": 0, "bits": 0, "length": 0.0, "cover": False, "compat": [], "error": ""}
    try:
        f = mutagen.File(path)
        if f is None:
            raise ValueError(tr("Unsupported file", "지원하지 않는 파일"))
        i = f.info
        d["sr"] = getattr(i, "sample_rate", 0) or 0
        d["kbps"] = round((getattr(i, "bitrate", 0) or 0) / 1000)
        d["bits"] = getattr(i, "bits_per_sample", 0) or 0
        d["length"] = round(getattr(i, "length", 0) or 0, 1)
        ext = os.path.splitext(path)[1].lower()
        d["format"] = {".mp3": "MP3", ".flac": "FLAC", ".wav": "WAV", ".ogg": "OGG"}.get(ext, "")
        if isinstance(f, MP4):
            d["format"] = "ALAC" if str(getattr(i, "codec", "")).startswith("alac") else "AAC"
        d["tags"] = read_tags(path)
        d["cover"] = cover_data(f) is not None
        d["compat"] = compat_issues(path, f)
    except Exception as e:  # 깨진 파일 하나가 전체 스캔을 막지 않게
        d["error"] = str(e)
    return d


def scan(root):
    out = []
    for dp, dn, fn in os.walk(root):
        dn[:] = sorted(d for d in dn if not d.startswith("."))     # .backup 등 숨김 폴더 제외
        for n in sorted(fn):
            if not n.startswith(".") and os.path.splitext(n)[1].lower() in AUDIO_EXT:
                out.append(load(os.path.join(dp, n), root))
    return out


# ============================================================ 커버 처리
def jpeg_info(b):
    """(progressive 여부, 너비, 높이). JPEG이 아니면 None."""
    if b[:2] != b"\xff\xd8":
        return None
    i = 2
    while i + 9 < len(b):
        if b[i] != 0xFF:
            i += 1
            continue
        m = b[i + 1]
        if m == 0xFF:
            i += 1
        elif m in (0xD8, 0x01) or 0xD0 <= m <= 0xD7:
            i += 2
        elif m in (0xC0, 0xC1, 0xC2):          # SOF0/1 = 베이스라인, SOF2 = 프로그레시브
            return m == 0xC2, int.from_bytes(b[i + 7:i + 9], "big"), int.from_bytes(b[i + 5:i + 7], "big")
        else:
            i += 2 + int.from_bytes(b[i + 2:i + 4], "big")
    return None


def cover_ok(data):
    """구형 플레이어용 규격(베이스라인 JPEG, 장변 ≤ 500px)인지."""
    j = jpeg_info(data)
    return bool(j) and not j[0] and max(j[1], j[2]) <= COVER_MAX_PX


def compat_issues(path, f):
    """MP3·M4A에서 구형 플레이어가 못 읽을 수 있는 것. 'tags': ID3v2.3이 아니거나 ID3v1이 남음, 'cover': 규격 밖의 커버."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in (".mp3", ".m4a"):
        return []
    issues = []
    if ext == ".mp3" and isinstance(f.tags, ID3):      # 확장자만 .mp3인 다른 형식은 건너뛴다
        with open(path, "rb") as fh:
            fh.seek(max(0, os.path.getsize(path) - 128))
            v1 = fh.read(3) == b"TAG"
        if v1 or f.tags.version[:2] != (2, 3) or any(getattr(x, "encoding", 0) in (2, 3) for x in f.tags.values()):
            issues.append("tags")
    data = cover_data(f)
    if data and not cover_ok(data):
        issues.append("cover")
    return issues


def prepare_cover(data):
    """구형 플레이어용(베이스라인 JPEG, 장변 ≤ 500px)으로 만든다. 이미 조건에 맞으면 재압축하지 않는다."""
    if cover_ok(data):
        return data
    vf = (f"scale='min({COVER_MAX_PX},iw)':'min({COVER_MAX_PX},ih)'"
          ":force_original_aspect_ratio=decrease:force_divisible_by=2")
    p = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-protocol_whitelist", "pipe", "-i", "pipe:0", "-vf", vf, "-frames:v", "1",
                        "-q:v", "2", "-pix_fmt", "yuvj420p", "-c:v", "mjpeg", "-f", "image2pipe", "pipe:1"],
                       input=data, capture_output=True)
    if p.returncode or not p.stdout:
        raise RuntimeError(tr("Image conversion failed: ", "이미지 변환 실패: ") + p.stderr.decode(errors="replace")[:200])
    return p.stdout


def store_cover(data):
    cid = uuid.uuid4().hex[:12]
    COVERS[cid] = prepare_cover(data)
    while len(COVERS) > 600:                    # 일괄 적용은 앨범마다 하나씩 쌓인다(≤500px라 작음). 오래된 것부터 버림
        COVERS.pop(next(iter(COVERS)))
    return cid


# ============================================================ 태그 쓰기
def sidecar(path):
    return os.path.join(os.path.dirname(path), "._" + os.path.basename(path))


def drop_sidecar(path):
    """FAT·exFAT(워크맨 등)에 파일을 쓰면 macOS가 '._이름'을 옆에 만들고, 일부 플레이어는 이를 빈 곡으로 보여 준다.
    우리가 쓴 파일의 것을 지운다. APFS·HFS+에서는 생기지 않아 아무 일도 없다."""
    try:
        os.remove(sidecar(path))
    except OSError:          # 없거나 지울 수 없어도 음악 파일은 이미 잘 써졌다
        pass


def write_mp3(path, changes, cover=None):
    """ID3v2.3 + UTF-16, ID3v1 제거 (구형 Walkman 호환). 바꾸지 않은 프레임은 건드리지 않는다."""
    try:
        tags = ID3(path)
    except ID3NoHeaderError:
        tags = ID3()
    for k, v in changes.items():
        if k == "year":
            tags.delall("TDRC")
            tags.delall("TYER")
            if v:
                tags.add(TYER(encoding=1, text=[v]))
        else:
            cls = ID3_FRAMES[k]
            tags.delall(cls.__name__)
            if v:
                tags.add(cls(encoding=1, text=[v]))
    if cover is not None:
        tags.delall("APIC")
        tags.add(APIC(encoding=0, mime="image/jpeg", type=3, desc="", data=cover))
    tags.update_to_v23()                        # v2.4 프레임(TDRC 등)을 v2.3 형식으로
    tags.save(path, v1=0, v2_version=3)


def write_easy(path, changes):
    f = mutagen.File(path, easy=True)
    if f is None:
        raise ValueError(tr("Cannot open the file", "파일을 열 수 없음"))
    if f.tags is None:
        f.add_tags()
    for k, v in changes.items():
        ek = EASY_KEYS[k]
        if v:
            f.tags[ek] = [v]
        elif ek in f.tags:
            del f.tags[ek]
    f.save()


def write_m4a_cover(path, data):
    f = MP4(path)
    if f.tags is None:
        f.add_tags()
    f.tags["covr"] = [MP4Cover(data, imageformat=MP4Cover.FORMAT_JPEG)]
    f.save()


def backup_copy(root, path):
    dst = os.path.join(root, ".backup", os.path.relpath(path, root))
    if not os.path.exists(dst):                 # 가장 처음 원본을 보존
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        part = dst + ".part"                    # 복사하다 실패해도(디스크 가득 참 등) 잘린 파일이 백업으로 남지 않게
        try:
            shutil.copy2(path, part)
            os.replace(part, dst)
            drop_sidecar(dst)
        finally:
            if os.path.exists(part):
                os.remove(part)


def save_item(root, it, backup):
    path = it["path"]
    if not inside(path, root):
        raise PermissionError(tr("Path not allowed", "허용되지 않은 경로"))
    cid = it.get("cover_id")
    cover = COVERS.get(cid) if cid else None
    if cid and cover is None:
        raise ValueError(tr("The staged cover expired. Pick it again", "커버 임시 데이터가 만료됨. 다시 선택하세요"))
    changes = {k: str(v).strip() for k, v in it.get("tags", {}).items() if k in FIELDS}
    ext = os.path.splitext(path)[1].lower()
    if it.get("fix") and cover is None and ext in (".mp3", ".m4a"):     # 호환 정리: 이미 든 커버를 규격에 맞춘다
        old = get_cover(path)                                           # (태그 형식은 아래 저장에서 v2.3이 된다)
        if old and not cover_ok(old):
            cover = prepare_cover(old)
    had_sidecar = os.path.exists(sidecar(path))      # 원래 있던 '._' 파일은 건드리지 않는다
    if backup:
        backup_copy(root, path)
    if ext == ".mp3":
        write_mp3(path, changes, cover)
    elif ext in (".m4a", ".flac", ".ogg"):
        if cover and ext != ".m4a":
            raise ValueError(tr("Covers can only be saved to MP3 and M4A", "커버 저장은 MP3와 M4A만 지원"))
        write_easy(path, changes)
        if cover:
            write_m4a_cover(path, cover)
    else:
        raise ValueError(tr("Read-only format", "읽기 전용 형식"))
    if not had_sidecar:
        drop_sidecar(path)
    return load(path, root)


# ============================================================ 변환
def run_ok(cmd, **kw):
    p = subprocess.run(cmd, capture_output=True, **kw)
    if p.returncode:
        raise RuntimeError(f"{cmd[0]} {tr('failed', '실패')}: " + p.stderr.decode(errors="replace")[-300:])
    return p


def probe(path):
    p = run_ok(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                "stream=codec_name,sample_rate,channels,bits_per_raw_sample,sample_fmt,duration:format=duration",
                "-of", "json", path])
    j = json.loads(p.stdout)
    s = j["streams"][0]
    bits = int(s.get("bits_per_raw_sample") or 0) or (16 if s.get("sample_fmt", "").startswith("s16") else 24)
    return {"codec": s.get("codec_name", ""), "sr": int(s["sample_rate"]), "ch": int(s["channels"]), "bits": bits,
            "dur": float(s.get("duration") or j["format"]["duration"])}


def encode(src, dst, preset, pi, scale):
    """ffmpeg로 디코딩 → WAV 파이프 → lame. 원본 비트심도를 유지하고 LAME/Xing 헤더를 위해 파일로 출력."""
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-i", src, "-vn"]
    if pi["sr"] not in NATIVE_RATES:
        cmd += ["-af", RESAMPLE_AF]
    if pi["ch"] > 2:
        cmd += ["-ac", "2"]
    cmd += ["-f", "wav", "-c:a", "pcm_s16le" if pi["bits"] <= 16 else "pcm_s24le", "-"]
    lame = ["lame", "--silent", *PRESETS[preset]]
    if scale != 1:
        lame += ["--scale", f"{scale:.4f}"]
    with tempfile.TemporaryFile() as ferr:
        ff = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=ferr)
        lm = subprocess.run(lame + ["-", dst], stdin=ff.stdout, capture_output=True)
        ff.stdout.close()
        ff_rc = ff.wait()
        if lm.returncode:
            raise RuntimeError(tr("LAME failed: ", "LAME 실패: ") + lm.stderr.decode(errors="replace")[-300:])
        if ff_rc:
            ferr.seek(0)
            raise RuntimeError(tr("Decoding failed: ", "디코딩 실패: ") + ferr.read().decode(errors="replace")[-300:])


def encode_aac(src, dst, pi, scale, bitrate):
    """ffmpeg로 디코딩 → 임시 WAV → afconvert(파이프를 못 읽음). 갭리스 정보(iTunSMPB)가 원본 길이 그대로 기록된다."""
    af = []
    if pi["sr"] not in AAC_RATES:
        af.append(RESAMPLE_AF)
    if scale != 1:
        af.append(f"volume={scale:.4f}")
    with tempfile.TemporaryDirectory() as d:
        wav = os.path.join(d, "a.wav")
        cmd = ["ffmpeg", "-v", "error", "-nostdin", "-i", src, "-vn"]
        if af:
            cmd += ["-af", ",".join(af)]
        if pi["ch"] > 2:
            cmd += ["-ac", "2"]
        run_ok(cmd + ["-c:a", "pcm_s24le", wav])        # 24비트면 16·24비트 원본이 손실 없이 넘어간다
        run_ok(["afconvert", "-f", "m4af", "-d", "aac", "-s", "2", "-b", str(bitrate), "-q", "127", wav, dst])


def measure(path):
    """결과 파일을 float로 디코딩해 (피크 dBFS, 채널당 샘플 수). 0 dBFS 초과(클리핑)도 그대로 측정된다."""
    p = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", path, "-af",
                        "astats=measure_perchannel=none:measure_overall=Peak_level+Number_of_samples",
                        "-f", "null", "-"], capture_output=True, text=True)
    pk = re.search(r"Peak level dB:\s*(-?[\d.]+|-inf)", p.stderr)
    n = re.search(r"Number of samples:\s*(\d+)", p.stderr)
    if not pk or not n:
        raise RuntimeError(tr("Verification decode failed: ", "검증 디코딩 실패: ") + p.stderr[-200:])
    return (-120.0 if pk.group(1) == "-inf" else float(pk.group(1))), int(n.group(1))


SOURCE_ORDER = (".flac", ".m4a", ".wav", ".ogg")   # 이름이 같은 원본이 여럿일 때 원래 이름을 갖는 순서 (무손실 먼저)


def twin_suffix(src):
    """같은 폴더에 확장자만 다른 원본이 있으면 결과 이름이 겹친다. 첫 번째만 원래 이름을 쓰고 나머지는 ' (wav)'처럼 구분한다."""
    def stem(name):
        return unicodedata.normalize("NFC", os.path.splitext(name)[0]).casefold()

    mine = os.path.basename(src)
    ext = os.path.splitext(mine)[1].lower()
    twins = [e for e in (os.path.splitext(n)[1].lower() for n in os.listdir(os.path.dirname(src)) if stem(n) == stem(mine))
             if e in SOURCE_ORDER]
    return "" if ext == min(twins, key=SOURCE_ORDER.index, default=ext) else f" ({ext[1:]})"


def convert_one(root, src, out_dir, preset, declip):
    if not inside(src, root):
        raise PermissionError(tr("Path not allowed", "허용되지 않은 경로"))
    aac = preset in AAC_PRESETS
    if preset not in PRESETS and not aac:
        raise ValueError(tr("Unknown preset", "알 수 없는 프리셋"))
    if not os.path.isabs(out_dir):               # 빈 값·상대 경로는 앱 폴더 안에 써 버린다
        raise ValueError(tr("Enter the full path of the save folder", "저장 폴더는 전체 경로로 입력하세요"))
    if src.lower().endswith(".mp3"):
        raise ValueError(tr("Already MP3. Re-encoding a lossy file only loses quality, so it is blocked",
                            "이미 MP3 — 손실 압축 파일을 다시 인코딩하면 음질만 나빠져 막아 둠"))
    if aac and src.lower().endswith(".m4a") and probe(src)["codec"] == "aac":
        raise ValueError(tr("Already AAC. Re-encoding a lossy file only loses quality, so it is blocked",
                            "이미 AAC — 손실 압축 파일을 다시 인코딩하면 음질만 나빠져 막아 둠"))
    rel = unicodedata.normalize("NFC", os.path.relpath(src, root))   # 맥의 자소 분리(NFD) 파일명 방지
    suffix = twin_suffix(src)
    dst = os.path.join(out_dir, os.path.splitext(rel)[0] + suffix + (".m4a" if aac else ".mp3"))
    renamed = os.path.basename(dst) if suffix else ""
    if os.path.exists(dst):
        return {"ok": True, "skipped": True, "dst": dst, "renamed": renamed}
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    part = dst + ".part"
    try:
        pi = probe(src)
        out_sr = pi["sr"] if pi["sr"] in (AAC_RATES if aac else NATIVE_RATES) else 44100
        scale, peak, warn = 1.0, None, ""
        for _ in range(4):
            if aac:
                encode_aac(src, part, pi, scale, AAC_PRESETS[preset])
            else:
                encode(src, part, preset, pi, scale)
            peak, n = measure(part)
            if abs(n / out_sr - pi["dur"]) > 0.05:
                raise RuntimeError(tr("Length mismatch: source", "길이 불일치: 원본") + f" {pi['dur']:.2f}s, "
                                   + tr("output", "변환") + f" {n / out_sr:.2f}s")
            if peak < CLIP_OK_DB:
                break
            if not declip:
                warn = tr(f"Peak {peak:+.2f} dBFS: may clip on playback", f"피크 {peak:+.2f} dBFS — 재생기에서 클리핑될 수 있음")
                break
            scale *= 10 ** ((CLIP_TARGET_DB - peak) / 20)
        else:
            warn = tr(f"Peak is still {peak:+.2f} dBFS after 4 anti-clipping passes",
                      f"클리핑 방지를 4회 시도했지만 피크 {peak:+.2f} dBFS")
        cover = get_cover(src)
        cover = prepare_cover(cover) if cover else None
        tags = read_tags(src)
        if aac:
            for k in ("track", "disc"):      # MP4는 번호를 숫자로만 저장한다
                if not re.fullmatch(r"\d{1,4}(/\d{1,4})?", tags[k]):
                    tags[k] = ""
            write_easy(part, tags)
            if cover:
                write_m4a_cover(part, cover)
        else:
            write_mp3(part, tags, cover)
        os.replace(part, dst)
        drop_sidecar(dst)
    finally:
        if os.path.exists(part):
            os.remove(part)
    return {"ok": True, "dst": dst, "renamed": renamed, "kbps": round(os.path.getsize(dst) * 8 / pi["dur"] / 1000),
            "scale_db": round(20 * math.log10(scale), 2), "peak_db": peak, "warn": warn}


# ============================================================ CD 리핑
DISC = None                              # 마지막으로 찾은 디스크 (읽는 동안에는 마운트를 풀어서 다시 찾을 수 없다)
RIP = {"running": False, "cancel": False, "process": None, "thread": None, "current": 0, "results": [], "dir": ""}
RIP_LOCK = threading.Lock()
DISC_ID_ATOM = "----:com.apple.iTunes:MusicBrainz Disc Id"     # 리핑한 파일에 적어 두는 디스크 ID


def rip_name(track, tags):
    number = f"{track['no']:02d}"
    if tags.get("disc"):
        number = f"{tags['disc']}-{number}"
    return safe_name(f"{number} {tags.get('title') or 'Track ' + str(track['no'])}")


def ripped_from(path):
    """파일에 적힌 디스크 ID. 없거나 못 읽으면 빈 값."""
    try:
        return bytes(MP4(path).tags[DISC_ID_ATOM][0]).decode()
    except Exception:
        return ""


def rip_dir(base, names, disc_id):
    """저장할 폴더. 같은 이름의 파일이 다른 디스크 것이면 ' (2)' 폴더를 쓴다. 이름 없는 CD 두 장이 서로 '이미 있음'이 되지 않게."""
    path, n = base, 1
    while any(os.path.exists(f) and ripped_from(f) != disc_id for f in (os.path.join(path, x + ".m4a") for x in names)):
        n += 1
        path = f"{base} ({n})"
    return path


def watch_reader(p):
    RIP["process"] = p
    if RIP["cancel"]:       # 프로세스가 뜨기 직전에 중단을 누른 경우
        p.kill()


def stop_rip(wait=0):
    """리핑 중단. 앱을 끌 때는 wait을 줘서, 읽기 프로그램이 남거나 디스크가 마운트 해제된 채로 남지 않게 기다린다."""
    RIP["cancel"] = True
    p = RIP["process"]
    if p and p.poll() is None:
        p.kill()
    if wait and RIP["thread"]:
        RIP["thread"].join(wait)


def rip_one(cd, track, album_dir, method, tags, cover):
    """트랙 하나를 읽어 태그·커버가 든 ALAC(.m4a)로 저장한다. 이미 있는 파일은 덮어쓰지 않는다."""
    dst = os.path.join(album_dir, rip_name(track, tags) + ".m4a")
    if os.path.exists(dst):
        return {"skipped": True, "path": dst}
    os.makedirs(album_dir, exist_ok=True)
    part = dst + ".part"
    try:
        with tempfile.TemporaryDirectory() as d:
            wav = os.path.join(d, "track.wav")
            disc.read_track(cd, track, wav, method, on_process=watch_reader)
            if RIP["cancel"]:
                raise RuntimeError(tr("Stopped", "중단됨"))
            run_ok(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", wav, "-c:a", "alac", "-f", "ipod", part])
        write_easy(part, tags)
        f = MP4(part)
        if f.tags is None:
            f.add_tags()
        f.tags[DISC_ID_ATOM] = [MP4FreeForm(cd["id"].encode())]
        f.save()
        if cover:
            write_m4a_cover(part, cover)
        os.replace(part, dst)
        drop_sidecar(dst)
    finally:
        if os.path.exists(part):
            os.remove(part)
    return {"path": dst}


def rip_job(cd, items, album_dir, method, cover):
    try:
        if method == "paranoia":
            disc.unmount(cd)
        for track, tags in items:
            if RIP["cancel"]:
                break
            RIP["current"] = track["no"]
            try:
                RIP["results"].append({"no": track["no"], "ok": True, **rip_one(cd, track, album_dir, method, tags, cover)})
            except Exception as e:
                if not RIP["cancel"]:
                    RIP["results"].append({"no": track["no"], "ok": False, "error": str(e)})
    except Exception as e:          # 마운트를 못 푼 경우 등: 아무 곡도 읽지 못했다
        RIP["results"] += [{"no": t["no"], "ok": False, "error": str(e)} for t, _ in items]
    finally:
        if method == "paranoia":
            disc.mount(cd)
        RIP.update(running=False, current=0, process=None)


def api_cd(q, body):
    global DISC
    if not RIP["running"]:
        DISC = disc.find_disc()
    found = DISC and {"tracks": [{"no": t["no"], "length": t["sectors"] / 75} for t in DISC["tracks"] if t["audio"]]}
    return {"disc": found, "paranoia": disc.has_paranoia(), "out": os.path.expanduser(RIP_DIR), "running": RIP["running"]}


def api_cd_lookup(q, body):
    if not DISC:
        raise ValueError(tr("No audio CD found", "오디오 CD가 없어요"))
    did = disc.disc_id(DISC)
    url = f"https://musicbrainz.org/ws/2/discid/{did}?" + urlencode(
        {"toc": disc.toc_param(DISC), "fmt": "json", "inc": "artist-credits recordings", "cdstubs": "no"})
    try:
        data = http_json(url, MB_AGENT)
    except HTTPError as e:
        if e.code != 404:       # 404: 이 디스크를 모름
            raise
        data = {}
    return {"releases": disc.releases(data, did, sum(t["audio"] for t in DISC["tracks"]))[:8]}


def api_cd_rip(q, body):
    """고른 트랙을 뒤에서 차례로 읽는다. 진행 상황은 /api/cd/status. (요청 하나로 기다리면 몇 분씩 걸려 화면이 끊는다)"""
    req = json.loads(body)
    method = req.get("method")
    if method not in ("paranoia", "copy"):
        raise ValueError(tr("Unknown reading method", "알 수 없는 읽기 방식"))
    if method == "paranoia" and not disc.has_paranoia():
        raise ValueError(tr("cd-paranoia is not installed: brew install libcdio-paranoia", "cd-paranoia가 없어요: brew install libcdio-paranoia"))
    out = os.path.expanduser(req.get("out_dir", ""))
    if not os.path.isabs(out):
        raise ValueError(tr("Enter the full path of the save folder", "저장 폴더는 전체 경로로 입력하세요"))
    cover = None
    if req.get("cover_id"):
        cover = COVERS.get(req["cover_id"])
        if cover is None:
            raise ValueError(tr("The staged cover expired. Pick it again", "커버 임시 데이터가 만료됨. 다시 선택하세요"))
    with RIP_LOCK:
        if RIP["running"]:
            raise ValueError(tr("A rip is already running", "이미 리핑 중이에요"))
        if not DISC:
            raise ValueError(tr("No audio CD found", "오디오 CD가 없어요"))
        audio = {t["no"]: t for t in DISC["tracks"] if t["audio"]}
        album = {k: str(req["album"].get(k, "")).strip() for k in ("album", "albumartist", "year", "genre", "disc")}
        items = []
        for it in req["tracks"]:
            no = int(it["no"])
            tags = {**album, "track": str(no), "title": str(it.get("title", "")).strip(),
                    "artist": str(it.get("artist", "")).strip() or album["albumartist"]}
            tags["year"] = tags["year"][:4]
            if not tags["disc"].isdigit():
                tags["disc"] = ""
            items.append((audio[no], tags))
        if not items:
            raise ValueError(tr("Select at least one track", "곡을 하나 이상 고르세요"))
        cd = {**DISC, "id": disc.disc_id(DISC)}
        album_dir = rip_dir(os.path.join(out, safe_name(album["albumartist"]) or "Unknown Artist", safe_name(album["album"]) or "Unknown Album"),
                            [rip_name(t, tags) for t, tags in items], cd["id"])
        RIP.update(running=True, cancel=False, process=None, current=0, results=[], dir=album_dir)
    RIP["thread"] = threading.Thread(target=rip_job, args=(cd, items, album_dir, method, cover), daemon=True)
    RIP["thread"].start()
    return {"dir": album_dir}


def api_cd_status(q, body):
    return {k: RIP[k] for k in ("running", "current", "results", "dir")}


def api_cd_cancel(q, body):
    stop_rip()
    return {}


# ============================================================ API
def real_root(path):
    rp = os.path.realpath(path)
    if rp not in ROOTS:
        raise PermissionError(tr("Scan the folder first", "먼저 폴더를 스캔하세요"))
    return rp


def api_scan(q, body):
    path = q.get("path", "")
    root = os.path.realpath(os.path.expanduser(path))
    if not path or not os.path.isdir(root):
        raise ValueError(tr("Not a folder", "폴더가 아닙니다"))
    ROOTS.add(root)
    return {"root": root, "files": scan(root)}


def pick_start(path):
    """선택창을 처음 열 곳: 지금 쓰는 폴더가 목록에 보이도록 그 위 폴더 (없으면 있는 곳까지 올라간다)"""
    d = os.path.dirname(os.path.expanduser(path).rstrip("/"))
    while os.path.isabs(d) and not os.path.isdir(d):
        d = os.path.dirname(d)
    return d if os.path.isabs(d) else ""


def api_pick_folder(q, body):
    prompt = (tr("Choose a folder to save to", "저장할 폴더를 고르세요") if q.get("for") == "save"
              else tr("Choose a music folder", "음악 폴더를 선택하세요"))
    # 시작 위치를 안 주면 macOS가 마지막 위치 하나를 원본용·저장용 선택창에 같이 쓴다
    start = pick_start(q.get("start", ""))
    where = " default location (POSIX file (item 2 of argv) as alias)" if start else ""
    p = subprocess.run(["osascript", "-e", "on run argv",
                        "-e", "POSIX path of (choose folder with prompt (item 1 of argv)" + where + ")",
                        "-e", "end run", prompt] + ([start] if start else []),     # 경로는 인자로: 스크립트에 끼워 넣지 않는다
                       capture_output=True, text=True)
    return {"path": p.stdout.strip().rstrip("/") if p.returncode == 0 else ""}


def api_save(q, body):
    req = json.loads(body)
    root = real_root(req["root"])
    results = []
    for it in req["items"]:
        try:
            results.append({"path": it["path"], "ok": True, "entry": save_item(root, it, req.get("backup", False))})
        except Exception as e:
            results.append({"path": it["path"], "ok": False, "error": str(e)})
    return {"results": results}


def api_cover(q, body):
    if not inside(q["path"]):
        raise PermissionError(tr("Path not allowed", "허용되지 않은 경로"))
    data = get_cover(q["path"])
    if not data:
        raise FileNotFoundError(tr("No cover", "커버 없음"))
    return data, "image/jpeg" if data[:2] == b"\xff\xd8" else "image/png"


def api_cover_tmp(q, body):
    return COVERS[q["id"]], "image/jpeg"


def api_cover_upload(q, body):
    return {"id": store_cover(body)}


def api_cover_fetch(q, body):
    url = json.loads(body)["url"]
    host = urlparse(url).hostname or ""
    if not url.startswith("https://") or not host.endswith((".mzstatic.com", ".dzcdn.net")):
        raise PermissionError(tr("Image address not allowed", "허용되지 않은 이미지 주소"))
    with urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=15, context=SSL_CTX) as r:
        return {"id": store_cover(r.read(15_000_000))}


def api_cover_search(q, body):
    res = http_json("https://itunes.apple.com/search?" + urlencode(
        {"term": q["q"], "media": "music", "entity": "album", "limit": 8,
         "country": "US"}))["results"]   # country=KR 은 이 API에서 항상 빈 결과(실측). US 스토어에서 한국 가수·한글 검색어도 잘 찾아짐
    return {"results": [{"name": a.get("collectionName", ""), "artist": a.get("artistName", ""),
                         "thumb": a["artworkUrl100"], "art": a["artworkUrl100"].replace("100x100bb", "600x600bb")}
                        for a in res if a.get("artworkUrl100")]}


def api_convert(q, body):
    req = json.loads(body)
    out_dir = os.path.expanduser(req["out_dir"])
    res = convert_one(real_root(req["root"]), req["path"], out_dir, req.get("preset", "V0"), req.get("declip", True))
    OUT_DIRS.add(os.path.realpath(out_dir))
    return res


OUT_DIRS = set()      # 이번 실행에서 변환 결과를 넣은 폴더. Finder로 열 수 있는 곳은 여기뿐


def api_reveal(q, body):
    path = os.path.realpath(os.path.expanduser(json.loads(body)["path"]))
    if path not in OUT_DIRS:
        raise PermissionError(tr("Path not allowed", "허용되지 않은 경로"))
    names = sorted(n for n in os.listdir(path) if not n.startswith("."))
    # 안의 항목 하나를 짚어 폴더를 연다. 'open -R'은 무엇도 실행하지 않는다
    subprocess.run(["open", "-R", os.path.join(path, names[0]) if names else path], check=True)
    return {}


# --- 앨범 정보 가져오기 (iTunes + Deezer, 둘 다 키 불필요). 자동 적용은 하지 않고 후보/트랙 목록만 돌려준다 ---
RATE = {"itunes.apple.com": (18, 60), "api.deezer.com": (45, 5), "musicbrainz.org": (1, 1.1)}   # (요청 수, 초). iTunes 공식 '분당 약 20회', Deezer 5초 50회, MusicBrainz 초당 1회
CALLS = {h: deque() for h in RATE}
RATE_LOCK = threading.Lock()


def throttle(host):
    """서비스별 요청 제한을 넘지 않게 필요한 만큼 기다린다 (일괄 검색 때문에)."""
    limit, window = RATE[host]
    while True:
        with RATE_LOCK:
            calls, now = CALLS[host], time.monotonic()
            while calls and now - calls[0] >= window:
                calls.popleft()
            if len(calls) < limit:
                calls.append(now)
                return
            wait = window - (now - calls[0])
        time.sleep(wait)


CACHE = {}      # 같은 검색을 다시 해도 요청 제한을 쓰지 않게 (앱을 켜 둔 동안만)


def http_json(url, agent=USER_AGENT):
    if url in CACHE:
        return CACHE[url]
    throttle(urlparse(url).hostname)
    with urlopen(Request(url, headers={"User-Agent": agent}), timeout=10, context=SSL_CTX) as r:
        res = json.loads(r.read())
    if "error" in res:      # Deezer는 제한 초과 등을 200 + error로 알려 준다
        raise RuntimeError(res["error"].get("message", res["error"]))
    CACHE[url] = res
    return res


def _itunes_albums(q, limit=6):
    res = http_json("https://itunes.apple.com/search?" + urlencode(
        {"term": q, "media": "music", "entity": "album", "limit": limit, "country": "US"}))["results"]
    return [{"source": "itunes", "id": str(a["collectionId"]), "title": a.get("collectionName", ""),
             "artist": a.get("artistName", ""), "year": a.get("releaseDate", "")[:4],
             "tracks": a.get("trackCount"), "thumb": a["artworkUrl100"]} for a in res if a.get("artworkUrl100")]


def _deezer_albums(q, limit=6):
    res = http_json("https://api.deezer.com/search/album?" + urlencode({"q": q, "limit": limit}))["data"]
    return [{"source": "deezer", "id": str(a["id"]), "title": a["title"], "artist": a["artist"]["name"],
             "year": "", "tracks": a.get("nb_tracks"), "thumb": a["cover_medium"]} for a in res]


def _itunes_tracks(cid):
    res = http_json("https://itunes.apple.com/lookup?" + urlencode({"id": int(cid), "entity": "song", "limit": 200}))["results"]
    col = next(x for x in res if x.get("wrapperType") == "collection")
    return {"title": col["collectionName"], "artist": col["artistName"], "year": col.get("releaseDate", "")[:4],
            "genre": col.get("primaryGenreName", ""), "art": col["artworkUrl100"].replace("100x100bb", "600x600bb"),
            "tracks": [{"disc": s.get("discNumber", 1), "no": s["trackNumber"], "title": s["trackName"], "artist": s.get("artistName", ""),
                        "length": s.get("trackTimeMillis", 0) / 1000}
                       for s in res if s.get("wrapperType") == "track" and s.get("kind") != "music-video"]}


def _deezer_tracks(aid):
    info = http_json(f"https://api.deezer.com/album/{int(aid)}")
    tr = http_json(f"https://api.deezer.com/album/{int(aid)}/tracks?limit=200")["data"]
    genres = [g["name"] for g in info.get("genres", {}).get("data", [])]
    return {"title": info["title"], "artist": info["artist"]["name"], "year": info.get("release_date", "")[:4],
            "genre": genres[0] if genres else "", "art": info.get("cover_xl") or info.get("cover_big", ""),
            "tracks": [{"disc": t.get("disk_number", 1), "no": t.get("track_position"), "title": t["title"], "artist": t.get("artist", {}).get("name", ""),
                        "length": t.get("duration", 0)} for t in tr]}


ALBUM_SOURCES = {"itunes": (_itunes_albums, _itunes_tracks), "deezer": (_deezer_albums, _deezer_tracks)}


def api_album_search(q, body):
    out, errors = [], []
    for name, (search, _) in ALBUM_SOURCES.items():
        try:
            out += search(q["q"])
        except Exception as e:      # 한쪽 서비스가 죽어도 다른 쪽 결과는 보여준다
            errors.append(f"{name}: {e}")
    return {"results": out, "errors": errors}


def api_album_tracks(q, body):
    if q["source"] not in ALBUM_SOURCES:
        raise ValueError(tr("Unknown service", "알 수 없는 서비스"))
    return ALBUM_SOURCES[q["source"]][1](q["id"])


# --- 여러 앨범 일괄 매칭 ---
def api_album_match(q, body):
    """앨범(폴더) 하나의 후보를 찾아 점수를 매긴다. 화면이 앨범마다 한 번씩 부른다(진행률·중단이 쉽게). 파일은 건드리지 않는다."""
    req = json.loads(body)
    files = req["files"]
    artist, album, queries = match.describe(req.get("folder", ""), req.get("parent", ""), files)
    if req.get("query"):        # 사용자가 검색어를 직접 고친 경우: 그 말로 찾고, 점수도 태그/폴더 값과 비교
        queries = [req["query"]]
    found_ids, cands, errors = set(), [], []
    for query in queries:
        for name, lookups in (("deezer", 3), ("itunes", 2)):   # Deezer 먼저: 요청 제한이 훨씬 넉넉하다
            search, tracks = ALBUM_SOURCES[name]
            try:
                for c in match.shortlist(artist, album, len(files), search(query, 25))[:lookups]:
                    if (name, c["id"]) in found_ids:
                        continue
                    found_ids.add((name, c["id"]))
                    full = {**tracks(c["id"]), "source": name, "id": c["id"], "thumb": c["thumb"]}
                    cands.append({**full, **match.score(artist, album, files, full)})
            except Exception as e:      # 한쪽 서비스가 죽어도 다른 쪽으로 계속
                errors.append(f"{name}: {e}")
            if any(c["confidence"] == "strong" for c in cands):
                break
        if any(c["confidence"] != "none" for c in cands):
            break
    cands.sort(key=match.rank, reverse=True)
    if req.get("query") and cands and cands[0]["confidence"] == "none":
        cands[0]["confidence"] = "review"      # 직접 고른 검색어의 첫 결과는 '확인 필요'로 보여 준다 (미리 체크하지는 않음)
    # 다시 검색 칸에 채워 줄 말에는 추측한 상위 폴더 이름을 넣지 않는다
    return {"artist": artist, "album": album, "query": f"{artist} {album}".strip(), "candidates": cands[:6],
            "empty": [match.empty_fields(f) for f in files], "errors": errors}


# --- 태그 → 파일명 ---
BAD_NAME = re.compile(r'[\\/:*?"<>|\x00-\x1f]')     # FAT32(휴대용 플레이어)에서도 안전하도록 금지 문자 제외


def safe_name(text):
    base = unicodedata.normalize("NFC", BAD_NAME.sub("_", text))
    return re.sub(r"\s+", " ", base).strip(" .")[:150]


def rename_item(root, it, dry, seen):
    path = it["path"]
    if not inside(path, root):
        raise PermissionError(tr("Path not allowed", "허용되지 않은 경로"))
    base = safe_name(it["base"])
    if not base:
        raise ValueError(tr("The new name is empty", "새 이름이 비어 있음"))
    new = os.path.join(os.path.dirname(path), base + os.path.splitext(path)[1])
    if new == path:
        return {"path": path, "new_path": path, "unchanged": True}
    if new.lower() in seen:      # macOS 기본 디스크는 대소문자를 구분하지 않으므로 소문자로 비교
        raise FileExistsError(tr("Another track would get the same name", "다른 곡과 새 이름이 겹침"))
    if os.path.exists(new) and not os.path.samefile(new, path):
        raise FileExistsError(tr("A file with that name already exists", "같은 이름의 파일이 이미 있음"))
    seen.add(new.lower())
    if not dry:
        os.rename(path, new)
    return {"path": path, "new_path": new}


def move_backup(root, old, new):
    """백업은 상대 경로로 찾으므로 파일 이름을 바꾸면 같이 옮긴다. 안 그러면 나중에 같은 이름이 된 다른 파일의 원본이 백업되지 않는다."""
    src, dst = (os.path.join(root, ".backup", os.path.relpath(p, root)) for p in (old, new))
    if os.path.exists(src) and not os.path.exists(dst):
        os.rename(src, dst)


def api_rename(q, body):
    req = json.loads(body)
    root = real_root(req["root"])
    seen, results = set(), []
    for it in req["items"]:
        try:
            res = rename_item(root, it, req.get("dry", False), seen)
            if not req.get("dry") and not res.get("unchanged"):
                move_backup(root, res["path"], res["new_path"])
            results.append({"ok": True, **res})
        except Exception as e:
            results.append({"ok": False, "path": it["path"], "error": str(e)})
    return {"results": results}


def missing_tools():
    return [t for t in ("ffmpeg", "ffprobe", "lame") if not shutil.which(t)]


def api_status(q, body):     # 화면이 시작할 때·언어를 바꿀 때 부른다 (언어는 X-Lang 헤더)
    return {"missing": missing_tools()}


ON_UNSAVED = None      # 앱 창이 있으면 run_window가 채운다


def api_unsaved(q, body):
    """저장 안 한 곡 수와 작업 중인지를 화면이 알려 준다. 창을 닫을 때 확인창을 띄울지 여기서 정해 둔다."""
    if ON_UNSAVED:
        state = json.loads(body)
        ON_UNSAVED(int(state["n"]), bool(state.get("busy")))
    return {}


ROUTES = {("POST", "/api/unsaved"): api_unsaved, ("GET", "/api/scan"): api_scan, ("GET", "/api/pick-folder"): api_pick_folder,
          ("POST", "/api/save"): api_save, ("GET", "/api/cover"): api_cover,
          ("GET", "/api/cover/tmp"): api_cover_tmp, ("POST", "/api/cover/upload"): api_cover_upload,
          ("POST", "/api/cover/fetch"): api_cover_fetch, ("GET", "/api/cover/search"): api_cover_search,
          ("POST", "/api/convert"): api_convert, ("POST", "/api/reveal"): api_reveal,
          ("GET", "/api/album/search"): api_album_search, ("GET", "/api/album/tracks"): api_album_tracks,
          ("POST", "/api/rename"): api_rename, ("POST", "/api/album/match"): api_album_match,
          ("GET", "/api/status"): api_status,
          ("GET", "/api/cd"): api_cd, ("POST", "/api/cd/lookup"): api_cd_lookup, ("POST", "/api/cd/rip"): api_cd_rip,
          ("GET", "/api/cd/status"): api_cd_status, ("POST", "/api/cd/cancel"): api_cd_cancel}


STATIC = {"/": ("index.html", "text/html; charset=utf-8"), "/i18n.js": ("i18n.js", "text/javascript; charset=utf-8")}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, data, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def _route(self, method):
        # 로컬 전용 서버지만 파일을 쓰므로 다른 웹사이트/DNS rebinding의 요청은 거부
        port = self.server.server_address[1]
        hosts = {f"{HOST}:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        if self.headers.get("Host") not in hosts or (origin and origin not in {f"http://{h}" for h in hosts}):
            return self._json({"error": "forbidden"}, 403)
        u = urlparse(self.path)
        if method == "GET" and u.path in STATIC:
            name, ctype = STATIC[u.path]
            with open(os.path.join(HERE, name), "rb") as f:
                return self._send(200, f.read(), ctype)
        query = {k: v[0] for k, v in parse_qs(u.query).items()}
        key = self.headers.get("X-Token") or query.get("t", "")     # <img>는 헤더를 못 붙여서 ?t=
        if not secrets.compare_digest(key.encode(), TOKEN.encode()):
            return self._json({"error": "forbidden"}, 403)
        lang = self.headers.get("X-Lang")
        if lang:
            global LANG
            LANG = "ko" if lang == "ko" else "en"
        fn = ROUTES.get((method, u.path))
        if fn is None:
            return self._json({"error": "not found"}, 404)
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 30_000_000:
                raise ValueError(tr("Request too large", "요청이 너무 큼"))
            res = fn(query, self.rfile.read(n) if n else b"")
            if isinstance(res, tuple):
                self._send(200, *res)
            else:
                self._json(res)
        except PermissionError as e:
            self._json({"error": str(e)}, 403)
        except FileNotFoundError as e:
            self._json({"error": str(e) or tr("Not found", "없음")}, 404)
        except ValueError as e:
            self._json({"error": str(e)}, 400)
        except Exception as e:
            self._json({"error": f"{type(e).__name__}: {e}"}, 400)

    def do_GET(self):
        self._route("GET")

    def do_POST(self):
        self._route("POST")


def drop_target(paths):
    """끌어다 놓은 경로들 → 불러올 폴더(root)와 미리 선택할 파일. 폴더가 있으면 첫 폴더, 파일만이면 같은 폴더의 그 파일들."""
    dirs = [p for p in paths if os.path.isdir(p)]
    files = [p for p in paths if os.path.isfile(p)]
    if dirs:
        extra = len(dirs) - 1
        note = tr(f"Only one folder opens at a time ({extra} not opened).",
                  f"폴더는 한 번에 하나만 열 수 있어요 (나머지 {extra}개는 열지 않았어요).") if extra else ""
        return {"root": dirs[0], "select": None, "note": note}
    if files:
        parents = {os.path.dirname(p) for p in files}
        if len(parents) == 1:
            return {"root": parents.pop(), "select": [os.path.realpath(p) for p in files], "note": ""}   # scan()은 realpath 기준 경로를 돌려준다
        return {"error": tr("Files from different folders cannot be opened together. Drop the folder instead.",
                            "서로 다른 폴더의 파일은 한 번에 열 수 없어요. 폴더째 끌어다 놓아 주세요.")}
    return {"error": tr("Could not read the path of the dropped item. Use “Choose folder…” instead.",
                        "끌어다 놓은 항목의 경로를 알 수 없었어요. [폴더 선택…]을 이용해 주세요.")}


def run_window(srv, url):
    """독립 앱 창(macOS WKWebView)으로 실행한다. pywebview가 없으면 False를 돌려 브라우저로 대신한다."""
    try:
        import webview
    except ImportError:
        print("pywebview가 없어 브라우저로 엽니다 (pip install pywebview)")
        return False
    try:    # 메뉴바 이름과 Dock 아이콘이 'Python'이 아니라 앱 것으로 보이게
        from AppKit import NSApplication, NSImage
        from Foundation import NSBundle
        b = NSBundle.mainBundle()
        (b.localizedInfoDictionary() or b.infoDictionary())["CFBundleName"] = APP_NAME
        icon = os.path.join(HERE, "icon.icns")
        if os.path.exists(icon):
            NSApplication.sharedApplication().setApplicationIconImage_(NSImage.alloc().initWithContentsOfFile_(icon))
    except Exception:
        pass
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    win = webview.create_window(APP_NAME, url, width=1360, height=860, min_size=(1000, 600))

    def on_drop(e):
        """Finder에서 창으로 끌어다 놓은 폴더/파일의 경로를 알아내 화면(JS)에 넘긴다."""
        try:
            from webview.dom import _dnd_state
        except ImportError:
            _dnd_state = {"paths": []}
        files = e.get("dataTransfer", {}).get("files", [])
        paths = [f["pywebviewFullPath"] for f in files if f.get("pywebviewFullPath")]
        if not paths and files:
            # 폴더는 pywebview가 이름을 맞춰 보지 못해 경로가 안 붙는 경우가 있다 → 모아 둔 경로에서 이번에 놓은 개수만큼 꺼낸다
            paths = [p for _, p in _dnd_state["paths"]][-len(files):]
        _dnd_state["paths"].clear()
        print("드롭:", e.get("dataTransfer", {}).get("files"), "→", paths, flush=True)
        win.evaluate_js(f"openDropped({json.dumps(drop_target(paths))})")

    def bind():
        from webview.dom import DOMEventHandler
        win.dom.document.events.drop += DOMEventHandler(on_drop, True, True)   # 기본 동작(파일 열기) 막기 + 앱 안에서만 처리

    def set_unsaved(n, busy):
        """브라우저의 beforeunload 대신. 닫는 순간에는 JS를 부를 수 없다(메인 스레드가 서로 기다리며 앱이 멈춤).
        그래서 미리 받아 둔 값으로 pywebview의 기본 확인창을 켜고 끈다."""
        win.confirm_close = n > 0 or busy
        why = [tr("A conversion or rip is running and will stop.", "변환·리핑 중이라 닫으면 중단돼요.")] if busy else []
        if n:
            why.append(tr(f"{n} track(s) have unsaved changes.", f"저장하지 않은 변경이 {n}곡 있어요."))
        win.localization.update({
            "global.quitConfirmation": " ".join(why + [tr("Close anyway?", "그래도 닫을까요?")]),
            "global.quit": tr("Close", "닫기"), "global.ok": tr("OK", "확인"), "global.cancel": tr("Cancel", "취소")})

    global ON_UNSAVED
    ON_UNSAVED = set_unsaved
    try:    # ⌘Q는 webview.start로 돌아오지 않고 프로세스가 끝난다 → 끝나기 직전 알림에서 리핑을 정리
        from AppKit import NSApplicationWillTerminateNotification
        from Foundation import NSNotificationCenter
        NSNotificationCenter.defaultCenter().addObserverForName_object_queue_usingBlock_(
            NSApplicationWillTerminateNotification, None, None, lambda _: stop_rip(wait=10))
    except Exception:
        pass
    webview.start(bind, private_mode=False)     # False: 창을 닫아도 마지막 폴더 같은 설정(localStorage) 유지
    stop_rip(wait=10)
    srv.shutdown()
    return True


def make_server():
    try:
        return ThreadingHTTPServer((HOST, PORT), Handler)
    except OSError:
        if os.environ.get("PORT"):
            raise
        return ThreadingHTTPServer((HOST, 0), Handler)   # 8765를 다른 프로그램(또는 이미 켜 둔 창)이 쓰면 빈 포트


def main():
    if missing_tools():
        print("⚠ 변환에 필요한 도구가 없습니다:", ", ".join(missing_tools()), "→ brew install ffmpeg lame")
    srv = make_server()
    url = f"http://{HOST}:{srv.server_address[1]}/#{TOKEN}"      # 열쇠는 # 뒤에 둬서 서버 요청에 실리지 않는다
    headless = os.environ.get("NO_BROWSER")          # 서버만 실행 (테스트/미리보기용)
    if not headless and "--browser" not in sys.argv and run_window(srv, url):
        return
    print("실행 중:", url, "(종료: Ctrl+C)", flush=True)
    if not headless:
        threading.Timer(0.5, webbrowser.open, [url]).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    stop_rip(wait=10)


if __name__ == "__main__":
    main()
