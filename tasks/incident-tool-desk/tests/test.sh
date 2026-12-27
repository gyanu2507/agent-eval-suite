#!/bin/sh
# Harbor runs this in the grading container after the agent's container has stopped.
exec python3 -B /grading/tests/harbor_grade.py /task/environment/app /logs/verifier
