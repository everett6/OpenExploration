# Open Exploration

How many satellites can be added to low Earth orbit while launch and return windows stay open?

**Open the viewer:** double-click `Visualization/index.html`. It needs no internet and no server.

The code, results and viewer were made by Claude (AI, Anthropic) from a 20-page written brief. Say so wherever they are used.

## Status
This is a fresh calculation, **not** a copy of the paper's numbers. The original CelesTrak files are gone, so the input
hashes on page 20 of the brief do not match, and counts differ by a few percent. Nothing was adjusted to fit the paper.
Every case has a status in `Data/catalog.json` and in the viewer:

- **exact**: proven maximum for the offered orbit patterns and these inputs
- **bounded**: a valid layout; the true maximum lies between its count and `upper`
- **feasible**: a valid layout without a useful upper limit
- **infeasible**: existing objects alone already break the rule
- **illustrative**, **unavailable**, **pending**: geometry only, historical data missing, not computed

Main case (10 km corridor, 22 sites, same-site rule, 30 s windows): 190,245 additions here, and no layout can exceed 190,294. The original study had 186,397, with a crossing speed of 0.5 km/s.

The crossing speed is 0.58 km/s, the average speed of a Hohmann transfer between 155 and 2,005 km. It is set by `RISE` in `Algorithm/patterns.py`.

Final status of the 840 cases: 451 exact, 161 bounded, 107 feasible, 109 infeasible, 10 unavailable, 2 illustrative.

Same-site rule (C7), 160 cases: 34 exact, 69 bounded, 57 infeasible here; 82, 16 and 62 in the original study. Two differences matter:
- At 5 and 10 km the original study reports proven maximums. Here 34 of 80 are proven; the others are valid layouts with an upper limit, so do not call them maximums.
- At 20 km with 22 sites and 30 s windows this model allows 180,016 additions; the original study finds that case impossible because of about
  25 seconds of blocked starts. That verdict depends on the input files and the crossing speed.

## Which algorithms are the original ones
`Algorithm/original/` holds the author's own code, copied from photos. The 420 regional cases use it: contact times, the search, the conflict lists,
the integer solver, the adding-up of the limits, the final service check and the CSV table format.
- Lines marked `RECONSTRUCTED` could not be read in the photos and were filled in. `config.hpp` and `unit.hpp` were never photographed and were rebuilt from how they are used.
- The limits use the PDLP solver inside HiGHS. The splitting of the limits into cases and the order of the steps are new code, because those original files were not photographed.
- Not photographed, so not comparable: archive.py, campaign.py, catalog.py, certify.py, check.py, cohort.py, config.hpp, dp_batch.py, membership.py, model.py, multi.py, pilot.py, restrict.py, spacing.py, unit.hpp, variants.py.
- The other 420 cases (short grid, ring, waiting, outages and so on) still use a solver written by Claude.

## Folders
`Algorithm/` code and tests, `Data/` inputs, results and `catalog.json`, `Visualization/` the viewer, `Data/regional/` and `Data/cases/` hold one JSON file per case.

**Not in the GitHub copy:**
- The orbital records of existing objects: `Data/omm/`, `Data/raw/` and `Visualization/traffic.js`. They come from CelesTrak and Space-Track, whose terms limit sharing.
  The viewer works without them, but its "existing traffic" switch shows an error. `Data/SHA256SUMS` lists the exact input files.
- `Data/screen/` and `Data/regional_work/`, which the rebuild steps recreate from those records. So the checks and rebuild steps need the input files first.

## Rebuild (in `Algorithm/`)
    python3 -m venv ../.venv && ../.venv/bin/pip install -r ../requirements.txt     # also needs g++
    ../.venv/bin/python run_screen.py && ../.venv/bin/python capacity.py            # screening, C1 (about 10 min, all cores)
    g++ -O3 -march=native -std=c++17 wide.cpp -o /tmp/wide && mkdir -p ../Data/wide # best lattice per tilt and height, up to 2,600 planes
    (seq 1 89; echo 82.8; echo 82.3; echo 80.6) | xargs -P 8 -I{} sh -c '/tmp/wide {} > ../Data/wide/{}.txt'
    ../.venv/bin/python run_short.py 8                                              # short grid and ring; 8 = worker processes
    g++ -O3 -march=native -fopenmp -std=c++17 references.cpp -o /tmp/refs           # reference lattices: tilt, most planes, most positions, most satellites
    (for i in 15 30 45 60 75 90; do /tmp/refs $i 360 360 9584; done; /tmp/refs 46.2 2600 360 2600; /tmp/refs 98.186 2400 360 2400) > ../Data/references.txt
    ./background.sh regional regional.log regional.py run 8                         # 420 regional cases (about 3 hours, 20 GB of work files)
    ./background.sh net cases.log families.py run FAMILY,FAMILY 200 1               # the other 420, after the regional ones
    ./background.sh repeat repeat.log repeat.py                                     # better layouts for the repeating short-grid cases
    ../.venv/bin/python export.py && ../.venv/bin/python package.py                 # viewer data and zip
    ./background.sh diameter diameter.log diameter.py                               # widest corridor per window (paper Figure 7)
    ./test.sh                                                                       # all tests -> Data/test_report.txt

Hard cases stop at a time limit, so a rerun can differ slightly. `regional.py` also reuses layouts from an earlier run in `Data/earlier`, after replaying them; 3 of the 256 layouts under C4 to C7 come from there.
`Data/regional_work` can be deleted once the regional cases are finished.

Long runs continue where they stopped. `background.sh` keeps them together under 8 GB of memory, outside the desktop app.
Follow one with `tail -f ../Data/regional.log`; stop it with `systemctl --user stop oe-regional`.
`FAMILY` is any of short, ring, reference, inclination, waiting, outage, altitude, direction, network, duration, cutoff, backup.
Full table of any case: `export.py tables CASE_ID`, or Table view, Save CSV in the viewer.

**New input data:** finished cases are never recomputed, so the code stops when `raw/satcat.csv` or `omm/omm_data.csv` changes.
Move `Data/screen`, `Data/regional`, `Data/regional_work` and `Data/cases` away. Then, in `Data/`, run
`sha256sum raw/*.tsv raw/*.csv raw/*.zip raw/*.jpg raw/*.png omm/omm_data.csv > SHA256SUMS` and rebuild. Check the inputs with `sha256sum -c SHA256SUMS`.

## Data left out or different
- 32,296 existing objects are used (paper 32,303). 1,661 objects listed as in orbit have no archived elements.
- Launch and object catalogs were downloaded on 26 Dec 2026 UTC, later than the 13 Dec start. Launch attempts in 365 days: 307 (paper 305).
- 10 cutoff cases are unavailable: the original file dates were not kept.
- Site coordinates are the brief's values. The lists of active sites were rechecked against the launch catalog and match.
- Tables for all 840 cases would take over 10 GB, so they are written on request.
- Regional contact times use the original inner and outer calendars in whole microseconds. The short grid and ring use ordinary floating point.
- Existing traffic drawn in the viewer is approximate. The study used SGP4.

## Sources
Jonathan McDowell, GCAT (CC BY 4.0); CelesTrak; SatChecker (IAU CPS); NASA Blue Marble Next Generation and NASA SVS 2916. See `Visualization/CREDITS.txt`.
File hashes: `Data/SHA256SUMS` (inputs), `MANIFEST.sha256` in the zip.
