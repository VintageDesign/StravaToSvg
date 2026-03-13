# StravaToSvg

Convert Strava GPX/XML activity files into clean SVG route lines.

## Features

- Parses standard GPX files exported from Strava (or any GPX-compatible app)
- Extracts GPS track points and renders them as a scaled SVG polyline
- Output files are automatically named using the activity's **date/time and type** (e.g. `20240315_083012_running.svg`)
- **Batch processing** — point to a directory and convert every `.gpx` / `.xml` file in one command
- Aspect-ratio-preserving projection with configurable canvas size, padding, stroke colour, and optional background fill
- No third-party dependencies — uses only the Python standard library

## Requirements

- Python 3.10 or newer

No packages need to be installed for normal use. The `requirements.txt` lists optional development tools only.

## Installation

```bash
git clone https://github.com/your-username/StravaToSvg.git
cd StravaToSvg
```

## Usage

### Single file

```bash
python strava_to_svg.py activity.gpx
```

### Batch directory

```bash
python strava_to_svg.py ./activities/ -o ./svg_output/
```

### Multiple files

```bash
python strava_to_svg.py morning_run.gpx evening_ride.gpx -o ./out/
```

### All options

```
usage: strava_to_svg [-h] [-o DIR] [--width PX] [--height PX] [--padding PX]
                     [--stroke COLOR] [--stroke-width PX] [--background COLOR]
                     [-v]
                     INPUT [INPUT ...]

positional arguments:
  INPUT                 GPX/XML file(s) or director(ies) to process.

options:
  -h, --help            Show this help message and exit.
  -o DIR, --output-dir DIR
                        Directory to write SVG files into (default: current directory).
  --width PX            SVG canvas width in pixels (default: 800).
  --height PX           SVG canvas height in pixels (default: 600).
  --padding PX          Inset padding around the route in pixels (default: 40).
  --stroke COLOR        Stroke color for the route line (default: #FC4C02, Strava orange).
  --stroke-width PX     Stroke width in pixels (default: 2.0).
  --background COLOR    Optional background fill color (e.g. '#ffffff' or 'black').
                        Omitted by default (transparent).
  -v, --verbose         Print extra details for each file (point count, type, timestamp).
```

### Examples

Dark background with a thicker line:

```bash
python strava_to_svg.py ./activities/ \
  --background '#1a1a1a' \
  --stroke '#FC4C02' \
  --stroke-width 3 \
  -o ./output/
```

Larger canvas with verbose output:

```bash
python strava_to_svg.py my_run.gpx --width 1200 --height 900 -v
```

## Output naming

Each SVG is named after the activity's metadata:

```
YYYYMMDD_HHMMSS_<type>.svg
```

| Scenario | Example filename |
|---|---|
| Date/time and type both present | `20240315_083012_running.svg` |
| Type missing | `20240315_083012_activity.svg` |
| No timestamp in file | `unknown_time_cycling.svg` |

If two files would produce the same output name, a numeric suffix is appended (`_1`, `_2`, …).

## Exporting GPX from Strava

1. Go to [strava.com](https://www.strava.com) and open an activity.
2. Click the **three-dot menu (⋯)** in the top-right corner of the activity page.
3. Select **Export GPX**.
4. Save the `.gpx` file and pass it to this script.

## License

MIT — see [LICENSE](LICENSE).
