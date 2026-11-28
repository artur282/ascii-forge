#!/usr/bin/env python3
"""Convert dark wallpapers into detailed ASCII PNGs and animated ASCII MP4s.

The pipeline is the public ascii-forge CLI: import -> scene -> render. Animated
scenes add a slow zoom keyframe track and a bounded scanline effect; all glyph
work still happens through the same renderer as the still image.
"""

from __future__ import annotations

import argparse
import json
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path

DEFAULT_SOURCE = Path("/home/arthur/Imágenes/Wallpapers/Dynamic-Wallpapers/Dark")
DEFAULT_OUT = Path("out/wallpaper-ascii")
DEFAULT_CLI = Path("target/release/ascii-forge")


def run(command: list[str]) -> dict:
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(
            f"{' '.join(str(part) for part in command[:3])} failed: "
            f"{result.stderr.strip() or result.stdout.strip()}"
        )
    if not result.stdout.strip():
        return {}
    return json.loads(result.stdout)


def recover_png(source: Path, destination: Path) -> bool:
    """Rebuild a decodable PNG from a file with corrupt IDAT data.

    Returns True when a clean copy was written. Recovered scanlines are
    unfiltered and recompressed; unusable trailing rows are cropped away.
    """
    data = source.read_bytes()
    position = 8
    idat = bytearray()
    width = height = color_type = None
    while position + 8 <= len(data):
        length = struct.unpack(">I", data[position : position + 4])[0]
        kind = data[position + 4 : position + 8]
        if position + 8 + length + 4 > len(data):
            break
        payload = data[position + 8 : position + 8 + length]
        if kind == b"IHDR":
            width, height, _, color_type, _, _, _ = struct.unpack(">IIBBBBB", payload)
        elif kind == b"IDAT":
            idat.extend(payload)
        position += 12 + length
        if kind == b"IEND":
            break

    if width is None or color_type not in (2, 6):
        return False
    channels = 3 if color_type == 2 else 4
    try:
        raw = zlib.decompressobj().decompress(bytes(idat))
    except zlib.error:
        return False
    stride = 1 + width * channels
    available = len(raw) // stride
    if available < 2:
        return False

    rows: list[bytes] = []
    previous = bytes(width * channels)
    for index in range(available):
        start = index * stride
        filter_type = raw[start]
        current = bytearray(raw[start + 1 : start + stride])
        for offset in range(len(current)):
            left = current[offset - channels] if offset >= channels else 0
            above = previous[offset]
            upper_left = previous[offset - channels] if offset >= channels else 0
            if filter_type == 1:
                predictor = left
            elif filter_type == 2:
                predictor = above
            elif filter_type == 3:
                predictor = (left + above) // 2
            elif filter_type == 4:
                p = left + above - upper_left
                distances = (abs(p - left), abs(p - above), abs(p - upper_left))
                predictor = (left, above, upper_left)[distances.index(min(distances))]
            else:
                # A damaged scanline may carry an invalid filter byte; treat it
                # as unfiltered instead of discarding the whole recovery.
                predictor = 0
            current[offset] = (current[offset] + predictor) & 0xFF
        rows.append(bytes(current))
        previous = bytes(current)

    packed = b"".join(rows)

    from PIL import Image

    image = Image.frombytes(
        "RGB" if channels == 3 else "RGBA", (width, len(rows)), packed
    )
    image.convert("RGB").save(destination, optimize=True)
    return True


def percentile(histogram: list[int], fraction: float) -> int:
    target = sum(histogram) * fraction
    accumulated = 0
    for value, count in enumerate(histogram):
        accumulated += count
        if accumulated >= target:
            return value
    return 255


def tonal_levels(path: Path) -> tuple[int, int]:
    """Adapt black/white levels to the source instead of flattening dark art."""
    from PIL import Image, ImageOps

    image = Image.open(path).convert("RGB")
    image.thumbnail((512, 288))
    histogram = ImageOps.grayscale(image).histogram()
    black = max(0, percentile(histogram, 0.02) - 2)
    white = min(255, max(percentile(histogram, 0.98) + 5, black + 40))
    return black, white


def png_dimensions(path: Path) -> tuple[int, int]:
    with path.open("rb") as handle:
        header = handle.read(24)
    return struct.unpack(">II", header[16:24])


def probe_video(path: Path) -> dict:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_name,width,height,nb_frames:format=duration",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout)


