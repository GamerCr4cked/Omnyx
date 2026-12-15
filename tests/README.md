# Test layout

- Python unit tests remain directly in this directory as `test_*.py`. They intentionally resolve the repository root relative to their file location, so keep them at this level.
- `support.py` provides shared headless pygame fixtures for the Python suite.
- `godot/` contains the Godot spec runner, platform install/update flow, and screenshot runner. These scripts are invoked through `res://tests/godot/`.

Run the Python suite with `python -m unittest discover -s tests -v`. Run the Godot suites with the commands in `docs/GODOT.md`.
