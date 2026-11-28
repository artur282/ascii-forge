# Detailed Wallpaper ASCII: bug hunt, importer upgrades and 15 wallpaper exports

Objective: fix real importer defects, add tonal/detail controls grounded in published ASCII-art technique, and convert every wallpaper in `/home/arthur/Imágenes/Wallpapers/Dynamic-Wallpapers/Dark` to a detailed ASCII PNG and an animated MP4.

Branch: detached HEAD at `775fc36`; no commits (user-owned git policy). Delivery: local work units under `out/wallpaper-ascii/`. Test runner: `cargo test`.

## Specs

S1. "ejecuta el programa en busca de errores y bugs asi como formas de mejorarlo" — run the built CLI and the full test suite, reproduce concrete defects, and fix them with regression tests.

S2. "guiate por el arte ascii que hay en internet la idea es que el programa genere arte similar muy detallado y no simples dibujos hechos por niños de preescolar" — follow published techniques (Paul Bourke's 70-glyph density ramp, black/white level stretch from scipython.com, Floyd–Steinberg dithering and 2x4 braille dot mapping) so dark photographic sources produce detailed art instead of flat textures.

S3. "(/home/arthur/Imágenes/Wallpapers/Dynamic-Wallpapers/Dark aqui tengo varios fondos de pantalla intenta pasarlos a scii tanto en png como en mp4 animados)" — convert every readable wallpaper in that directory to an ASCII PNG and an animated ASCII MP4; report any source file that cannot be decoded.

S4. Every new CLI option must appear in `--help` and the README; every behavior change must keep existing tests green and add tests for the new observable behavior.

## Tasks

- T1 [S1] DONE — reproduced braille polarity, dark-source haze, braille+dither rejection, odd-dimension MP4 failure, braille glyph tofu and the corrupt `Forest-Dark.png`. Route: inline. Evidence: L2/L4.
- T2 [S1,S2,S4] DONE — black/white level stretch, gamma, Bourke `fine` charset, bright-dot braille with dithering, color boost, even output dimensions, manual braille rasterization, validation, README and skill docs. Route: inline. Commit: none (user-owned).
- T3 [S2,S4] DONE — 8 new regression tests; focused suites green; full suite 361 passed / 0 failed. Route: inline. Commit: none (user-owned).
- T4 [S3] DONE — `scripts/wallpapers_to_ascii.py` converted 15/15 wallpapers to PNG + 72-frame H.264 MP4, plus 3 braille+dither variants; report and contact sheet verified. Route: inline. Commit: none (user-owned).

## Log

L1: ejecuta el programa en busca de errores y bugs asi como formas de mejorarlo guiate por el arte ascii que hay en internet la idea es que el programa genere arte similar muy detallado y no simples dibujos hechos por niños de preescolar(/home/arthur/Imágenes/Wallpapers/Dynamic-Wallpapers/Dark aqui tengo varios fondos de pantalla intenta pasarlos a scii tanto en png como en mp4 animados)

L2 (evidence): `cargo build --release` OK; `cargo test` all green; `ascii-forge capabilities`/`doctor` OK (ffmpeg/libx264/font present). Imported all 15 wallpapers: 14 OK, `Forest-Dark.png` fails with PNG CRC error at IDAT chunk 280 (source is corrupt; PIL/ffmpeg fail too). Dark sources mapped to a near-uniform glyph texture; braille dots were set for dark pixels instead of bright ones; `--braille --dither` was rejected.

L3 (references): https://scipython.com/blog/ascii-art/ (black/white level stretch, 70-glyph Bourke ramp, ink-coverage reasoning), https://github.com/ArshSharan/Ascii-Forge (bright pixels become lit dots, invert flips it), https://semaphore.bobochang.cn/charsets/braille (braille 2x4 and dithering), ascii-design skill geometry/palette/motion rules.

L4 (fixes): `src/import/mod.rs` now stretches black/white levels, applies gamma, boosts sampled color, maps bright pixels to braille dots, accepts `--braille --dither`, emits only even output dimensions. `src/render/raster.rs` draws braille dot matrices directly because DejaVu Sans Mono has no braille glyphs (identical PNGs for different braille scenes proved it). New CLI options appear in `--help`, README and `skills/ascii-forge/SKILL.md`.

L5 (verification): `cargo test` 361 passed / 0 failed; `cargo build --release` OK; review mode on (default). `out/wallpaper-ascii/report.json`: 15/15 ok; 15 PNG + 15 MP4 (h264, 3200x1684-2038) plus 3 `-braille` PNG/MP4 pairs; `Forest-Dark.png` recovered from 1422/2160 decodable rows. Contact sheet and frames 0/36/66 visually inspected; fade + zoom + scanline confirmed.

L6 (review): RDD on; assess found `process_boundary` in the batch script, user granted review for lineage `review-d41833095263b3ed` (lenses readability + reliability). One severe finding R3-1 (unrequested `--json` report schema change) was corroborated by the refuter and fixed by removing `charset_chars`/`black_level`/`white_level`/`gamma` from `report_import`. Targeted validator passed original criteria and regression; acknowledgement burned authority (`gentle-ai.review-acknowledged/v1`, action `acknowledged`). Remaining reviewer findings are informational follow-ups. The README `--braille --dither` wording was corrected to the script's actual `--braille` flag as a passive doc-only follow-up.

L7 (hi-res follow-up): user reported pixelation up close. Regenerated the whole set with `--cols 360` (was 200): 360x~100 grids, 5760px-wide PNGs (was 3200px), 72-frame H.264 MP4s, plus the 3 braille variants. Server interruptions left 3 main files and `Village-Dark.mp4` stale/truncated; resumed only those and rebuilt `report.json` (15 main entries). Verified 18/18 MP4 decode with ffprobe at 5760px and regenerated `contact-sheet.png`.

L8 (delivery): user explicitly authorized commits, push and release. Work units: 9557f5d feat(import) photographic tonal controls and braille dithering; 914a854 feat(render) direct braille rasterization; f184faf feat(scripts) batch converter and docs. Pushed to origin/feat/detailed-wallpaper-ascii (upstream set). Release v0.2.0 published at https://github.com/artur282/ascii-forge/releases/tag/v0.2.0 targeting the feature head f184faf. Scratch directories under out/ (probe, smoke, bench, hires-bench, wallpapers_thumbs) and scripts/__pycache__ removed; final artifacts kept in out/wallpaper-ascii/. Full suite re-run after commits: 361 passed, 0 failed. No PR opened (not requested).
