// 화면 문구 (영어 기본, 한국어 선택). 서버가 만드는 메시지는 app.py의 tr()이 담당한다.
const STR = {
en: {
  app: 'RipShelf Converter', root_ph: 'Music folder path, e.g. /Users/me/Music', choose: 'Choose folder…', scan: 'Scan', settings: 'Settings',
  batch_btn: 'Match albums online…', batch_tip: 'Search every album and review the results before applying', find_btn: 'Find info for selection…',
  tools: 'Tools', fix_ko: 'Fix garbled Korean text (CP949)', fix_ja: 'Fix garbled Japanese text (Shift-JIS)', from_name: 'Fill tags from filenames…', rename: 'Rename files from tags…', number: 'Number tracks in order',
  compat: 'Fix for old players', compat_tip: 'Rewrite ID3 tags as v2.3 and convert covers that old players may not show. Applied when you Save.', chip_compat: 'Old-player fix', cover_old: 'Old players may not show this cover (Tools → Fix for old players).', fix_pending: 'Old-player fix, not saved yet',
  compat_marked: '{n} tracks marked (cover: {c}, tag format: {g}). Press Save to apply.', compat_marked_one: '1 track marked (cover: {c}, tag format: {g}). Press Save to apply.', compat_none: 'Nothing here needs fixing for old players.',
  revert_confirm: 'Undo the unsaved changes in {n} tracks?', revert_confirm_one: 'Undo the unsaved changes in 1 track?', busy_drop: 'Wait for the conversion or rip to finish before opening another folder.',
  conv_lossy: '{n} of them are already compressed (AAC or OGG), so converting again lowers quality a little.', conv_lossy_one: '1 of them is already compressed (AAC or OGG), so converting it again lowers quality a little.',
  revert: 'Revert', revert_tip: 'Undo unsaved changes in the selected tracks, or in everything if none of them changed', save_tip: 'Write the changes to the files (⌘S)',
  filter_ph: 'Find a track (⌘F)', no_match: 'No tracks match the search.', edit_hint: 'Select tracks or click an album to edit them together.', mixed: 'Mixed', chip_garbled: 'Garbled', choose_short: 'Choose…', reveal: 'Show in Finder', reveal_failed: 'Could not open Finder: {e}',
  b_apply_none: 'Apply', b_garbled: 'This text looks garbled. Fix it first (Tools menu), or the search may find nothing.', save: 'Save', save_n: 'Save {n} tracks', save_n_one: 'Save 1 track', convert: 'Convert…',
  albums: 'Albums', all_tracks: 'All tracks', n_tracks: '{n} tracks', n_tracks_one: '1 track', chip_nocover: 'No cover', chip_tags: 'Needs tags', chip_edited: 'Edited',
  col_file: 'File', col_title: 'Title', col_artist: 'Artist', col_album: 'Album', col_albumartist: 'Album artist', col_year: 'Year', col_track: '#', col_disc: 'Disc', col_genre: 'Genre', col_format: 'Format', col_cover: 'Art',
  select_all: 'Select all', count: '{n} tracks, {sel} selected',
  empty_title: 'No folder open', empty_body: 'Choose a music folder, or drag one from Finder onto this window.',
  edit_sel: 'Edit selected tracks', apply_filled: 'Apply filled boxes', edit_note: 'Empty boxes are left alone. Press Save to write the changes to the files.',
  cover: 'Album cover (MP3, M4A)', cover_drop: 'Drop an image here or click', cover_tip: 'Drop an image or click. Saved as a baseline JPEG, 500 px at most, so older players can show it.', cover_q: 'Artist album', cover_search: 'Search online', cover_sent: 'The artist and album text is sent to Apple iTunes Search.',
  missing_tools: 'Missing: {list}. Install them with Terminal: brew install ffmpeg lame', no_token: 'This page has no access key. Open the app from RipShelf Converter (or the address it prints).',
  rip_btn: 'Rip CD…', cd_title: 'Rip an audio CD', cd_looking: 'Looking for a disc…', cd_none: 'No audio CD found. Insert a disc, wait for it to appear, then press Check again.', cd_found: '{n} tracks, {time}.', cd_checking: 'Looking the disc up on MusicBrainz…', cd_matched: 'Found on MusicBrainz. Check the names before you rip.', cd_nomatch: 'MusicBrainz does not know this disc. Type the artist and album, then press Search online.', cd_mberr: 'MusicBrainz lookup failed: {e}', cd_failed: 'Could not do that: {e}',
  cd_match: 'Matching releases', cd_usecover: 'Add this cover to the ripped files', cd_nocover: 'No cover yet', cd_find: 'Search online', cd_type_first: 'Type the artist or album first.', cd_artist_ph: 'Artist, if different',
  cd_method: 'Reading', cd_m_paranoia: 'Error correction (cd-paranoia)', cd_m_copy: 'Plain copy (macOS)', cd_need_paranoia: 'For error correction, install it in Terminal: brew install libcdio-paranoia',
  cd_note: 'Saved as lossless ALAC (.m4a). Rips are not compared against other people’s rips, so listen to discs that are scratched.', cd_refresh: 'Check again', cd_go: 'Rip {n} tracks', cd_go_one: 'Rip 1 track', cd_stop: 'Stop', cd_ripping: 'Ripping… this takes a few minutes. Keep the disc in the drive.', cd_reading: 'Reading…', cd_fail: 'Failed', cd_try_copy: 'You can also set Reading to “Plain copy (macOS)” and try again.', cd_finished: '{ok} ripped, {skipped} skipped, {failed} failed.', cd_opened: 'The album is open. Fix tags or the cover, then Save.',
  ready: 'Ready', veil: 'Drop a folder or music files to open them', searching: 'Searching…', no_results: 'No results', close: 'Close', done: 'Done', search: 'Search',
  language: 'Language', backup: 'Back up originals before saving', backup_help: 'Copies go to a hidden .backup folder inside the music folder.',
  suspect: 'This text looks garbled. Use Tools to fix it.', new_cover: 'New cover, not saved yet',
  scanning: 'Scanning…', loaded: 'Loaded {n} tracks.', loaded_one: 'Loaded 1 track.', loaded_bad: 'Loaded {n} tracks. {bad} look garbled (⚠). Fix them from the Tools menu.', scan_failed: 'Scan failed: {e}', pick_failed: 'Could not choose a folder: {e}',
  select_first: 'Select tracks first.', fixed: 'Fixed {n} values in {k} tracks. Check them, then press Save.', fix_none: 'Nothing to fix. Try the other encoding.', numbered: 'Numbered the selected tracks in table order, starting at 1 in each album.',
  applied_n: 'Applied to {n} tracks. Press Save to write them.', applied_n_one: 'Applied to 1 track. Press Save to write it.', reverted: 'Undid the unsaved changes in {n} tracks.', reverted_one: 'Undid the unsaved changes in 1 track.',
  saving: 'Saving {i} of {n}…', saved: 'Saved {n} tracks.', saved_one: 'Saved 1 track.', save_some_failed: 'Saved {n}. {k} failed: {list}', save_failed: 'Save failed: {e}',
  only_images: 'Only image files can be used as a cover.', cover_failed: 'Could not use that image: {e}', cover_need_mp3: 'Select MP3 or M4A tracks first. Covers can only be saved to those.', cover_staged: 'New cover ready for {n} tracks. Press Save to write it.', cover_staged_one: 'New cover ready for 1 track. Press Save to write it.', cover_downloading: 'Downloading cover…', cover_fetch_failed: 'Could not get the cover: {e}', search_failed: 'Search failed: {e}', some_errors: 'A service reported an error: {e}',
  drop_browser: 'Dropping folders works only in the app window. Use “Choose folder…”.', drop_confirm: 'Unsaved changes in {n} tracks will be lost. Load the folder anyway?', drop_confirm_one: 'Unsaved changes in 1 track will be lost. Load the folder anyway?', drop_selected: 'Loaded {n} tracks and selected the {k} you dropped.', drop_note: 'Loaded {n} tracks. {note}',
  find_title: 'Find album info', find_note: 'The search text is sent to Apple iTunes and Deezer. Nothing changes until you press Apply, and files change only when you Save.', find_none: 'No results. Try fewer words, or only the artist or the album.', loading_tracks: 'Loading the track list…', tracks_failed: 'Could not load the track list: {e}',
  head_counts: 'Album has {a} tracks, {b} selected.', warn_count: 'The counts differ, so check the pairs below.', by_order: 'Tracks have no numbers, so they are paired in table order.', no_pair: 'No matching track (skipped)', apply_sel: 'Apply to selected tracks', found_applied: 'Applied album info to {n} tracks.', found_applied_one: 'Applied album info to 1 track.', cover_also: 'The cover is ready too.', cover_not: 'The cover could not be downloaded: {e}.', then_save: 'Check, then press Save.',
  f_title: 'Titles', f_track: 'Track numbers', f_artist: 'Artist', f_album: 'Album', f_albumartist: 'Album artist', f_year: 'Year', f_genre: 'Genre', f_cover: 'Cover (MP3, M4A)',
  ren_title: 'Rename files from tags', ren_pattern: 'Name format', ren_counts: '{n} of {total} tracks will be renamed.', ren_blocked: '{n} cannot be renamed.', ren_unsaved: 'There are unsaved tag changes. Names use the values on screen, but tags are written only when you Save.', ren_same: '(already named this)', ren_empty: '(empty name)', ren_hint: 'Only the file name changes. Characters such as / : * ? " < > | \\ become _.', ren_go: 'Rename', renamed: 'Renamed {n} files.', renamed_one: 'Renamed 1 file.', ren_some_failed: 'Renamed {n}. {k} failed: {list}', ren_failed: 'Rename failed: {e}', preview_failed: 'Preview failed: {e}', pattern_need: 'Use at least one item such as %track% or %title% in the format.',
  from_title: 'Fill tags from filenames', from_pattern: 'Filename format', from_apply: 'Apply to selected tracks', from_done: 'Filled {n} of {k} tracks. Files that do not fit the format were skipped.',
  conv_title: 'Convert', quality: 'Format', q_v0: 'MP3 VBR V0: best quality, about 245 kbps (recommended)', q_v2: 'MP3 VBR V2: about 190 kbps, smaller files', q_320: 'MP3 CBR 320 kbps: constant bitrate', q_aac: 'AAC-LC 256 kbps (.m4a): Apple encoder, constrained VBR', declip: 'Prevent clipping', declip_desc: 'If the result goes over 0 dBFS, lower the volume only as much as needed and encode again', outdir: 'Save to', conv_note: 'Originals stay as they are. A file is skipped if one with the same name is already in the save folder. Tags and cover are copied (ID3v2.3 for MP3, iTunes style for M4A).', start: 'Start',
  conv_count_sel: 'Converting {n} files from your selection. {skip} files are left out.', conv_count_all: 'Converting {n} files in this view. {skip} files are left out.', conv_unsaved: 'Unsaved tag changes will not be in the converted files. Save first.', conv_scan_first: 'Open a folder first.', conv_nothing: 'There are no files to convert. {skip} files are left out.', conv_skipped: 'Skipped (already exists)', conv_scale: 'volume {db} dB to avoid clipping', stopped: 'Stopped', finished: 'Finished', conv_summary: '{done} converted, {skipped} skipped, {failed} failed', conv_status: '{done} converted, {skipped} skipped, {failed} failed. Saved to {dir}',
  b_title: 'Match albums online', b_intro: 'Searches iTunes and Deezer for each album, using artist and album names. Nothing changes until you press Apply, and files change only when you Save.', b_fields: 'Apply', b_fill: 'Only fill what is missing', b_replace: 'Replace existing values', b_skip: 'Skip albums that already have tags and covers',
  b_start: 'Search {n} albums', b_start_one: 'Search 1 album', b_again: 'Search again', b_stop: 'Stop', b_progress: 'Searching {i} of {n}: {name}', b_summary: '{n} searched: {s} matched, {r} to check, {x} not found.', b_slow: 'iTunes allows about 20 requests a minute, so some albums take longer.', b_nothing_to_search: 'No album needs matching. Turn off “Skip albums…” to search all of them.',
  b_ok: 'Match', b_check: 'Check', b_none: 'Not found', b_lengths: '{k} of {n} track lengths agree.', b_changes: 'Will change: {list}.', b_no_changes: 'Nothing to change with these settings.', b_leave: 'Leave this album as it is', b_show: 'Show changes', b_retry_ph: 'Search with other words', b_failed: 'Search failed: {e}', b_waiting: 'Waiting to search', b_working: 'Searching…',
  b_apply: 'Apply to {n} albums', b_apply_one: 'Apply to 1 album', b_covers: 'Adding covers: {i} of {n}…', b_applied: 'Applied to {a} albums, {n} tracks. Check the highlighted cells, then press Save.', b_cover_fail: 'Covers failed for: {list}.',
  ch_title: '{n} titles', ch_track: '{n} track numbers', ch_artist: '{n} artists', ch_album: '{n} album names', ch_albumartist: '{n} album artists', ch_year: '{n} years', ch_disc: '{n} disc numbers', ch_genre: '{n} genres', ch_cover: 'cover on {n} tracks',
},
ko: {
  app: 'RipShelf Converter', root_ph: '음악 폴더 경로 (예: /Users/me/Music/앨범)', choose: '폴더 선택…', scan: '스캔', settings: '설정',
  batch_btn: '앨범 일괄 찾기…', batch_tip: '모든 앨범을 검색하고, 확인한 뒤 적용해요', find_btn: '선택한 곡 정보 찾기…',
  tools: '도구', fix_ko: '깨진 한글 복구 (CP949)', fix_ja: '깨진 일본어 복구 (Shift-JIS)', from_name: '파일명 → 태그…', rename: '태그 → 파일명…', number: '트랙 번호 순서대로',
  compat: '구형 플레이어 호환 정리', compat_tip: 'ID3 태그를 v2.3으로 다시 쓰고, 구형 플레이어에서 안 보일 수 있는 커버를 바꿔요. [저장]할 때 적용돼요.', chip_compat: '호환 정리 필요', cover_old: '구형 플레이어에서 안 보일 수 있는 커버예요 (도구 → 구형 플레이어 호환 정리).', fix_pending: '호환 정리: 저장 대기',
  compat_marked: '{n}곡을 정리 대기로 표시했어요 (커버 {c}, 태그 형식 {g}). [저장]을 누르면 적용돼요.', compat_none: '구형 플레이어 때문에 고칠 것은 없어요.',
  revert_confirm: '저장하지 않은 변경 {n}곡을 모두 되돌릴까요?', busy_drop: '변환·리핑이 끝난 뒤에 다른 폴더를 열 수 있어요.',
  conv_lossy: '이 중 {n}곡은 이미 압축된 파일(AAC·OGG)이라 다시 변환하면 음질이 조금 더 떨어져요.',
  revert: '되돌리기', revert_tip: '저장 안 한 변경 되돌리기: 선택한 곡에 바꾼 것이 있으면 그 곡만, 아니면 전부', save_tip: '바뀐 내용을 파일에 기록 (⌘S)',
  filter_ph: '곡 찾기 (⌘F)', no_match: '검색에 맞는 곡이 없어요.', edit_hint: '곡을 선택하거나 앨범을 누르면 한꺼번에 고칠 수 있어요.', mixed: '여러 값', chip_garbled: '글자 깨짐', choose_short: '선택…', reveal: 'Finder에서 보기', reveal_failed: 'Finder를 열지 못했어요: {e}',
  b_apply_none: '적용', b_garbled: '글자가 깨진 앨범이에요. 먼저 [도구]에서 복구해야 검색이 잘 돼요.', save: '저장', save_n: '저장 ({n}곡)', convert: '변환…',
  albums: '앨범', all_tracks: '모든 곡', n_tracks: '{n}곡', chip_nocover: '커버 없음', chip_tags: '태그 부족', chip_edited: '수정됨',
  col_file: '파일', col_title: '제목', col_artist: '아티스트', col_album: '앨범', col_albumartist: '앨범 아티스트', col_year: '연도', col_track: '#', col_disc: '디스크', col_genre: '장르', col_format: '형식', col_cover: '커버',
  select_all: '모두 선택', count: '{n}곡, 선택 {sel}',
  empty_title: '열린 폴더가 없어요', empty_body: '음악 폴더를 선택하거나, Finder에서 이 창으로 끌어다 놓으세요.',
  edit_sel: '선택한 곡에 일괄 입력', apply_filled: '입력한 값만 적용', edit_note: '비워 둔 칸은 건드리지 않아요. [저장]을 눌러야 파일에 기록돼요.',
  cover: '앨범 커버 (MP3, M4A)', cover_drop: '이미지를 끌어다 놓거나 클릭', cover_tip: '이미지를 끌어다 놓거나 클릭. 구형 플레이어에서도 보이게 베이스라인 JPEG, 장변 최대 500px로 저장해요.', cover_q: '아티스트 앨범', cover_search: '인터넷 검색', cover_sent: '검색어(아티스트·앨범)가 Apple iTunes Search로 전송돼요.',
  missing_tools: '필요한 도구가 없어요: {list}. 터미널에서 설치해 주세요: brew install ffmpeg lame', no_token: '접속 열쇠가 없는 화면이에요. RipShelf Converter 앱(또는 앱이 알려 준 주소)으로 열어 주세요.',
  rip_btn: 'CD 리핑…', cd_title: '오디오 CD 리핑', cd_looking: '디스크를 찾는 중…', cd_none: '오디오 CD가 없어요. 디스크를 넣고 잠시 기다린 뒤 [다시 확인]을 누르세요.', cd_found: '{n}곡, {time}.', cd_checking: 'MusicBrainz에서 디스크를 찾는 중…', cd_matched: 'MusicBrainz에서 찾았어요. 리핑 전에 이름을 확인하세요.', cd_nomatch: 'MusicBrainz에 없는 디스크예요. 아티스트와 앨범을 적고 [인터넷 검색]을 누르세요.', cd_mberr: 'MusicBrainz 조회 실패: {e}', cd_failed: '실패: {e}',
  cd_match: '일치하는 음반', cd_usecover: '리핑한 파일에 이 커버 넣기', cd_nocover: '커버 없음', cd_find: '인터넷 검색', cd_type_first: '아티스트나 앨범을 먼저 적어 주세요.', cd_artist_ph: '아티스트 (다를 때만)',
  cd_method: '읽기 방식', cd_m_paranoia: '오류 보정 (cd-paranoia)', cd_m_copy: '단순 복사 (macOS)', cd_need_paranoia: '오류 보정을 쓰려면 터미널에서 설치하세요: brew install libcdio-paranoia',
  cd_note: '무손실 ALAC(.m4a)로 저장해요. 다른 사람들의 리핑 결과와 비교하는 검증은 하지 않으니, 흠집 있는 디스크는 들어서 확인하세요.', cd_refresh: '다시 확인', cd_go: '{n}곡 리핑', cd_stop: '중단', cd_ripping: '리핑 중… 몇 분 걸려요. 디스크를 빼지 마세요.', cd_reading: '읽는 중…', cd_fail: '실패', cd_try_copy: '읽기 방식을 ‘단순 복사 (macOS)’로 바꿔서 다시 해볼 수도 있어요.', cd_finished: '리핑 {ok}, 건너뜀 {skipped}, 실패 {failed}.', cd_opened: '앨범을 열었어요. 태그나 커버를 고친 뒤 [저장]하세요.',
  ready: '준비됨', veil: '폴더(또는 음악 파일)를 여기에 놓으면 불러와요', searching: '검색 중…', no_results: '결과 없음', close: '닫기', done: '완료', search: '검색',
  language: '언어', backup: '저장 전 원본 백업', backup_help: '음악 폴더 안의 숨김 폴더 .backup에 복사해 둬요.',
  suspect: '글자가 깨져 보여요. [도구]에서 복구할 수 있어요.', new_cover: '새 커버: 저장 대기',
  scanning: '스캔 중…', loaded: '{n}곡을 불러왔어요.', loaded_bad: '{n}곡을 불러왔어요. 글자가 깨진 것 같은 곡이 {bad}개(⚠) 있어요. [도구] 메뉴에서 복구해 보세요.', scan_failed: '스캔 실패: {e}', pick_failed: '폴더 선택 실패: {e}',
  select_first: '먼저 곡을 선택하세요.', fixed: '{k}곡에서 {n}개 항목을 복구했어요. 확인 후 [저장]을 누르세요.', fix_none: '복구할 항목이 없어요. 다른 인코딩을 시도해 보세요.', numbered: '선택한 곡에 표 순서대로, 앨범마다 1번부터 번호를 넣었어요.',
  applied_n: '{n}곡에 적용했어요. [저장]을 눌러 기록하세요.', reverted: '{n}곡의 저장 안 한 변경을 되돌렸어요.',
  saving: '저장 중… {i}/{n}', saved: '{n}곡 저장 완료.', save_some_failed: '{n}곡 저장. 실패 {k}: {list}', save_failed: '저장 실패: {e}',
  only_images: '이미지 파일만 가능해요.', cover_failed: '커버 처리 실패: {e}', cover_need_mp3: '커버를 넣을 MP3나 M4A를 먼저 선택하세요. (커버 저장은 이 두 형식만 지원해요)', cover_staged: '{n}곡에 새 커버를 적용 대기 중이에요. [저장]을 눌러 기록하세요.', cover_downloading: '커버 내려받는 중…', cover_fetch_failed: '커버 가져오기 실패: {e}', search_failed: '검색 실패: {e}', some_errors: '일부 서비스 오류: {e}',
  drop_browser: '폴더 끌어다 놓기는 앱 창에서만 돼요. [폴더 선택…]을 이용해 주세요.', drop_confirm: '저장하지 않은 변경이 {n}곡 있어요. 폴더를 불러오면 사라져요. 계속할까요?', drop_selected: '{n}곡을 불러오고, 끌어다 놓은 {k}곡을 선택했어요.', drop_note: '{n}곡을 불러왔어요. {note}',
  find_title: '앨범 정보 가져오기', find_note: '검색어가 Apple iTunes와 Deezer로 전송돼요. [적용]을 눌러야 화면에 반영되고, 파일은 [저장]해야 바뀌어요.', find_none: '결과가 없어요. 검색어를 줄이거나 아티스트 또는 앨범만 입력해 보세요.', loading_tracks: '곡 목록 불러오는 중…', tracks_failed: '곡 목록을 가져오지 못했어요: {e}',
  head_counts: '앨범 {a}곡 / 선택한 곡 {b}곡.', warn_count: '곡 수가 달라요. 아래 짝이 맞는지 확인하세요.', by_order: '트랙 번호가 없어 표 순서대로 짝지었어요.', no_pair: '짝이 되는 곡 없음 (건너뜀)', apply_sel: '선택한 곡에 적용', found_applied: '{n}곡에 앨범 정보를 적용했어요.', cover_also: '커버도 적용 대기 중이에요.', cover_not: '커버는 가져오지 못했어요: {e}.', then_save: '확인 후 [저장]을 누르세요.',
  f_title: '제목', f_track: '트랙 번호', f_artist: '아티스트', f_album: '앨범', f_albumartist: '앨범 아티스트', f_year: '연도', f_genre: '장르', f_cover: '커버 (MP3, M4A)',
  ren_title: '태그 → 파일명', ren_pattern: '이름 형식', ren_counts: '{total}곡 중 {n}곡의 이름이 바뀌어요.', ren_blocked: '{n}곡은 바꿀 수 없어요.', ren_unsaved: '저장하지 않은 태그 변경이 있어요. 화면의 값으로 이름을 만들지만 태그는 [저장]해야 기록돼요.', ren_same: '(이미 같은 이름)', ren_empty: '(빈 이름)', ren_hint: '파일 이름만 바뀌고 내용은 그대로예요. / : * ? " < > | \\ 같은 금지 문자는 _ 로 바뀌어요.', ren_go: '이름 바꾸기', renamed: '{n}곡의 파일 이름을 바꿨어요.', ren_some_failed: '{n}곡 변경. 실패 {k}: {list}', ren_failed: '이름 바꾸기 실패: {e}', preview_failed: '미리보기 실패: {e}', pattern_need: '형식에 %track% %title% 같은 항목을 넣어 주세요.',
  from_title: '파일명 → 태그', from_pattern: '파일명 형식', from_apply: '선택한 곡에 적용', from_done: '{k}곡 중 {n}곡에 적용했어요. 형식에 맞지 않는 파일은 건너뛰었어요.',
  conv_title: '변환', quality: '형식', q_v0: 'MP3 VBR V0: 최고 음질, 평균 약 245 kbps (권장)', q_v2: 'MP3 VBR V2: 약 190 kbps, 용량 절약', q_320: 'MP3 CBR 320 kbps: 고정 비트레이트', q_aac: 'AAC-LC 256 kbps (.m4a): Apple 인코더, 제한 VBR', declip: '클리핑 방지', declip_desc: '인코딩 후 0 dBFS를 넘으면 필요한 만큼만 볼륨을 낮춰 재인코딩', outdir: '저장 폴더', conv_note: '원본은 그대로 두고, 저장 폴더에 같은 이름의 파일이 이미 있으면 건너뛰어요. 태그와 커버도 함께 옮겨요 (MP3는 ID3v2.3, M4A는 iTunes 방식).', start: '변환 시작',
  conv_count_sel: '선택한 곡 중 {n}곡을 변환해요 ({skip} 파일은 제외).', conv_count_all: '지금 보이는 곡 중 {n}곡을 변환해요 ({skip} 파일은 제외).', conv_unsaved: '저장하지 않은 태그 변경은 변환 결과에 반영되지 않아요. 먼저 [저장]하세요.', conv_scan_first: '먼저 폴더를 여세요.', conv_nothing: '변환할 파일이 없어요 ({skip} 파일은 제외).', conv_skipped: '건너뜀 (이미 있음)', conv_scale: '클리핑 방지로 볼륨 {db} dB', stopped: '중단됨', finished: '완료', conv_summary: '변환 {done}, 건너뜀 {skipped}, 실패 {failed}', conv_status: '변환 {done}, 건너뜀 {skipped}, 실패 {failed} → {dir}',
  b_title: '앨범 일괄 찾기', b_intro: '앨범마다 아티스트·앨범 이름으로 iTunes와 Deezer를 검색해요. [적용]을 눌러야 화면에 반영되고, 파일은 [저장]해야 바뀌어요.', b_fields: '적용할 항목', b_fill: '비어 있는 것만 채우기', b_replace: '기존 값도 바꾸기', b_skip: '태그와 커버가 이미 있는 앨범은 건너뛰기',
  b_start: '앨범 {n}개 검색', b_again: '다시 검색', b_stop: '중단', b_progress: '검색 중 {i}/{n}: {name}', b_summary: '{n}개 검색: 일치 {s}, 확인 필요 {r}, 못 찾음 {x}.', b_slow: 'iTunes는 분당 약 20번만 받아 줘서, 일부 앨범은 더 걸려요.', b_nothing_to_search: '찾을 앨범이 없어요. 전부 검색하려면 [건너뛰기]를 끄세요.',
  b_ok: '일치', b_check: '확인 필요', b_none: '못 찾음', b_lengths: '{n}곡 중 {k}곡의 길이가 맞아요.', b_changes: '바뀌는 것: {list}.', b_no_changes: '지금 설정으로는 바꿀 것이 없어요.', b_leave: '이 앨범은 그대로 두기', b_show: '바뀌는 내용 보기', b_retry_ph: '다른 검색어로 찾기', b_failed: '검색 실패: {e}', b_waiting: '검색 대기', b_working: '검색 중…',
  b_apply: '앨범 {n}개에 적용', b_covers: '커버 넣는 중… {i}/{n}', b_applied: '앨범 {a}개, {n}곡에 적용했어요. 노란 칸을 확인한 뒤 [저장]을 누르세요.', b_cover_fail: '커버를 못 가져온 앨범: {list}.',
  ch_title: '제목 {n}', ch_track: '트랙 번호 {n}', ch_artist: '아티스트 {n}', ch_album: '앨범 {n}', ch_albumartist: '앨범 아티스트 {n}', ch_year: '연도 {n}', ch_disc: '디스크 {n}', ch_genre: '장르 {n}', ch_cover: '커버 {n}곡',
}};

let LANG = localStorage.lang === 'ko' ? 'ko' : 'en';

// t('saved', {n: 3}). n이 1이면 '<key>_one'을 우선 (영어 단수형)
function t(key, vars = {}) {
  const d = STR[LANG], s = (vars.n === 1 && d[key + '_one']) || (d[key] ?? STR.en[key] ?? key);
  return s.replace(/\{(\w+)\}/g, (m, k) => vars[k] ?? m);
}

function applyI18n(root = document) {
  document.documentElement.lang = LANG;
  document.title = t('app');
  root.querySelectorAll('[data-i18n]').forEach(e => { e.textContent = t(e.dataset.i18n); });
  root.querySelectorAll('[data-i18n-ph]').forEach(e => { e.placeholder = t(e.dataset.i18nPh); });
  root.querySelectorAll('[data-i18n-title]').forEach(e => { e.title = t(e.dataset.i18nTitle); if (!e.textContent.trim()) e.setAttribute('aria-label', e.title); });      // 글자가 있는 버튼은 그 글자가 이름
}
