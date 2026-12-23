"""앨범 자동 매칭의 순수 로직: 검색어 만들기 · 곡 짝짓기 · 점수. 네트워크는 app.py가 맡는다. (근거: DESIGN.md)"""
import difflib
import re
import unicodedata
from collections import Counter

GRACE_S = 5     # 같은 음원이면 길이 차가 작다 (실측: Deezer↔iTunes 최대 1.3초)
MAX_S = 30      # 이만큼 어긋나면 길이 점수 0 (beets의 track_length_max와 같음)
UNKNOWN = {"unknown", "untitled", "unknown artist", "unknown album", "unknown title",
           "알 수 없음", "알 수 없는 아티스트", "알 수 없는 앨범"}
FILL_FIELDS = ("title", "artist", "album", "albumartist", "year", "track", "disc", "genre")


def is_placeholder(s):
    """비었거나 '1', '1,2,3', 'Track 01', '트랙 1'처럼 정보가 없는 값."""
    s = (s or "").strip().lower()
    if not s or s in UNKNOWN:
        return True
    rest = re.sub(r"audio ?track|track|트랙", "", unicodedata.normalize("NFC", s))
    return bool(re.fullmatch(r"[\d\s,._#-]*", rest)) and not re.search(r"\d{4}", rest)


def empty_fields(f):
    """'빈 칸만 채우기'에서 덮어써도 되는 항목."""
    return [k for k in FILL_FIELDS
            if (is_placeholder(f.get(k)) if k in ("title", "artist", "album", "albumartist") else not f.get(k))]


def norm(s):
    s = unicodedata.normalize("NFKC", s or "").lower()
    s = re.sub(r"[(\[][^)\]]*(remaster|deluxe|edition|expanded|anniversary|version|bonus)[^)\]]*[)\]]", "", s)
    return "".join(c for c in s if c.isalnum())


def sim(a, b):
    a, b = norm(a), norm(b)
    return difflib.SequenceMatcher(None, a, b).ratio() if a and b else 0.0


def album_sim(mine, theirs):
    """서비스 쪽 이름에 붙는 '[로마자] : 부제'를 떼고도 비교한다 (예: '꽃갈피 [Kkot-Galpi] : A flower bookmark')."""
    bare = re.sub(r"\s*[(\[][^)\]]*[)\]]", "", theirs or "")
    return max(sim(mine, v) for v in (theirs, bare, bare.split(":")[0]))


def from_folder(folder):
    """폴더 이름 → (아티스트, 앨범). 'Artist - 2001 - Album [FLAC]' 같은 꼴을 정리한다."""
    s = unicodedata.normalize("NFC", folder or "")
    s = re.sub(r"\[[^\]]*\]|\((19|20)\d\d\)|\((flac|mp3|alac|320)[^)]*\)", "", s, flags=re.I).strip(" -_.")
    year = r"^(19|20)\d\d\s*[-._]\s*"
    s = re.sub(year, "", s)
    if " - " in s:
        a, b = s.split(" - ", 1)
        return a.strip(), re.sub(year, "", b.strip())
    return "", s


def majority(values):
    """절반 이상이 같은 값이면 그 값. 컴필레이션처럼 제각각이면 빈 값."""
    values = list(values)
    found = Counter(v.strip() for v in values if not is_placeholder(v)).most_common(1)
    return found[0][0] if found and found[0][1] * 2 >= len(values) else ""


def describe(folder, parent, files):
    """(아티스트, 앨범, 검색어 목록). 태그가 우선, 없으면 폴더 이름에서 추측."""
    artist = majority(f.get("albumartist", "") for f in files) or majority(f.get("artist", "") for f in files)
    album = majority(f.get("album", "") for f in files)
    if not (artist and album):
        a, b = from_folder(folder)
        artist, album = artist or a, album or b
    hint = artist or from_folder(parent)[1]     # 상위 폴더 이름은 검색에만 쓰고 점수에는 안 씀 (틀릴 수 있어서)
    queries = [q for q in dict.fromkeys([f"{hint} {album}".strip(), album]) if q]
    return artist, album, queries


def _int(s):
    m = re.match(r"\s*(\d+)", str(s or ""))
    return int(m.group(1)) if m else 0


def file_number(f):
    """(디스크, 트랙). 태그가 우선, 없으면 CD1/CD2 폴더 이름(dirDisc)이나 파일 이름 앞의 숫자('07 …', '1-07 …')."""
    m = re.match(r"\s*(?:(\d)[-.](?=\d\d))?(\d{1,3})(?!\d)", f.get("name", "").split("/")[-1])
    disc = _int(f.get("disc")) or _int(f.get("dirDisc")) or (int(m.group(1)) if m and m.group(1) else 1)
    return disc, _int(f.get("track")) or (int(m.group(2)) if m else 0)


def _natural(s):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", s.lower())]


def pair(files, tracks):
    """files[i]에 대응하는 트랙(없으면 None). 번호가 모두 있고 안 겹치면 번호로, 아니면 파일 이름 순서로."""
    nums = [file_number(f) for f in files]
    if all(n for _, n in nums) and len(set(nums)) == len(nums):
        multi = len({t["disc"] for t in tracks}) > 1
        index = {(t["disc"], t["no"]): t for t in tracks}
        return [index.get((d, n)) or (None if multi else next((t for t in tracks if t["no"] == n), None))
                for d, n in nums]
    out = [None] * len(files)
    order = sorted(range(len(files)), key=lambda i: _natural(files[i].get("name", "")))
    for i, t in zip(order, tracks):
        out[i] = t
    return out


def shortlist(artist, album, n, found):
    """검색 결과 중 곡 목록까지 받아 볼 만한 순서로. 곡 수가 같은 판(edition)을 먼저."""
    return sorted(found, key=lambda c: (album_sim(album, c["title"]) + sim(artist, c["artist"]) + (c.get("tracks") == n),
                                        -abs((c.get("tracks") or 0) - n)), reverse=True)


def score(artist, album, files, cand):
    """후보 앨범 평가 → {pairs, confidence, score, matched_length}. confidence: strong / review / none."""
    n = len(files)
    pairs = pair(files, cand["tracks"])
    matched = [(f, t) for f, t in zip(files, pairs) if t]
    diffs = [abs(f["length"] - t["length"]) for f, t in matched if f.get("length") and t.get("length")]
    close = sum(d <= GRACE_S for d in diffs)
    dur = sum(1 - min(max(d - GRACE_S, 0) / (MAX_S - GRACE_S), 1) for d in diffs) / n
    titles = [sim(f["title"], t["title"]) for f, t in matched if not is_placeholder(f.get("title"))]
    title = sum(titles) / len(titles) if titles else None
    a = sim(artist, cand["artist"]) if artist else None
    b = album_sim(album, cand["title"])
    count_ok = n == len(cand["tracks"])
    same_lengths = close == n
    names_ok = (b >= 0.8 and (a >= 0.8 if a is not None else n >= 4)) or (n >= 6 and (b >= 0.8 or (a or 0) >= 0.8))
    if count_ok and same_lengths and names_ok and (title is None or title >= 0.6):
        confidence = "strong"
    elif b >= 0.6 or ((a or 0) >= 0.8 and close * 2 >= n) or (count_ok and same_lengths and n >= 6):
        confidence = "review"
    else:
        confidence = "none"
    return {"pairs": pairs, "confidence": confidence, "matched_length": close,
            "score": round(3 * b + 3 * (a or 0) + 2 * dur + count_ok + 3 * (title or 0), 3)}


def rank(cand):
    return {"strong": 2, "review": 1, "none": 0}[cand["confidence"]], cand["score"]
