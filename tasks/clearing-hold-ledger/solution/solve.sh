#!/bin/sh
set -eu
cd /task/environment/app
cp /solution/replay.py clearing/replay.py
python3 clearing_main.py
