from __future__ import annotations

import re
import unittest
from pathlib import Path

RUNTIME_DIR = Path(__file__).resolve().parents[1] / "game" / "runtime"

# World ids and character ids. The runtime must never mention them.
FORBIDDEN = re.compile(
    r"\b(exile|hollowbrook|ren|fen|mira|ysolde|bram|osric)\b",
    re.IGNORECASE,
)


class RuntimeIsolationTests(unittest.TestCase):
    def test_runtime_has_no_world_specific_names(self) -> None:
        offenders: list[str] = []
        for path in sorted(RUNTIME_DIR.rglob("*.py")):
            text = path.read_text(encoding="utf-8")
            for match in FORBIDDEN.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                offenders.append(f"{path.name}:{line}: {match.group(0)}")
        self.assertEqual(offenders, [], "\n".join(offenders))


if __name__ == "__main__":
    unittest.main()
