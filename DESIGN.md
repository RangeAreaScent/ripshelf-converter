# 설계서 — RipShelf Converter (음악 변환·태그·커버 관리 앱)

대상: macOS, 로컬 실행. 주 용도는 ALAC(CD 리핑) 등 무손실 → MP3 또는 AAC(.m4a) 변환, 오래된 MP3 태그 정리, 앨범커버 연결. 재생 대상은 Sony NWZ-A728(2009)급 구형 플레이어.

## 1. 구성
- Python 3.11 + `mutagen`(태그) + `ffmpeg`(디코딩) + `lame` CLI 3.100(MP3) · macOS 내장 `afconvert`(AAC). 로컬 웹 UI.
- 원본 파일은 변환 중 절대 수정하지 않는다. 출력은 별도 폴더, 기존 파일은 덮어쓰지 않는다.
- 태그 편집은 쓰기 전에 화면에서 미리보기하고, 저장 시 `.backup/`에 원본을 복사한다.

## 2. 변환 파이프라인 (음질 우선)
```
원본(ALAC/FLAC/WAV/…)
  └ ffmpeg 디코딩 → WAV 파이프 (원본 비트심도 유지: ≤16bit는 s16, 그 이상은 s24)
       └ [샘플레이트가 32/44.1/48k가 아니면 44.1k로 리샘플 (swr)]
            └ lame -V0  (LAME 공식 CLI, LAME/Xing 헤더 기록)
                 └ 검증: 디코딩해서 샘플 수·피크 확인
                      └ 피크 > 0 dBFS 이면 --scale 로 최소한만 줄여 재인코딩 (최대 3회)
                           └ mutagen: ID3v2.3 · UTF-16 · v1 제거 · 커버 삽입
```

