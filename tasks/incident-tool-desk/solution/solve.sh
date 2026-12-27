#!/bin/sh
set -eu
cd /task/environment/app
cp /solution/policy.py policy.py
python3 run_desk.py
