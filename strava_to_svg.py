#!/usr/bin/env python3
"""
strava_to_svg.py — Convert Strava GPX/XML activity files to SVG route lines.

Supports single-file and batch (directory) processing.
Output files are named:  YYYYMMDD_HHMMSS_<activity_type>.svg
"""

import argparse
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

# ---------------------------------------------------------------------------
# GPX namespace constants
# ---------------------------------------------------------------------------
GPX_NS = "http://www.topografix.com/GPX/1/1"
GPX_NS_MAP = {"gpx": GPX_NS}

# Some older Strava exports omit the namespace; we try both.
NAMESPACES = [
    {"gpx": GPX_NS},
    {},  # no namespace fallback
]


def _tag(name: str, ns: str = GPX_NS) -> str:
    """Return a Clark-notation tag string."""
    return f"{{{ns}}}{name}" if ns else name


# ---------------------------------------------------------------------------
# GPX parsing
# ---------------------------------------------------------------------------

def parse_gpx(path: Path) -> dict:
    """
    Parse a GPX file and return a dict with:
      - points: list of (lat, lon) floats
      - time:   datetime | None
      - type:   str | None  (e.g. "running", "cycling")
      - name:   str | None
    """
    tree = ET.parse(path)
    root = tree.getroot()

    # Detect whether the file uses the standard GPX namespace or none.
    ns = GPX_NS if root.tag.startswith("{") else ""

    def find(element, *tags):
        """Walk a chain of child tags using the detected namespace."""
        current = element
        for tag in tags:
            child = current.find(_tag(tag, ns))
            if child is None:
                return None
            current = child
        return current

    def findall(element, tag):
        return element.findall(_tag(tag, ns))

    # --- Activity metadata ---
    activity_time: datetime | None = None
    activity_type: str | None = None
    activity_name: str | None = None

    metadata = find(root, "metadata")
    if metadata is not None:
        time_el = find(metadata, "time")
        if time_el is not None and time_el.text:
            activity_time = _parse_time(time_el.text)

    # Walk <trk> elements
    points: list[tuple[float, float]] = []

    for trk in findall(root, "trk"):
        name_el = find(trk, "name")
        if name_el is not None and name_el.text:
            activity_name = name_el.text.strip()

        type_el = find(trk, "type")
        if type_el is not None and type_el.text:
            activity_type = _normalise_type(type_el.text.strip())

        for trkseg in findall(trk, "trkseg"):
            for trkpt in findall(trkseg, "trkpt"):
                lat_str = trkpt.get("lat")
                lon_str = trkpt.get("lon")
                if lat_str is None or lon_str is None:
                    continue
                try:
                    lat = float(lat_str)
                    lon = float(lon_str)
                except ValueError:
                    continue

                points.append((lat, lon))

                # Use the timestamp of the first point when no metadata time
                if activity_time is None:
                    time_el = find(trkpt, "time")
                    if time_el is not None and time_el.text:
                        activity_time = _parse_time(time_el.text)

    return {
        "points": points,
        "time": activity_time,
        "type": activity_type,
        "name": activity_name,
    }


def _parse_time(text: str) -> datetime | None:
    """Parse ISO-8601 timestamps that Strava exports."""
    text = text.strip().rstrip("Z")
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def _normalise_type(raw: str) -> str:
    """Convert raw Strava type strings to filesystem-safe lowercase tokens."""
    mapping = {
        "1": "cycling",
        "2": "running",
        "9": "running",
        "10": "hiking",
        "16": "kayaking",
        "swimming": "swimming",
        "running": "running",
        "cycling": "cycling",
        "ride": "cycling",
        "run": "running",
        "walk": "walking",
        "hike": "hiking",
        "hiking": "hiking",
        "swim": "swimming",
        "virtualride": "virtual_cycling",
        "virtualrun": "virtual_running",
    }
    key = raw.lower().replace(" ", "")
    return mapping.get(key, key)


# ---------------------------------------------------------------------------
# SVG generation
# ---------------------------------------------------------------------------

SVG_WIDTH = 800
SVG_HEIGHT = 600
SVG_PADDING = 40  # pixels inset from each edge


