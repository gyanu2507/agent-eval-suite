#!/bin/sh
set -eu
cd /task/environment/app
cp /solution/train_and_eval.py train_and_eval.py
APP_DIR=$PWD python3 train_and_eval.py
