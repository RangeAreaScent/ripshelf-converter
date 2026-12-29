# SPDX-License-Identifier: GPL-3.0-or-later
"""End-to-end tests against the real HTTP handler, with tiny generated audio files.

Run: .venv/bin/python -m unittest discover tests
Needs ffmpeg, ffprobe, lame and macOS afconvert. Nothing goes over the network.
"""
import base64
import hashlib
import json
import os
import plistlib
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app                                                  # noqa: E402
import disc                                                 # noqa: E402
import match                                                # noqa: E402
import mutagen                                              # noqa: E402
from mutagen.flac import FLAC, Picture                      # noqa: E402
from mutagen.id3 import APIC, ID3, TIT2, TPE1               # noqa: E402
from mutagen.mp3 import MP3                                 # noqa: E402
from mutagen.mp4 import MP4, MP4Cover                       # noqa: E402
from mutagen.wave import WAVE                               # noqa: E402


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *args], check=True, capture_output=True)


def tone(path, *codec, seconds=1):
    ffmpeg("-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}:sample_rate=44100", "-ac", "2", *codec, path)


def digest(path):
    with open(path, "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()


def pcm(path):
    return subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-map", "0:a", "-f", "md5", "-"],
                          check=True, capture_output=True).stdout


class ServerTest(unittest.TestCase):
    """실제 HTTP 처리기를 띄운 시험의 바탕."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        ffmpeg("-f", "lavfi", "-i", "color=red:size=600x600", "-frames:v", "1", f"{cls.tmp}/cover.jpg")
        with open(f"{cls.tmp}/cover.jpg", "rb") as f:
            cls.cover = f.read()
        cls.srv = ThreadingHTTPServer((app.HOST, 0), app.Handler)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = f"http://{app.HOST}:{cls.srv.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        shutil.rmtree(cls.tmp)

    def setUp(self):
        self.lib = os.path.realpath(tempfile.mkdtemp(dir=self.tmp))
        self.out = tempfile.mkdtemp(dir=self.tmp)

    def picture(self):
        p = Picture()
        p.data, p.type, p.mime = self.cover, 3, "image/jpeg"
        return p

    def call(self, path, body=None, headers=None, token=True):
        h = {"X-Token": app.TOKEN} if token else {}
        h.update(headers or {})
        data = body if body is None or isinstance(body, bytes) else json.dumps(body).encode()
        try:
            with urlopen(Request(self.base + path, data=data, headers=h), timeout=60) as r:
                raw, status, ctype = r.read(), r.status, r.headers["Content-Type"]
        except HTTPError as e:
            raw, status, ctype = e.read(), e.code, e.headers["Content-Type"]
        return status, json.loads(raw) if "json" in ctype else raw

    def scan(self):
        status, res = self.call("/api/scan?path=" + quote(self.lib))
        self.assertEqual(status, 200, res)
        return {f["rel"]: f for f in res["files"]}

    def save(self, rel, tags, **extra):
        status, res = self.call("/api/save", {"root": self.lib, "backup": True,
                                              "items": [{"path": f"{self.lib}/{rel}", "tags": tags, **extra}]})
        self.assertEqual(status, 200, res)
        return res["results"][0]

    def convert(self, rel, preset="V0", out=None):
        return self.call("/api/convert", {"root": self.lib, "path": f"{self.lib}/{rel}",
                                          "out_dir": self.out if out is None else out, "preset": preset})


class AppTest(ServerTest):
    # ---- access control
    def test_api_needs_the_token(self):
        self.assertEqual(self.call("/api/status", token=False)[0], 403)
        self.assertEqual(self.call("/api/scan?path=" + quote(self.lib), token=False)[0], 403)
        self.assertEqual(self.call("/api/status", headers={"X-Token": "wrong"})[0], 403)
        self.assertEqual(self.call(f"/api/status?t={app.TOKEN}", token=False)[0], 200)
        self.assertEqual(self.call("/", token=False)[0], 200)

    def test_foreign_host_and_origin_are_refused(self):
        self.assertEqual(self.call("/api/status", headers={"Host": "evil.example"})[0], 403)
        self.assertEqual(self.call("/api/status", headers={"Origin": "https://evil.example"})[0], 403)

    def test_paths_outside_scanned_folders_are_refused(self):
        self.scan()
        self.assertEqual(self.call("/api/cover?path=/etc/hosts")[0], 403)
        self.assertFalse(self.save("../cover.jpg", {"title": "x"})["ok"])
        other = os.path.realpath(tempfile.mkdtemp(dir=self.tmp))     # 다른 스캔 폴더의 파일도 거부
        tone(f"{other}/x.flac")
        self.call("/api/scan?path=" + quote(other))
        self.assertEqual(self.call("/api/convert", {"root": self.lib, "path": f"{other}/x.flac", "out_dir": self.out})[0], 403)

    # ---- tags and covers
    def make_library(self):
        tone(f"{self.tmp}/t.wav")
        subprocess.run(["lame", "--silent", f"{self.tmp}/t.wav", f"{self.lib}/a.mp3"], check=True)
        v1 = b"TAG" + b"".join(s.ljust(30, b"\0") for s in (b"Old title", b"Old artist", b"Old album"))
        subprocess.run(["lame", "--silent", f"{self.tmp}/t.wav", f"{self.lib}/v1.mp3"], check=True)
        with open(f"{self.lib}/v1.mp3", "ab") as f:
            f.write(v1 + b"1999" + bytes(30) + b"\x0c")
        tone(f"{self.lib}/f.flac")
        f = FLAC(f"{self.lib}/f.flac")
        f["title"], f["artist"], f["tracknumber"] = "Flac song", "Someone", "3"
        f.add_picture(self.picture())
        f.save()
        tone(f"{self.lib}/l.m4a", "-c:a", "alac")
        tone(f"{self.lib}/w.wav")
        w = WAVE(f"{self.lib}/w.wav")
        w.add_tags()
        w.tags.add(TIT2(encoding=3, text=["Wave song"]))
        w.tags.add(APIC(encoding=0, mime="image/jpeg", type=3, desc="", data=self.cover))
        w.save()
        tone(f"{self.lib}/o.ogg", "-c:a", "vorbis", "-strict", "-2")
        o = mutagen.File(f"{self.lib}/o.ogg")
        o["title"] = "Ogg song"
        o["metadata_block_picture"] = [base64.b64encode(self.picture().write()).decode()]
        o.save()
        open(f"{self.lib}/broken.mp3", "wb").close()

    def test_scan_reads_every_format(self):
        self.make_library()
        files = self.scan()
        self.assertEqual(files["v1.mp3"]["tags"]["title"], "Old title")
        self.assertEqual(files["v1.mp3"]["tags"]["year"], "1999")
        self.assertEqual(files["f.flac"]["tags"]["track"], "3")
        self.assertEqual(files["l.m4a"]["format"], "ALAC")
        self.assertEqual(files["w.wav"]["tags"]["title"], "Wave song")
        self.assertEqual(files["o.ogg"]["tags"]["title"], "Ogg song")
        for rel in ("f.flac", "w.wav", "o.ogg"):
            self.assertTrue(files[rel]["cover"], rel)
        self.assertTrue(files["broken.mp3"]["error"])
        shutil.copy(f"{self.lib}/l.m4a", f"{self.lib}/misnamed.mp3")      # 확장자가 틀린 파일도 오류 없이 읽는다
        self.assertEqual(self.scan()["misnamed.mp3"]["error"], "")

    def test_save_writes_v23_keeps_audio_and_backs_up_once(self):
        self.make_library()
        self.scan()
        original, audio = digest(f"{self.lib}/a.mp3"), pcm(f"{self.lib}/a.mp3")
        self.assertTrue(self.save("a.mp3", {"title": "첫 곡", "year": "2001"})["ok"])
        self.assertTrue(self.save("a.mp3", {"title": "두 번째"})["ok"])
        tags = ID3(f"{self.lib}/a.mp3")
        self.assertEqual(tags.version[:2], (2, 3))
        self.assertEqual(str(tags["TIT2"]), "두 번째")
        with open(f"{self.lib}/a.mp3", "rb") as f:
            self.assertNotEqual(f.read()[-128:-125], b"TAG")
        self.assertEqual(pcm(f"{self.lib}/a.mp3"), audio)
        self.assertEqual(digest(f"{self.lib}/.backup/a.mp3"), original)
        self.assertNotIn(".backup/a.mp3", self.scan())

    def test_save_removes_only_the_hidden_file_it_created(self):
        # FAT·exFAT에서는 쓰기만 해도 macOS가 '._이름'을 만든다. 시험 폴더는 APFS라서 저장 중에 생기는 것을 흉내 낸다
        self.make_library()
        self.scan()
        write = app.write_mp3
        def write_and_leave_sidecar(path, *args):
            write(path, *args)
            open(app.sidecar(path), "ab").close()
        app.write_mp3 = write_and_leave_sidecar
        self.addCleanup(setattr, app, "write_mp3", write)
        open(app.sidecar(f"{self.lib}/a.mp3"), "ab").close()              # 저장 전부터 있던 것
        self.assertTrue(self.save("a.mp3", {"title": "x"})["ok"])
        self.assertTrue(self.save("v1.mp3", {"title": "y"})["ok"])
        self.assertTrue(os.path.exists(f"{self.lib}/._a.mp3"))
        self.assertFalse(os.path.exists(f"{self.lib}/._v1.mp3"))

    def test_folder_picker_starts_next_to_the_folder_in_use(self):
        os.makedirs(os.path.join(self.lib, "Albums", "One"))
        albums = os.path.join(self.lib, "Albums")
        def asked(start):
            done = subprocess.CompletedProcess([], 1, "", "")
            with mock.patch.object(app.subprocess, "run", return_value=done) as run:
                app.api_pick_folder({"start": start} if start is not None else {}, b"")
            args = run.call_args.args[0]
            return args[-1] if any("default location" in a for a in args) else None
        self.assertEqual(asked(os.path.join(albums, "One")), albums)          # 형제 폴더가 보이게
        self.assertEqual(asked(os.path.join(albums, "Gone", "Two_aac")), albums)   # 아직 없는 폴더면 있는 곳까지
        self.assertIsNone(asked(None))
        self.assertIsNone(asked("not an absolute path"))

    def test_backup_is_off_unless_asked(self):
        self.make_library()
        self.scan()
        status, res = self.call("/api/save", {"root": self.lib, "items": [{"path": f"{self.lib}/a.mp3", "tags": {"title": "x"}}]})
        self.assertTrue(res["results"][0]["ok"], res)
        self.assertFalse(os.path.exists(f"{self.lib}/.backup"))

    def test_cover_goes_into_mp3_and_m4a_but_not_flac(self):
        self.make_library()
        self.scan()
        status, res = self.call("/api/cover/upload", self.cover)
        self.assertEqual(status, 200, res)
        for rel in ("a.mp3", "l.m4a"):
            self.assertTrue(self.save(rel, {}, cover_id=res["id"])["entry"]["cover"], rel)
        self.assertLessEqual(max(app.jpeg_info(app.get_cover(f"{self.lib}/a.mp3"))[1:]), app.COVER_MAX_PX)
        self.assertFalse(self.save("f.flac", {}, cover_id=res["id"])["ok"])

    def test_backup_follows_a_renamed_file(self):
        self.make_library()
        self.scan()
        first = digest(f"{self.lib}/a.mp3")
        self.save("a.mp3", {"title": "changed"})
        status, res = self.call("/api/rename", {"root": self.lib, "items": [{"path": f"{self.lib}/a.mp3", "base": "renamed"}]})
        self.assertTrue(res["results"][0]["ok"], res)
        self.assertEqual(digest(f"{self.lib}/.backup/renamed.mp3"), first)
        second = digest(f"{self.lib}/v1.mp3")
        self.call("/api/rename", {"root": self.lib, "items": [{"path": f"{self.lib}/v1.mp3", "base": "a"}]})
        self.save("a.mp3", {"title": "changed too"})
        self.assertEqual(digest(f"{self.lib}/.backup/a.mp3"), second)

    def test_rename_never_overwrites(self):
        self.make_library()
        self.scan()
        _, res = self.call("/api/rename", {"root": self.lib, "items": [{"path": f"{self.lib}/a.mp3", "base": "v1"}]})
        self.assertFalse(res["results"][0]["ok"])
        self.assertTrue(os.path.exists(f"{self.lib}/a.mp3"))

    # ---- conversion
    def test_convert_copies_tags_and_cover_and_leaves_originals(self):
        self.make_library()
        self.scan()
        for rel, title in (("f.flac", "Flac song"), ("w.wav", "Wave song"), ("o.ogg", "Ogg song")):
            before = digest(f"{self.lib}/{rel}")
            stem = rel.split(".")[0]
            for preset, ext in (("V0", "mp3"), ("AAC256", "m4a")):
                status, res = self.convert(rel, preset)
                self.assertEqual(status, 200, res)
                dst = f"{self.out}/{stem}.{ext}"
                self.assertEqual(app.read_tags(dst)["title"], title)
                self.assertTrue(app.get_cover(dst), dst)
            self.assertEqual(digest(f"{self.lib}/{rel}"), before)
        self.assertEqual(MP4(f"{self.out}/f.m4a").info.codec, "mp4a.40.2")
        self.assertTrue(self.convert("f.flac")[1]["skipped"])

    def test_every_format_in_the_list_converts(self):
        ffmpeg("-f", "lavfi", "-i", "anoisesrc=d=3:c=pink:a=0.3:r=44100", "-ac", "2", f"{self.lib}/n.flac")
        self.scan()
        with open(os.path.join(os.path.dirname(app.__file__), "index.html"), encoding="utf-8") as f:
            menu = re.search(r'<select id="preset">(.*?)</select>', f.read(), re.S).group(1)
        offered = re.findall(r'value="(\w+)"', menu)
        self.assertEqual(set(offered), set(app.PRESETS) | set(app.AAC_PRESETS))
        rate = {}
        for preset in offered:
            status, res = self.convert("n.flac", preset, out=f"{self.out}/{preset}")
            self.assertEqual(status, 200, res)
            info = (MP4 if preset in app.AAC_PRESETS else MP3)(res["dst"]).info
            self.assertEqual(info.sample_rate, 44100, preset)
            rate[preset] = info.bitrate
        self.assertEqual([round(rate[p] / 1000) for p in ("CBR320", "CBR192", "CBR128")], [320, 192, 128])
        for high, low in (("V0", "V2"), ("V2", "V5"), ("AAC256", "AAC192"), ("AAC192", "AAC128")):
            self.assertGreater(rate[high], rate[low], rate)

    def test_convert_refuses_bad_requests(self):
        self.make_library()
        tone(f"{self.lib}/aac.m4a", "-c:a", "aac")
        with open(f"{self.lib}/bad.flac", "wb") as f:
            f.write(b"not audio")
        self.scan()
        self.assertEqual(self.convert("a.mp3")[0], 400)
        self.assertEqual(self.convert("aac.m4a", "AAC256")[0], 400)
        self.assertEqual(self.convert("f.flac", out="relative")[0], 400)
        self.assertEqual(self.convert("f.flac", out="")[0], 400)
        self.assertEqual(self.convert("bad.flac")[0], 400)
        self.assertEqual([n for n in os.listdir(self.out) if n.endswith(".part")], [])

    def test_same_name_different_extension_converts_both(self):
        tone(f"{self.lib}/s.flac")
        tone(f"{self.lib}/s.wav")
        self.scan()
        self.assertEqual(self.convert("s.wav")[1]["renamed"], "s (wav).mp3")
        res = self.convert("s.flac")[1]
        self.assertNotIn("skipped", res)
        self.assertEqual(res["renamed"], "")
        self.assertEqual(sorted(os.listdir(self.out)), ["s (wav).mp3", "s.mp3"])
        self.assertTrue(self.convert("s.wav")[1]["skipped"])

    def test_finder_opens_only_folders_we_converted_into(self):
        tone(f"{self.lib}/s.flac")
        self.scan()
        opened, real = [], app.subprocess.run

        def fake(cmd, **kw):
            if cmd[0] != "open":
                return real(cmd, **kw)
            opened.append(cmd)
        app.subprocess.run = fake
        try:
            self.assertEqual(self.call("/api/reveal", {"path": self.out})[0], 403)      # 아직 아무것도 안 넣은 폴더
            self.assertEqual(self.convert("s.flac")[0], 200)
            self.assertEqual(self.call("/api/reveal", {"path": self.lib})[0], 403)
            self.assertEqual(self.call("/api/reveal", {"path": self.out})[0], 200)
        finally:
            app.subprocess.run = real
        self.assertEqual(opened, [["open", "-R", os.path.join(os.path.realpath(self.out), "s.mp3")]])

    # ---- safety nets
    def test_a_failed_backup_leaves_no_half_copy(self):
        self.make_library()
        self.scan()
        original, real = digest(f"{self.lib}/a.mp3"), app.shutil.copy2

        def full_disk(src, dst):
            with open(dst, "wb") as f:
                f.write(b"half")
            raise OSError(28, "No space left on device")
        app.shutil.copy2 = full_disk
        try:
            self.assertFalse(self.save("a.mp3", {"title": "x"})["ok"])
        finally:
            app.shutil.copy2 = real
        self.assertEqual(digest(f"{self.lib}/a.mp3"), original)
        self.assertTrue(self.save("a.mp3", {"title": "x"})["ok"])
        self.assertEqual(digest(f"{self.lib}/.backup/a.mp3"), original)

    def test_the_window_hears_about_running_work(self):
        seen, old = [], app.ON_UNSAVED
        app.ON_UNSAVED = lambda n, busy: seen.append((n, busy))
        try:
            self.call("/api/unsaved", {"n": 0, "busy": True})
            self.call("/api/unsaved", {"n": 2})
        finally:
            app.ON_UNSAVED = old
        self.assertEqual(seen, [(0, True), (2, False)])

    # ---- old players
    def test_old_player_fix_rewrites_tags_and_cover_but_not_audio(self):
        self.make_library()
        ffmpeg("-f", "lavfi", "-i", "color=blue:size=900x900", "-frames:v", "1", f"{self.lib}/big.png")
        with open(f"{self.lib}/big.png", "rb") as f:
            png = f.read()
        mp3 = f"{self.lib}/a.mp3"
        t = ID3()
        t.add(TIT2(encoding=3, text=["새 노래"]))
        t.add(APIC(encoding=3, mime="image/png", type=3, desc="", data=png))
        t.save(mp3, v1=2, v2_version=4)
        m = MP4(f"{self.lib}/l.m4a")
        m["covr"] = [MP4Cover(png, imageformat=MP4Cover.FORMAT_PNG)]
        m.save()
        files = self.scan()
        self.assertEqual([files[x]["compat"] for x in ("a.mp3", "l.m4a", "v1.mp3", "f.flac")], [["tags", "cover"], ["cover"], ["tags"], []])
        original, audio = digest(mp3), pcm(mp3)
        for rel in ("a.mp3", "l.m4a", "v1.mp3"):
            res = self.save(rel, {}, fix=True)
            self.assertTrue(res["ok"], res)
            self.assertEqual(res["entry"]["compat"], [], rel)
        self.assertEqual(res["entry"]["tags"]["title"], "Old title")       # ID3v1에만 있던 값은 남는다
        self.assertEqual(ID3(mp3).version[:2], (2, 3))
        self.assertEqual(str(ID3(mp3)["TIT2"]), "새 노래")
        self.assertEqual(max(app.jpeg_info(app.get_cover(mp3))[1:]), app.COVER_MAX_PX)
        self.assertEqual(pcm(mp3), audio)
        self.assertEqual(digest(f"{self.lib}/.backup/a.mp3"), original)
        self.assertEqual(self.save("a.mp3", {"year": "2001"})["entry"]["compat"], [])
        for preset, ext in (("V0", "mp3"), ("AAC256", "m4a")):           # 앱이 만든 결과는 처음부터 규격에 맞는다
            self.assertEqual(self.convert("f.flac", preset)[0], 200)
            self.assertEqual(app.load(f"{self.out}/f.{ext}", self.out)["compat"], [], ext)

    def test_busy_port_falls_back_to_a_free_one(self):
        if "PORT" in os.environ:
            self.skipTest("PORT is set")
        old, app.PORT = app.PORT, self.srv.server_address[1]
        try:
            other = app.make_server()
            self.assertNotEqual(other.server_address[1], app.PORT)
            other.server_close()
        finally:
            app.PORT = old


def toc_plist(starts, leadout, extra_session=False):
    """macOS가 오디오 CD에 넣어 주는 .TOC.plist 모양."""
    tracks = [{"Point": n, "Start Block": s, "Data": False, "Session Number": 1} for n, s in enumerate(starts, 1)]
    sessions = [{"Session Number": 1, "Leadout Block": leadout, "Track Array": tracks}]
    if extra_session:       # CD-Extra: 두 번째 세션의 데이터 트랙
        sessions.append({"Session Number": 2, "Leadout Block": leadout + 20000,
                         "Track Array": [{"Point": len(starts) + 1, "Start Block": leadout + 11400, "Data": True}]})
    return plistlib.dumps({"Sessions": sessions})


class DiscTest(unittest.TestCase):
    def test_disc_id_matches_the_musicbrainz_example(self):
        toc = disc.parse_toc(toc_plist([150, 15363, 32314, 46592, 63414, 80489], 95462))
        self.assertEqual(disc.disc_id(toc), "49HHV7Eb8UKF3aQiNmu1GR8vKTY-")
        self.assertEqual(disc.toc_param(toc), "1 6 95462 150 15363 32314 46592 63414 80489")

    def test_data_session_is_left_out(self):
        toc = disc.parse_toc(toc_plist([150, 14109], 33586, extra_session=True))
        self.assertEqual([t["no"] for t in toc["tracks"]], [1, 2])
        self.assertEqual((toc["last"], toc["leadout"], toc["tracks"][1]["sectors"]), (2, 33586, 33586 - 14109))

    def test_releases_pick_the_matching_disc(self):
        credit = [{"name": "A", "joinphrase": " & "}, {"name": "B"}]
        track = {"position": 1, "title": "Second disc song", "artist-credit": credit}
        data = {"releases": [{"title": "Double", "date": "1999-05-01", "artist-credit": credit, "media": [
            {"position": 1, "track-count": 1, "discs": [{"id": "other"}], "tracks": []},
            {"position": 2, "track-count": 1, "discs": [{"id": "mine"}], "tracks": [track]}]}]}
        r = disc.releases(data, "mine", 1)[0]
        self.assertEqual((r["artist"], r["year"], r["disc"], r["discs"], r["tracks"][0]["title"]),
                         ("A & B", "1999", 2, 2, "Second disc song"))


class RipTest(ServerTest):
    """드라이브 없이: 가짜 CD 볼륨(복사 방식)과 BIN/CUE 디스크 이미지(cd-paranoia)."""
    SECTORS = 300

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        size = 2352 * cls.SECTORS
        noise = random.Random(7).randbytes(size * 3)        # 흔한 반복 음은 지터 보정이 헷갈린다
        cls.pcm = [noise[i * size:(i + 1) * size] for i in range(3)]
        cls.volume = f"{cls.tmp}/Volumes/Audio CD"
        os.makedirs(cls.volume)
        with open(f"{cls.volume}/.TOC.plist", "wb") as f:
            f.write(toc_plist([150 + cls.SECTORS * i for i in range(3)], 150 + cls.SECTORS * 3))
        for n, data in enumerate(cls.pcm, 1):
            subprocess.run(["ffmpeg", "-v", "error", "-f", "s16le", "-ar", "44100", "-ac", "2", "-i", "pipe:0",
                            f"{cls.volume}/{n} Audio Track.aiff"], input=data, check=True)
        with open(f"{cls.tmp}/cd.bin", "wb") as f:
            f.write(noise)
        with open(f"{cls.tmp}/cd.cue", "w") as f:
            f.write('FILE "cd.bin" BINARY\n' + "".join(f"  TRACK 0{n} AUDIO\n    INDEX 01 00:{(n - 1) * 4:02d}:00\n" for n in (1, 2, 3)))
        cls.saved = disc.VOLUMES, disc.device_of, disc.unmount, disc.mount
        disc.VOLUMES, disc.device_of = f"{cls.tmp}/Volumes", lambda volume: f"{cls.tmp}/cd.cue"
        disc.unmount = disc.mount = lambda d: None          # 진짜 diskutil은 부르지 않는다

    @classmethod
    def tearDownClass(cls):
        disc.VOLUMES, disc.device_of, disc.unmount, disc.mount = cls.saved
        super().tearDownClass()

    def rip(self, method, out=None, **extra):
        self.assertEqual(self.call("/api/cd")[0], 200)
        body = {"method": method, "out_dir": self.out if out is None else out,
                "album": {"album": "Night/Ferry", "albumartist": "The Band", "year": "2004-05-01", "genre": "Indie", "disc": ""},
                "tracks": [{"no": 1, "title": "One?", "artist": ""}, {"no": 3, "title": "", "artist": "Guest"}], **extra}
        status, res = self.call("/api/cd/rip", body)
        if status != 200:
            return status, res
        for _ in range(600):
            state = self.call("/api/cd/status")[1]
            if not state["running"]:
                return status, state
            time.sleep(0.1)
        self.fail("rip did not finish")

    def check_rip(self, method):
        cover = self.call("/api/cover/upload", self.cover)[1]["id"]
        status, state = self.rip(method, cover_id=cover)
        self.assertEqual(status, 200, state)
        self.assertEqual([r["ok"] for r in state["results"]], [True, True], state)
        self.assertEqual(state["dir"], f"{self.out}/The Band/Night_Ferry")
        self.assertEqual(sorted(os.listdir(state["dir"])), ["01 One_.m4a", "03 Track 3.m4a"])
        for name, data in (("01 One_.m4a", self.pcm[0]), ("03 Track 3.m4a", self.pcm[2])):
            path = f"{state['dir']}/{name}"
            decoded = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-map", "0:a", "-f", "s16le", "-"],
                                     check=True, capture_output=True).stdout
            self.assertEqual(decoded, data, name)           # 디스크의 샘플과 한 바이트도 다르지 않다
            self.assertEqual(MP4(path).info.codec, "alac")
            self.assertTrue(app.get_cover(path))
        tags = app.read_tags(f"{state['dir']}/03 Track 3.m4a")
        self.assertEqual((tags["artist"], tags["albumartist"], tags["track"], tags["year"]), ("Guest", "The Band", "3", "2004"))
        self.assertEqual([r["skipped"] for r in self.rip(method)[1]["results"]], [True, True])

    def test_disc_is_listed(self):
        res = self.call("/api/cd")[1]
        self.assertEqual([t["length"] for t in res["disc"]["tracks"]], [4.0, 4.0, 4.0])

    def test_copy_rip_is_bit_exact_and_tagged(self):
        self.check_rip("copy")

    @unittest.skipUnless(shutil.which("cd-paranoia"), "cd-paranoia is not installed")
    def test_paranoia_rip_is_bit_exact_and_tagged(self):
        self.check_rip("paranoia")

    def test_lookup_sends_disc_id_and_toc(self):
        self.call("/api/cd")
        seen, real = [], app.http_json
        app.http_json = lambda url, agent=None: seen.append((url, agent)) or {"releases": []}
        try:
            self.assertEqual(self.call("/api/cd/lookup", {})[1], {"releases": []})
        finally:
            app.http_json = real
        self.assertIn("/ws/2/discid/", seen[0][0])
        self.assertIn("toc=1+3+1050+150+450+750", seen[0][0])
        self.assertEqual(seen[0][1], app.MB_AGENT)

    def test_bad_requests(self):
        self.assertEqual(self.rip("copy", out="relative")[0], 400)
        self.assertEqual(self.rip("magic")[0], 400)

    def test_two_unnamed_discs_do_not_hide_each_other(self):
        toc = f"{self.volume}/.TOC.plist"
        shutil.copy(toc, f"{self.tmp}/toc.keep")
        one = {"album": {}, "tracks": [{"no": 1}]}
        try:
            first = self.rip("copy", **one)[1]
            with open(toc, "wb") as f:      # 목차가 다른 두 번째 디스크
                f.write(toc_plist([150, 150 + self.SECTORS], 150 + self.SECTORS * 2))
            second, again = self.rip("copy", **one)[1], self.rip("copy", **one)[1]
        finally:
            shutil.move(f"{self.tmp}/toc.keep", toc)
        base = f"{self.out}/Unknown Artist/Unknown Album"
        self.assertEqual((first["dir"], second["dir"], again["dir"]), (base, base + " (2)", base + " (2)"))
        self.assertEqual([r.get("skipped", False) for s in (first, second, again) for r in s["results"]], [False, False, True])
        path = f"{base}/01 Track 1.m4a"
        disc_id = app.ripped_from(path)
        self.assertTrue(disc_id)
        app.write_easy(path, {"title": "renamed later"})      # 앱에서 태그를 고쳐도 디스크 표시는 남는다
        self.assertEqual(app.ripped_from(path), disc_id)

    def test_stop_kills_the_reader_and_waits(self):
        real = disc.read_track

        def slow(cd, track, wav, method, on_process):
            p = subprocess.Popen(["sleep", "30"])
            on_process(p)
            p.wait()
        disc.read_track = slow
        try:
            self.call("/api/cd")
            body = {"method": "copy", "out_dir": f"{self.tmp}/stopped", "album": {"album": "Stop"}, "tracks": [{"no": 1}, {"no": 2}]}
            self.assertEqual(self.call("/api/cd/rip", body)[0], 200)
            started = time.time()
            app.stop_rip(wait=10)
            self.assertLess(time.time() - started, 5)
            self.assertFalse(app.RIP["running"])
            self.assertEqual(app.RIP["results"], [])
        finally:
            disc.read_track = real

    def test_short_read_is_not_saved(self):
        short = f"{self.volume}/2 Audio Track.aiff"
        shutil.copy(short, f"{self.tmp}/keep.aiff")
        try:
            ffmpeg("-f", "s16le", "-ar", "44100", "-ac", "2", "-i", f"{self.tmp}/cd.bin", "-t", "1", short)
            _, state = self.rip("copy", tracks=[{"no": 2, "title": "Cut"}])
            self.assertFalse(state["results"][0]["ok"], state)
            self.assertFalse(os.path.exists(f"{state['dir']}/02 Cut.m4a"))
        finally:
            shutil.move(f"{self.tmp}/keep.aiff", short)


class MatchTest(unittest.TestCase):
    def test_placeholders(self):
        for s in ("", "1", "Track 01", "트랙 1", "Unknown Artist"):
            self.assertTrue(match.is_placeholder(s), s)
        for s in ("Airbag", "1979", "Track of Time"):
            self.assertFalse(match.is_placeholder(s), s)

    def test_only_agreeing_lengths_are_a_strong_match(self):
        album = {"title": "Blue", "artist": "Band", "tracks": [{"disc": 1, "no": i, "title": f"S{i}", "length": 100 + i} for i in range(1, 7)]}
        files = [{"name": f"{i}.flac", "track": str(i), "title": "", "length": 100 + i} for i in range(1, 7)]
        self.assertEqual(match.score("Band", "Blue", files, album)["confidence"], "strong")
        files[0]["length"] = 300
        self.assertEqual(match.score("Band", "Blue", files, album)["confidence"], "review")


class ScreenTest(unittest.TestCase):
    """화면(JS)의 깨진 글자 판정. node가 있을 때만."""

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_accented_names_are_not_taken_for_garbled_text(self):
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "index.html"), encoding="utf-8") as f:
            code = re.search(r"function fixMoji[\s\S]*?\nfunction suspect[\s\S]*?\n}\n", f.read()).group(0)
        latin = ["Céline Dion", "Mylène Farmer", "Amélie", "São Paulo", "Coração", "Répétition", "être", "Don\x92t Stop", "Die Ärzte"]
        garbled = [s.encode(enc).decode("latin-1") for s, enc in (
            ("아이유", "cp949"), ("좋은 날", "cp949"), ("꿈", "cp949"), ("さくら", "shift_jis"), ("アイス", "shift_jis"), ("地図", "shift_jis"))]
        js = code + f"const s = v => suspect({{title: v}}); console.log(JSON.stringify([{json.dumps(latin)}.map(s), {json.dumps(garbled)}.map(s)]))"
        out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out), [[False] * len(latin), [True] * len(garbled)])


if __name__ == "__main__":
    unittest.main()
