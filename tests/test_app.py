# SPDX-License-Identifier: GPL-3.0-or-later
"""End-to-end tests against the real HTTP handler, with tiny generated audio files.

Run: .venv/bin/python -m unittest discover tests
Needs ffmpeg, ffprobe, lame and macOS afconvert. Nothing goes over the network.
"""
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app                                                  # noqa: E402
import match                                                # noqa: E402
import mutagen                                              # noqa: E402
from mutagen.flac import FLAC, Picture                      # noqa: E402
from mutagen.id3 import APIC, ID3, TIT2, TPE1               # noqa: E402
from mutagen.mp4 import MP4                                 # noqa: E402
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


class AppTest(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