def build_svg(
    points: list[tuple[float, float]],
    width: int = SVG_WIDTH,
    height: int = SVG_HEIGHT,
    padding: int = SVG_PADDING,
    stroke_color: str = "#FC4C02",  # Strava orange
    stroke_width: float = 2.0,
    background: str | None = None,
) -> str:
    """
    Render a list of (lat, lon) points as an SVG polyline.

    Latitude increases upward on the globe but downward in SVG coordinates,
    so we invert the y-axis during projection.
    """
    if len(points) < 2:
        raise ValueError("Need at least 2 points to draw a route line.")

    lats = [p[0] for p in points]
    lons = [p[1] for p in points]

    min_lat, max_lat = min(lats), max(lats)
    min_lon, max_lon = min(lons), max(lons)

    lat_range = max_lat - min_lat or 1e-9
    lon_range = max_lon - min_lon or 1e-9

    draw_w = width - 2 * padding
    draw_h = height - 2 * padding

    # Preserve aspect ratio
    scale = min(draw_w / lon_range, draw_h / lat_range)
    scaled_w = lon_range * scale
    scaled_h = lat_range * scale

    # Center the route within the padded area
    x_offset = padding + (draw_w - scaled_w) / 2
    y_offset = padding + (draw_h - scaled_h) / 2

    def project(lat: float, lon: float) -> tuple[float, float]:
        x = x_offset + (lon - min_lon) * scale
        # Invert y: higher latitude → lower SVG y value
        y = y_offset + (max_lat - lat) * scale
        return round(x, 3), round(y, 3)

    coords = [project(lat, lon) for lat, lon in points]
    points_str = " ".join(f"{x},{y}" for x, y in coords)

    bg_rect = ""
    if background:
        bg_rect = f'  <rect width="{width}" height="{height}" fill="{background}"/>\n'

    svg = (
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">\n'
        f"{bg_rect}"
        f'  <polyline\n'
        f'    points="{points_str}"\n'
        f'    fill="none"\n'
        f'    stroke="{stroke_color}"\n'
        f'    stroke-width="{stroke_width}"\n'
        f'    stroke-linecap="round"\n'
        f'    stroke-linejoin="round"\n'
        f'  />\n'
        f"</svg>\n"
    )
    return svg


# ---------------------------------------------------------------------------
# Output file naming
# ---------------------------------------------------------------------------

def make_output_name(data: dict) -> str:
    """
    Build an output filename from activity metadata.

    Pattern: YYYYMMDD_HHMMSS_<type>.svg
    Falls back to 'unknown_time' / 'activity' when metadata is absent.
    """
    dt = data.get("time")
    time_part = dt.strftime("%Y%m%d_%H%M%S") if dt else "unknown_time"

    activity_type = data.get("type") or "activity"
    # Make safe for all filesystems
    safe_type = "".join(c if c.isalnum() or c == "_" else "_" for c in activity_type)

    return f"{time_part}_{safe_type}.svg"


# ---------------------------------------------------------------------------
# Processing helpers
# ---------------------------------------------------------------------------

def process_file(
    input_path: Path,
    output_dir: Path,
    width: int,
    height: int,
    padding: int,
    stroke_color: str,
    stroke_width: float,
    background: str | None,
    verbose: bool,
) -> bool:
    """
    Parse one GPX file and write the corresponding SVG.
    Returns True on success, False on failure.
    """
    try:
        data = parse_gpx(input_path)
    except ET.ParseError as exc:
        print(f"  [ERROR] XML parse error in {input_path.name}: {exc}", file=sys.stderr)
        return False
    except Exception as exc:  # noqa: BLE001
        print(f"  [ERROR] Failed to read {input_path.name}: {exc}", file=sys.stderr)
        return False

    points = data["points"]
    if len(points) < 2:
        print(
            f"  [SKIP]  {input_path.name} — fewer than 2 track points found.",
            file=sys.stderr,
        )
        return False

    output_name = make_output_name(data)
    output_path = output_dir / output_name

    # Avoid clobbering files that share the same timestamp/type
    if output_path.exists():
        stem, suffix = output_path.stem, output_path.suffix
        counter = 1
        while output_path.exists():
            output_path = output_dir / f"{stem}_{counter}{suffix}"
            counter += 1

    try:
        svg_content = build_svg(
            points,
            width=width,
            height=height,
            padding=padding,
            stroke_color=stroke_color,
            stroke_width=stroke_width,
            background=background,
        )
    except ValueError as exc:
        print(f"  [ERROR] SVG build failed for {input_path.name}: {exc}", file=sys.stderr)
        return False

    output_path.write_text(svg_content, encoding="utf-8")

    if verbose:
        dt_str = data["time"].isoformat() if data["time"] else "n/a"
        print(
            f"  [OK]    {input_path.name} → {output_path.name} "
            f"({len(points)} pts, type={data['type'] or 'n/a'}, time={dt_str})"
        )
    else:
        print(f"  {input_path.name} → {output_path.name}")

    return True