AAC(.m4a) 경로 (2026-12-21 추가)
```
원본(ALAC/FLAC/WAV/OGG)
  └ ffmpeg 디코딩 → [44.1/48k가 아니면 44.1k 리샘플] → 임시 WAV(s24)
       └ afconvert -f m4af -d aac -s 2(제한 VBR) -b 256000 -q 127
            └ 같은 검증(길이·피크), 넘으면 ffmpeg volume으로 줄여 재인코딩
                 └ mutagen: iTunes 방식 MP4 태그 + covr(JPEG). 갭리스 정보(iTunSMPB)는 그대로 둔다
```
- **Apple 인코더를 `afconvert`로 직접 쓴다.** 같은 인코더라도 ffmpeg `aac_at`을 거치면 갭리스 정보의 곡 길이가 원본보다 661 샘플 길었고 `moov`가 파일 끝에 놓였다. `afconvert`는 시험한 16가지 길이 모두에서 유효 샘플 수가 원본과 일치했고 `moov`가 앞에 온다(로컬 실측). ffmpeg로 디코딩하면 끝에 최대 988 샘플의 꼬리가 남지만 길이 검사 허용치(0.05초) 안이다.
- 제한 VBR 256 kbps: [A728 매뉴얼](https://www.manualowl.com/m/Sony/NWZ-A728/Manual/71852?page=126)의 AAC-LC 범위(16~320 kbps, VBR 지원) 안이고, [Apple TN2271](https://developer.apple.com/library/archive/technotes/tn2271/_index.html)이 VBR과 ABR의 절충안으로 권한다. True VBR보다 구형 기기에 낫다는 근거는 찾지 못했다.
- 32 kHz는 256 kbps 설정을 `afconvert`가 거부해서(실측) 44.1k로 리샘플한다.
- MP3·AAC 원본은 AAC로 다시 압축하지 않는다(손실 → 손실). OGG는 A728이 재생하지 못하므로 허용.
- MP4의 트랙·디스크 번호는 숫자만 저장되므로 `A1` 같은 값은 비운다.

## 3. 결정과 근거
| 결정 | 이유 | 근거 |
|---|---|---|
| 인코더는 `lame` CLI 직접 사용 (ffmpeg 내장 libmp3lame 아님) | ffmpeg 래퍼는 알고리즘 품질 기본값이 lame CLI와 다르고(5 vs 3), VBR 헤더도 다르게 기록된다는 이슈가 있음. 이 Mac의 `lame --longhelp`로 기본 `-q 3` 확인 | [ffmpeg #3967](https://trac.ffmpeg.org/ticket/3967), [#8763](https://trac.ffmpeg.org/ticket/8763), 로컬 실측 |
| 기본 프리셋 `-V0` (평균 약 230~245 kbps). `-V2`, `CBR 320`은 옵션 | Hydrogenaudio가 `-V0`~`-V3`을 "보통 투명(transparent)"으로, `-b 320`을 대안으로 권장. 추가 `-q` 지정은 하지 않음(가장 많이 검증된 기본 경로) | [HA wiki: LAME](https://wiki.hydrogenaudio.org/index.php/LAME), [HA 토론](https://hydrogenaud.io/index.php/topic,100256.0.html) |
| ALAC 디코딩은 ffmpeg | 16bit/44.1k 샘플로 원본 WAV와 디코딩 PCM의 md5가 완전히 일치 | 로컬 실측 (무손실 확인) |
| 게인·노멀라이즈·EQ는 기본으로 하지 않음 | 음질 변형 최소화. 단, 아래 클리핑 방지는 예외 | — |
| 샘플레이트 유지 (32/44.1/48k), 그 외는 44.1k로 리샘플 | A728 지원 샘플레이트가 32/44.1/48k. **CD 리핑(44.1k)은 리샘플러가 아예 동작하지 않음.** 리샘플 대상은 88.2k/96k 이상 하이레조뿐 | [A728 매뉴얼](https://www.manualowl.com/m/Sony/NWZ-A728/Manual/71852?page=126), [ffmpeg resampler](https://www.ffmpeg.org/ffmpeg-resampler.html) |
| 리샘플은 swr `aresample=44100:filter_size=128` (추가 설치 없음) | swr 기본값(32)은 20kHz에서 -1.28dB, 22.5kHz 이상 신호가 접혀 들어오는 것(alias) 차단이 -14dB로 약함. 128로 올리면 20kHz까지 평탄(0.00dB), alias 차단 약 -95dB 이하. **LAME `-V0`은 로우패스가 꺼져 있어서**(이 Mac의 LAME 3.100 출력: V0 disabled, V2 18.7~19.2kHz, CBR320 20.1~20.6kHz) 리샘플러 잔여물이 MP3에 그대로 남으므로 리샘플러 품질이 실제로 중요. (웹 자료는 V0 로우패스를 22.1kHz 또는 20.5kHz로 서로 다르게 적어 근거로 쓰지 않음.) soxr은 이 Mac의 ffmpeg에 없고 설치할 수는 있으나(비공식 tap 또는 `pip install soxr`) 보류. 리샘플 후 피크가 오를 수 있어 클리핑 검증은 항상 최종 MP3 기준. 어느 쪽도 청감 테스트는 없음 | [swr/soxr 측정 블로그](https://www.lukaswojcik.com/blog/en/music-production/sample-rate-conversion-48-44-1-khz-aliasing-peaks-swr-soxr-measured/), [FFmpeg soxr 논의](https://patchwork.ffmpeg.org/comment/9036/), 로컬 실측(블로그 수치 그대로 재현) |
| **클리핑 방지(기본 켬, 끌 수 있음)** | 눌린 마스터는 인코딩 후 디코더에서 0 dBFS를 넘는다. 실측: 피크 0 dBFS 소스를 V0로 인코딩하면 +1.3~+3.5 dBFS, V2는 +3.2~+4.8, CBR 320도 +2.1~+3.9. 대부분의 디코더(특히 고정소수점 하드웨어)는 여기서 잘라낸다. 인코딩 후 피크를 재서 넘을 때만 필요한 만큼 `--scale` | [iZotope](https://www.izotope.com/en/learn/avoid-artifacts-with-clip-free-compression-in-rx-7), [LAME 클리핑 글](https://libmp3lame.web.app/article/prevent-audio-clipping-in-libmp3lame-mp3-encoding)(비공식), 로컬 실측 |
| 파이프(WAV 길이 미상) 입력 OK | 8초 테스트에서 디코딩 샘플 수가 원본과 정확히 일치, 정렬 오프셋 0 샘플 (갭리스 헤더 정상) | 로컬 실측 |
| 변환 후 검증 | 샘플레이트/채널/샘플 수/디코딩 피크 확인, 실패하면 출력 파일 삭제 | — |

## 4. 태그·커버 (구형 플레이어 호환)
- ID3v2.3, UTF-16 텍스트, ID3v1 제거. Sony 커뮤니티에서 "v2.4 → v2.3 변환 + v1 제거 후 커버가 나왔다"는 보고가 가장 많음(비공식).
- 커버: 베이스라인 JPEG(프로그레시브 금지), 장변 최대 500px, `APIC` 타입 3(Front cover) 한 장만. 프로그레시브 JPEG가 안 나온다는 보고가 있고, 크기 제한은 **확인된 공식 스펙이 없음**.
- `.m4a`(AAC·ALAC) 커버는 `covr`에 같은 규격의 JPEG로 저장한다. FLAC·OGG 커버 저장은 지원하지 않는다.
- 한글 깨짐 복구: Latin-1로 잘못 해석된 CP949/Shift-JIS 태그를 다시 디코딩. 적용 전 화면에서 미리보기.

## 5. 아직 확인되지 않은 것 (정직하게)
1. **A728이 커버를 실제로 표시하는 조건**: 공식 문서에 없음. Sony는 다른 모델에서 "Finder/탐색기로 복사하면 커버가 안 나올 수 있고 Media Go/iTunes 등록을 권장"한다고 안내. A728은 앨범 1장으로 직접 테스트해야 함.
2. **청감 검증(ABX)은 하지 못했다.** V0의 투명성은 Hydrogenaudio 커뮤니티 합의에 기대고 있고, 이 Mac에서 측정한 건 길이/정렬/클리핑/무손실 디코딩까지다.
3. 한글 태그가 A728 화면에서 정상 표시되는지(UTF-16 v2.3) 실기기 확인 필요.
4. **AAC(.m4a)를 A728이 재생하고 태그·커버를 표시하는지** 실기기 확인 필요. 청감 비교도 하지 않았다.

## 6. 만들 기능 (v1) — 구현됨
폴더 스캔 → 태그 표/일괄 편집 → 한글 깨짐 복구 → 파일명→태그 → 커버(파일 드롭/iTunes 검색) → MP3/AAC 변환(위 파이프라인).
노멀라이즈, 갭리스 편집은 v1 제외 (CD 리핑은 8장에서 추가). 설치: `bash setup.command`, 실행: `RipShelf Converter.app` 또는 `run.command`.

구현 중 확인된 것
- 태그 쓰기: `ID3(path)`는 v2가 없으면 ID3v1을 읽고, v2.3 저장 시 UTF-8 프레임은 자동으로 UTF-16이 된다(mutagen 소스 확인). 단 `update_to_v23()`을 불러야 연도가 TYER로 기록된다. 바꾸지 않은 프레임은 원래 인코딩 그대로 둔다(깨진 latin-1 바이트를 UTF-16으로 굳히지 않기 위해).
- 커버 검색: iTunes Search API의 `country=KR`은 모든 검색어에서 빈 결과를 돌려줘서(직접 호출로 확인) `US` 스토어를 쓴다. 한국 가수와 한글 검색어도 잘 찾아진다. 600x600 이미지는 500px 베이스라인 JPEG로 변환해 넣는다.
- 인증서: python.org 맥 파이썬에는 루트 인증서가 없어 `certifi`를 쓴다(검증을 끄지 않음).
- MP3 → MP3 변환은 음질 손실만 생겨 막아 두었다. 변환은 디스크의 태그를 읽으므로 먼저 [저장]해야 한다.

앨범 정보 가져오기 / 태그 → 파일명
- CD 리핑 때 정보를 못 받아 제목이 `1, 2, 3`, 파일명이 `트랙 1`인 경우를 위해 추가. iTunes Search API(`lookup?id=…&entity=song`)와 Deezer 공개 API(`album/{id}/tracks`)를 함께 검색하고, 둘 다 키가 필요 없다. 실측(Radiohead – OK Computer): 두 서비스 모두 1번 Airbag부터 12곡, 연도·커버 URL 반환. 옛 한국 앨범은 커버리지가 들쭉날쭉(예: 김건모 '잘못된 만남'은 노래방 버전만 검색됨)이라 자동 적용하지 않고 후보를 보여 준다.
- 흐름: 곡 선택 → 후보 선택 → 미리보기(파일↔곡 짝) → 체크한 항목만 화면에 적용 → [저장]. 트랙 번호가 모두 있으면 (디스크, 번호)로, 없으면 표 순서대로 짝짓는다. 장르는 기본 해제.
- MusicBrainz는 1초 1회 제한과 연락처가 든 User-Agent가 필요하고 실측에서 503(서버 혼잡)이 반복돼 이번에는 쓰지 않았다. 필요하면 추후 추가 후보.
- 태그 → 파일명: `%track%`은 두 자리(01), 금지 문자(`/ : * ? " < > | \`)는 `_`, 같은 폴더 안에서만 이름 변경. 항상 미리보기(서버 dry-run으로 겹침/기존 파일 확인) 후 확인해야 바뀐다. 화면의 값 기준이라 태그는 [저장]해야 기록된다.
- 개인정보: 검색어(아티스트·앨범)만 Apple·Deezer로 전송되며 대화상자에 안내한다. 커버 이미지 주소는 `*.mzstatic.com`, `*.dzcdn.net`만 허용.

드래그로 곡 선택 / Finder에서 끌어다 놓기
- 표에서 칸 밖(체크박스·파일명·형식 칸)을 누른 채 끌면 지나간 줄이 선택된다. 시작한 줄이 선택 안 된 상태면 선택, 선택된 상태면 해제(체크박스 목록의 페인트 방식). 칸 안(입력창)을 누르면 평소처럼 편집. 표 위/아래 끝으로 가져가면 자동 스크롤. 한 번 클릭은 그 줄 토글.
- Finder에서 폴더/파일을 창으로 끌어다 놓으면 불러온다. 웹 표준 drop 이벤트는 보안상 경로를 주지 않으므로 pywebview의 DOM 이벤트(`pywebviewFullPath`)를 쓴다. 폴더는 pywebview가 (부모 폴더 이름, 경로)로 기록해 이름이 맞지 않아 경로가 안 붙을 수 있어(소스 확인), 그 경우 이번 드롭 개수만큼 기록된 경로를 꺼내 쓴다(`app.py`의 `on_drop`). 폴더는 한 번에 하나, 파일만 놓으면 같은 폴더를 열고 그 파일만 선택, 저장 안 한 변경이 있으면 확인을 묻는다.
- 커버 영역에 이미지를 놓는 기존 동작은 그대로(`stopPropagation`으로 폴더 불러오기와 분리). 브라우저 모드(`--browser`)에서는 경로를 알 수 없어 폴더 끌어다 놓기가 안 되고 안내만 나온다.
- 검증: 실제 마우스 드래그(위/아래/해제/체크박스/자동 스크롤)는 브라우저에서, 드롭 처리 경로는 앱 창에서 pywebview 내부 기록을 재현해 시험했다. **미확인: 사람이 Finder에서 진짜로 끌어다 놓는 경우** (WKWebView가 폴더 드롭 때 어떤 이벤트를 주는지). 실패하면 `~/Library/Logs/RipShelfConverter.log`의 `드롭:` 줄로 원인을 볼 수 있다.

언어·설정·화면 구성
- 화면 문구는 **영어가 기본**, [Settings]에서 한국어로 바꾼다. 문구는 `i18n.js`(두 언어의 키가 같아야 함), 서버가 만드는 오류·확인창 문구는 `app.py`의 `tr(en, ko)`. 화면이 요청마다 `X-Lang` 헤더로 언어를 알려 주고, 선택은 `localStorage`에 남는다.
- 설정: 언어, 저장 전 원본 백업(기본 켬, 툴바에서 설정으로 이동).
- 화면: 왼쪽 앨범 목록(커버 썸네일, 커버가 없으면 빈 CD 모양, `No cover`/`Needs tags`/`Edited` 표시) · 가운데 곡 표 · 오른쪽 편집 패널. 앨범을 누르면 그 곡들만 보이고 선택된다. 선택 대상 작업은 **화면에 보이는 곡**에만 적용된다. 덜 쓰는 편집 도구는 [Tools] 메뉴.
- 앨범 묶기: 폴더 단위. `CD1`/`Disc 2` 하위 폴더는 상위로 합치고, 한 폴더에 앨범 태그가 여러 개면 나눈다.

여러 앨범 일괄 찾기 (`match.py`, `/api/album/match`)
- 흐름: 앨범마다 검색 → 검토 화면(지금 커버 → 새 커버, 바뀌는 내용) → 체크한 앨범만 화면에 적용 → [저장]. 파일을 바로 덮어쓰지 않는다. 기본은 **비어 있는 것만 채우기**(`1`, `트랙 1`, `Track 01`, `Unknown Artist` 같은 값은 빈 것으로 봄), `Replace existing values`는 선택. 태그·커버가 이미 있는 앨범은 기본으로 건너뛴다.
- 검색어: 태그의 아티스트·앨범 → 없으면 폴더 이름(`Artist - Album`, 연도·`[FLAC]` 제거). 상위 폴더 이름은 검색에만 쓰고 점수에는 쓰지 않는다.
- 판정: 곡 수와 **곡 길이**가 핵심 근거다. `Match`(미리 체크)는 곡 수가 같고 모든 곡의 길이 차가 5초 이내이며 이름도 맞을 때만. 그 밖의 가능성은 `Check`(체크 안 함), 없으면 `Not found`(다른 검색어로 재검색). 실측한 Deezer↔iTunes 길이 차는 같은 음반에서 최대 1.3초. 점수 구성은 [beets의 기본 설정](https://github.com/beetbox/beets/blob/master/beets/config_default.yaml)(아티스트·앨범·곡 제목·길이 가중, `track_length_max: 30`)을 참고해 단순화했다. 유예는 beets(10초)보다 엄격한 5초.
- 요청 제한: iTunes는 [공식 문서](https://performance-partners.apple.com/resources/documentation/itunes-store-web-service-search-api/)상 분당 약 20회, Deezer는 5초 50회(비공식 자료). 서버가 그 아래로 기다리며, Deezer를 먼저 쓰고 확실하지 않을 때만 iTunes를 조회한다. 같은 조회는 앱을 켜 둔 동안 다시 보내지 않는다.
- 알려진 한계: 연도는 찾은 **판(edition)의 발매 연도**라 리마스터면 원래 연도와 다르다(예: Nevermind → 2011). 한국 앨범은 서비스 쪽 이름에 로마자가 붙거나 수록이 빠져 `Check`/`Not found`가 될 수 있다. 커버는 MP3와 M4A에만 저장한다.
- 검증(2026-12-21): 순수 로직 단위 시험, 실제 서비스 8가지 경우(태그 있음/없음, 폴더명만, CD1·CD2, 일부 곡만, 없는 앨범, 길이 불일치), 공개 앨범 길이의 무음 파일 82개로 브라우저와 앱 창에서 검색→적용→저장→파일 재확인. **미확인: 실제 음악 라이브러리, 수십 장 규모에서의 소요 시간, A728 실기기.**

앱 창 (브라우저 대신)
- `pywebview`(macOS WKWebView)로 독립 창에서 실행한다. 기본이 창 모드이고, `--browser`는 브라우저, `NO_BROWSER=1`은 서버만(테스트/미리보기). pywebview가 없으면 브라우저로 대신한다.
- 실제 창에서 점검: 한글 복구용 `TextDecoder('euc-kr')`, `<dialog>`, 스캔 동작, `localStorage` 유지(`private_mode=False`로 두 번째 실행에서도 값이 남음)를 확인했다.
- 창을 닫을 때 저장하지 않은 변경이 있으면 확인창을 띄운다(브라우저의 beforeunload 대체). **닫는 순간(`closing` 이벤트)에는 `evaluate_js`를 부르면 안 된다**: 이 이벤트는 메인 스레드에서 실행되고 `evaluate_js`는 메인 스레드를 기다려서 서로 멈춘다(2026-12-21까지 있던 버그: 닫기/⌘Q 때 앱이 멈춤). 지금은 화면이 저장 안 한 곡 수를 `/api/unsaved`로 미리 알려 주고, pywebview의 `confirm_close` 기본 확인창을 쓴다. 닫기 시험은 반드시 메인 스레드 경로(`performClose_`, `terminate_`)로 한다.
- `RipShelf Converter.app`은 `setup.command`가 만드는 얇은 래퍼다. 자기 위치에서 프로젝트 폴더를 찾으므로 폴더째 옮겨도 되지만 .app만 밖으로 옮기면 안 된다(안내창이 뜬다). 프로세스는 Python.app으로 등록되므로 앱 이름은 `NSBundle`로, Dock 아이콘은 실행 중에 `icon.icns`로 바꿔 넣는다. 로그: `~/Library/Logs/RipShelfConverter.log`. 아이콘은 글꼴 글리프 없이 직접 그린 도형이다.
- Dock 아이콘 표시는 사용자가 확인했다. 미확인: 이미지를 Finder에서 커버 영역으로 끌어다 놓기, 닫기 확인창의 버튼을 사람이 직접 누르는 것(빨간 버튼·⌘Q 경로, 문구, 취소 시 유지는 시험함). 파일 선택창(`<input type=file>`)은 pywebview가 지원한다는 문서만 확인했다.

## 7. 공개 전 안정화 (2026-12-23)
- **접속 열쇠**: 파일을 고치는 로컬 서버라서, 실행할 때마다 만든 임의의 열쇠가 있어야 `/api/*`를 쓸 수 있다. 열쇠는 창 주소의 `#` 뒤에 붙여 넘기고, 화면은 `X-Token` 헤더(이미지는 `?t=`)로 보낸다. 다른 웹페이지의 GET 요청(Origin 헤더가 없음)과 같은 Mac의 다른 계정도 막는다. Host/Origin 검사는 그대로 둔다.
- 8765 포트를 이미 쓰고 있으면 빈 포트로 연다(전에는 조용히 종료). 이때 설정은 주소별 저장이라 기본값으로 보인다.
- 고친 문제: 저장 안 한 변경이 있는데 [스캔]/[폴더 선택]을 누르면 묻지 않고 버림 · 변환 창을 닫았다 다시 열면 변환이 두 개 동시에 돌 수 있음 · 저장 폴더가 빈 값/상대 경로면 앱 폴더에 씀 · 이름을 바꾼 뒤 같은 이름이 된 다른 파일은 원본이 백업되지 않음(이제 백업이 파일을 따라 옮겨감) · WAV의 태그·커버와 OGG 커버가 변환에서 빠짐 · 읽기 전용 형식이 도구에 의해 '수정됨'이 됨 · 저장 중 입력이 덮어써짐 · ffmpeg/lame이 없어도 앱 화면에는 안내가 없음.
- 회귀 시험: `tests/test_app.py` (실제 HTTP 처리기 + 생성한 작은 음원, 네트워크 없음).
- 라이선스 GPL-3.0-or-later: 태그 처리에 쓰는 mutagen이 GPL-2.0-or-later다.
- 주의: iTunes Search API의 앨범아트는 약관상 스토어 홍보 용도다. README에 알려 두었다.

## 8. CD 리핑 (2026-12-23)
흐름: 디스크 읽기 → MusicBrainz로 식별 → 이름·커버 확인 → ALAC(.m4a)로 저장 → 저장한 앨범 열기. 코드는 `disc.py`(읽기·식별)와 `app.py`의 'CD 리핑' 부분.

| 결정 | 이유 | 근거 |
|---|---|---|
| 목차는 볼륨의 `.TOC.plist`에서 읽는다. 블록 번호에 150 프레임이 이미 포함돼 있고, 두 번째 세션(CD-Extra의 데이터)은 버린다 | 드라이브를 직접 열지 않아도 된다 | [amped](https://github.com/hanskokx/amped/pull/149), [tune-server](https://github.com/renesenses/tune-server-rust/pull/5052) |
| 식별은 MusicBrainz 디스크 ID + `toc=` 근사 검색. 초당 1회, User-Agent에 저장소 주소 | 키가 필요 없고 연락처를 요구한다 | [디스크 ID 계산](https://musicbrainz.org/doc/Disc_ID_Calculation), [API](https://musicbrainz.org/doc/MusicBrainz_API). 문서의 예시 음반으로 ID와 실제 응답 확인 |
| 읽기 기본은 `cd-paranoia -X` (못 읽은 부분이 있으면 실패). 장치는 `/dev/rdiskN`, 읽는 동안 마운트 해제 | libcdio macOS 드라이버는 `r`을 떼고 IOKit에서 찾는다 | [osx.c](https://github.com/libcdio/libcdio/blob/master/lib/driver/osx.c) |
| 대체 방식: macOS가 보여 주는 AIFF를 복사 | cd-paranoia가 없거나 드라이브에서 안 될 때 | — |
| 읽은 길이가 목차와 다르면 저장하지 않음 | 잘린 파일 방지 | — |
| AccurateRip·두 번 읽기 비교 없음, 드라이브 읽기 오프셋 보정 없음 | AccurateRip DB는 [사전 동의](http://www.accuraterip.com/3rdparty-access.htm)가 필요. 검증은 이번 범위에서 뺌 | — |

**실제 드라이브로는 아직 시험하지 않았다.** 확인한 것: BIN/CUE 디스크 이미지를 cd-paranoia로, 가짜 CD 볼륨을 복사 방식으로 읽어 샘플이 원본과 바이트 단위로 같은지, 태그·커버, 중단·종료 때 읽기 프로세스가 끝나고 다시 마운트하는지. 드라이브를 연결하면 확인할 것: `.TOC.plist` 모양, 마운트 해제와 `/dev/rdiskN` 읽기, 읽기 속도.