def animated_scene(scene: dict, frames: int, fps: int) -> dict:
    animated = json.loads(json.dumps(scene))
    animated["timeline"] = {"fps": fps, "frames": frames, "loop": True}
    animated["output"]["format"] = "mp4"
    for layer in animated["layers"]:
        if layer["kind"].get("type") == "grid":
            layer["keyframes"] = [
                {
                    "frame": 0,
                    "transform": {"x": 0, "y": 0, "scale": 1.0, "opacity": 1.0},
                    "easing": "ease_in_out",
                },
                {
                    "frame": frames // 2,
                    "transform": {"x": 3, "y": 0, "scale": 1.04, "opacity": 1.0},
                    "easing": "ease_in_out",
                },
                {
                    "frame": frames - 1,
                    "transform": {"x": 0, "y": 0, "scale": 1.0, "opacity": 1.0},
                    "easing": "ease_in_out",
                },
            ]
    animated["effects"] = [
        {
            "id": "intro-fade",
            "kind": {"type": "fade", "from": 0.0, "to": 1.0},
            "target": "imported",
            "start": 0,
            "end": max(1, frames // 12),
        },
        {
            "id": "scanline",
            "kind": {"type": "scanline", "intensity": 0.09, "speed": 0.75},
            "target": "imported",
            "start": frames // 5,
            "end": frames - frames // 5,
        },
        {
            "id": "outro-fade",
            "kind": {"type": "fade", "from": 1.0, "to": 0.0},
            "target": "imported",
            "start": frames - max(1, frames // 12),
            "end": frames,
        },
    ]
    return animated


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--cli", type=Path, default=DEFAULT_CLI)
    parser.add_argument("--cols", type=int, default=200)
    parser.add_argument("--frames", type=int, default=72)
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument(
        "--black-level", type=int, help="override the adaptive black level"
    )
    parser.add_argument(
        "--white-level", type=int, help="override the adaptive white level"
    )
    parser.add_argument("--gamma", type=float, default=0.9)
    parser.add_argument("--still-only", action="store_true")
    parser.add_argument("--only", nargs="+", help="convert only these wallpaper stems")
    parser.add_argument(
        "--braille", action="store_true", help="use 2x4 braille dots with dithering"
    )
    args = parser.parse_args()

    cli = args.cli.resolve()
    out = args.out_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / "scenes").mkdir(exist_ok=True)
    (out / "source").mkdir(exist_ok=True)

    report: list[dict] = []
    for source in sorted(args.source_dir.glob("*.png")):
        name = source.stem
        if args.only and name not in args.only:
            continue
        usable = source
        if not recoverable(source):
            repaired = out / "source" / source.name
            if not repaired.exists() and not recover_png(source, repaired):
                report.append({"name": name, "status": "corrupt source"})
                print(f"SKIP {name}: corrupt source", flush=True)
                continue
            usable = repaired

        adaptive_black, adaptive_white = tonal_levels(usable)
        black = args.black_level if args.black_level is not None else adaptive_black
        white = args.white_level if args.white_level is not None else adaptive_white
        suffix = "-braille" if args.braille else ""
        scene_path = out / "scenes" / f"{name}{suffix}.json"
        import_args = [str(cli), "import", str(usable), "--cols", str(args.cols)]
        import_args += (
            ["--braille", "--dither"] if args.braille else ["--charset", "fine"]
        )
        import_args += [
            "--color",
            "--black-level",
            str(black),
            "--white-level",
            str(white),
            "--gamma",
            str(args.gamma),
            "--out",
            str(scene_path),
            "--json",
        ]
        import_report = run(import_args)
        still = out / f"{name}{suffix}.png"
        run(
            [
                str(cli),
                "render",
                str(scene_path),
                "--format",
                "png",
                "--out",
                str(still),
                "--json",
            ]
        )
        width, height = png_dimensions(still)
        entry = {
            "name": name,
            "status": "ok",
            "source": str(usable),
            "grid": f"{import_report['cols']}x{import_report['rows']}",
            "png": f"{width}x{height}",
            "levels": [black, white],
            "gamma": args.gamma,
        }

        if not args.still_only:
            scene = json.loads(scene_path.read_text())
            animated_path = out / "scenes" / f"{name}{suffix}-animated.json"
            animated_path.write_text(
                json.dumps(animated_scene(scene, args.frames, args.fps))
            )
            video = out / f"{name}{suffix}.mp4"
            run(
                [
                    str(cli),
                    "render",
                    str(animated_path),
                    "--format",
                    "mp4",
                    "--fps",
                    str(args.fps),
                    "--out",
                    str(video),
                    "--json",
                ]
            )
            probe = probe_video(video)
            stream = probe["streams"][0]
            entry["mp4"] = (
                f"{stream['codec_name']} {stream['width']}x{stream['height']}"
            )
            entry["frames"] = stream.get("nb_frames")

        report.append(entry)
        print(
            f"OK   {name}: {entry.get('grid')} {entry.get('png')} {entry.get('mp4', '')}",
            flush=True,
        )

    report_name = "report-braille.json" if args.braille else "report.json"
    (out / report_name).write_text(json.dumps(report, indent=2))
    ok = sum(item["status"] == "ok" for item in report)
    print(
        f"Done: {ok}/{len(report)} wallpapers converted; report at {out / report_name}"
    )
    return 0 if ok else 1


def recoverable(path: Path) -> bool:
    """Quick PNG chunk walk; a bad CRC or truncated tail needs recovery."""
    data = path.read_bytes()
    position = 8
    while position + 8 <= len(data):
        length = struct.unpack(">I", data[position : position + 4])[0]
        kind = data[position + 4 : position + 8]
        if position + 8 + length + 4 > len(data):
            return False
        crc = struct.unpack(">I", data[position + 8 + length : position + 12 + length])[
            0
        ]
        if zlib.crc32(data[position + 4 : position + 8 + length]) & 0xFFFFFFFF != crc:
            return False
        position += 12 + length
        if kind == b"IEND":
            break
    return True


if __name__ == "__main__":
    sys.exit(main())
