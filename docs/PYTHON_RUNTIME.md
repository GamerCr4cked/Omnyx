# Python compatibility runtime

The Python/pygame implementation is retained as a compatibility/reference build while the Godot platform becomes the primary runtime. It still backs the current rolling Windows continuous executable release, so its source and dependencies remain maintained until that release pipeline is replaced.

## Stack

- Python 3.12
- pygame-ce
- Pillow for deterministic art generation
- PyInstaller for the Windows one-file executable

## Layout

| Path | Responsibility |
| --- | --- |
| main.py | Python application entry point |
| game/core/ | Window, loop, input, assets, camera, scene and path services |
| game/hub/ | Python library scene |
| game/runtime/ | Grid world runtime, actors, combat, party, story and saves |
| game/sdk/ | Python world manifest, content loader and validation |
| worlds/ | Python world packages, including Exile and the neutral template |
| assets/ | Shared fonts, atlas, shaders and art used by the Python build |
| tools/ | World generation and validation utilities |
| tests/test_*.py | Python unittest suite |
| tests/support.py | Headless pygame test fixtures |
| requirements.txt | Python runtime dependencies |

The Python world schema and the Godot game-package schema are separate. Do not move Python worlds into Games/ without implementing and testing a content migration.

## Run and test

    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    python tools\make_art.py
    python tools\make_test_world.py
    python main.py
    python -m unittest discover -s tests -v

Headless smoke test:

    python main.py --selftest 120 --screenshot _frame.png

## Windows release

.github/workflows/windows-release.yml currently:
1. Sets up Python 3.12 and installs requirements.txt plus PyInstaller.
2. Runs the Python unittest suite.
3. Increments the patch component in VERSION.
4. Builds Omnyx-X.Y.Z.exe with PyInstaller, bundling the Python assets/ and worlds/.
5. Publishes the executable to the rolling GitHub continuous pre-release.

This workflow is still active. Replace it only after the Godot export has equivalent test coverage, packaging, release publication, and a verified Windows smoke test.
