#!/bin/bash
# Long runs in the background, outside the desktop app, sharing one 8 GB memory cap. Usage: background.sh NAME LOG script.py args...
B=$(cd "$(dirname "$0")/.." && pwd); u=oe-$1; l=$B/Data/$2; shift 2
systemctl --user set-property --runtime oe.slice MemoryHigh=7G MemoryMax=8G MemorySwapMax=0 CPUWeight=20
systemd-run --user --collect --unit=$u --slice=oe.slice -p Nice=15 -p OOMPolicy=continue -p StandardOutput=append:$l -p StandardError=append:$l -E OMP_NUM_THREADS=1 --working-directory=$B/Algorithm $B/.venv/bin/python -W ignore "$@"
