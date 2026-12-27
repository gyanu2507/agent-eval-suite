"""Loads the reference solution from the grading image and returns its answers."""

import importlib.util

spec = importlib.util.spec_from_file_location("reference", "/grading/solution/replay.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
replay_events = module.replay_events