def collect_input_files(sources: list[str]) -> list[Path]:
    """
    Expand a list of file/directory paths into individual GPX files.
    Directories are searched non-recursively for *.gpx and *.xml files.
    """
    files: list[Path] = []
    for src in sources:
        p = Path(src)
        if p.is_dir():
            found = sorted(p.glob("*.gpx")) + sorted(p.glob("*.xml"))
            if not found:
                print(f"  [WARN]  Directory {p} contains no .gpx or .xml files.", file=sys.stderr)
            files.extend(found)
        elif p.is_file():
            files.append(p)
        else:
            print(f"  [WARN]  Path not found: {p}", file=sys.stderr)
    return files


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="strava_to_svg",
        description=(
            "Convert Strava GPX/XML activity files to SVG route lines.\n"
            "Supports single files and batch directory processing."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  # Single file\n"
            "  python strava_to_svg.py activity.gpx\n\n"
            "  # Batch: entire directory\n"
            "  python strava_to_svg.py ./activities/ -o ./svg_output/\n\n"
            "  # Multiple files with a dark background\n"
            "  python strava_to_svg.py a.gpx b.gpx --background '#1a1a1a' --stroke '#FC4C02'\n"
        ),
    )

    parser.add_argument(
        "inputs",
        nargs="+",
        metavar="INPUT",
        help="GPX/XML file(s) or director(ies) to process.",
    )
    parser.add_argument(
        "-o", "--output-dir",
        default=".",
        metavar="DIR",
        help="Directory to write SVG files into (default: current directory).",
    )
    parser.add_argument(
        "--width",
        type=int,
        default=SVG_WIDTH,
        metavar="PX",
        help=f"SVG canvas width in pixels (default: {SVG_WIDTH}).",
    )
    parser.add_argument(
        "--height",
        type=int,
        default=SVG_HEIGHT,
        metavar="PX",
        help=f"SVG canvas height in pixels (default: {SVG_HEIGHT}).",
    )
    parser.add_argument(
        "--padding",
        type=int,
        default=SVG_PADDING,
        metavar="PX",
        help=f"Inset padding around the route in pixels (default: {SVG_PADDING}).",
    )
    parser.add_argument(
        "--stroke",
        default="#FC4C02",
        metavar="COLOR",
        help="Stroke color for the route line (default: #FC4C02, Strava orange).",
    )
    parser.add_argument(
        "--stroke-width",
        type=float,
        default=2.0,
        metavar="PX",
        help="Stroke width in pixels (default: 2.0).",
    )
    parser.add_argument(
        "--background",
        default=None,
        metavar="COLOR",
        help="Optional background fill color (e.g. '#ffffff' or 'black'). Omitted by default (transparent).",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Print extra details (point count, activity type, timestamp) for each file.",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    input_files = collect_input_files(args.inputs)
    if not input_files:
        print("No input files found. Exiting.", file=sys.stderr)
        return 1

    total = len(input_files)
    print(f"Processing {total} file(s) → {output_dir}/")

    success_count = 0
    for path in input_files:
        ok = process_file(
            input_path=path,
            output_dir=output_dir,
            width=args.width,
            height=args.height,
            padding=args.padding,
            stroke_color=args.stroke,
            stroke_width=args.stroke_width,
            background=args.background,
            verbose=args.verbose,
        )
        if ok:
            success_count += 1

    failed = total - success_count
    print(f"\nDone: {success_count}/{total} converted successfully" + (f", {failed} failed." if failed else "."))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
