#!/bin/bash
# Every test, four groups at a time (about 3 minutes). Writes Data/test_report.txt. The browser part needs: pip install playwright && playwright install chromium
cd "$(dirname "$0")"; P="../.venv/bin/python -W ignore"; O=$(mktemp -d); export OMP_NUM_THREADS=1
cat > $O/list <<L
$P patterns.py
(cd ../Data && sha256sum -c --quiet SHA256SUMS)
$P ../../paper/check_numbers.py
$P test_access.py
$P test_engine.py screen 1
$P test_engine.py marks 2
$P test_axis.py 1
$P test_serve.py 1
$P test_original.py 1
$P local.py
$P mixed.py
$P attempts.py
$P check.py
$P replay.py 1 D10_r365_C7_w30
$P replay.py 2 D20_r365_C7_w30
$P replay.py 3 D5_r30_C6_w60
$P export.py tables ring_3 incl_1 incl_6 D10_r365_C7_w30 D50_r0_C7_w30 ref_mean && node test_viewer.js ring_3 incl_1 incl_6 D10_r365_C7_w30 D50_r0_C7_w30 && node test_viewer.js ref_mean
python3 test_browser.py layout camera
python3 test_browser.py playback
python3 test_browser.py select tables
python3 test_browser.py fallback every
L
nl -ba -w2 -s' ' $O/list | xargs -P 4 -d '\n' -I{} bash -c 'n=$(echo "$1" | awk "{print \$1}"); c="${1#*[0-9] }"; if timeout 300 bash -c "$c" > '$O'/$n.log 2>&1; then r=PASS; else r=FAIL; fi; { echo "== $r  ${c//-W ignore /}"; tail -n 4 '$O'/$n.log; } > '$O'/$n.out' _ {}
{ date -u; for i in $(seq 1 $(wc -l < $O/list)); do cat $O/$i.out; done; } > ../Data/test_report.txt; grep "^==" ../Data/test_report.txt; ! grep -q "^== FAIL" ../Data/test_report.txt
