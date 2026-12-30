"""Offline checks for the controller-managed IANA download."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "controller"))
import update_leap_seconds as updater


def table(expiry=4023129600, issued=3992312697):
    entries = [(3124137600, 32), (3345062400, 33), (3439756800, 34),
               (3550089600, 35), (3644697600, 36), (3692217600, 37)]
    body = f"#$ {issued}\n#@ {expiry}\n" + "".join(f"{t} {n}\n" for t, n in entries)
    digits = "".join(c for c in body if c.isdigit())
    digest = hashlib.sha1(digits.encode(), usedforsecurity=False).hexdigest()
    return (body + "#h " + " ".join(digest[i:i+8] for i in range(0, 40, 8)) + "\n").encode()


class UpdateTests(unittest.TestCase):
    now = 1798667759

    def test_validation(self):
        self.assertEqual(updater.validate(table(), self.now)[0], 1814140800)
        for damaged in (b"", table()[:-10], table().replace(b"37\n", b"38\n"),
                        table(4007001600), table(issued=4010000000), b"x" * (updater.LIMIT + 1)):
            with self.assertRaises(ValueError):
                updater.validate(damaged, self.now)
        with self.assertRaises(ValueError):
            updater.validate(table(), 1814140800)

    def test_preserve_on_failure_and_upgrade(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "managed" / "leap-seconds.list"
            updater.install(table(), path, self.now)
            for bad in (b"incomplete", table(4010000000), table(issued=3992312696)):
                with self.assertRaises(ValueError):
                    updater.install(bad, path, self.now)
                self.assertEqual(path.read_bytes(), table())
            with patch.object(updater.os, "replace", side_effect=OSError("write failed")):
                with self.assertRaises(OSError):
                    updater.install(table(4030000000), path, self.now)
            self.assertEqual(path.read_bytes(), table())
            self.assertEqual(list(path.parent.iterdir()), [path])
            updater.install(table(4030000000), path, self.now)
            self.assertEqual(path.read_bytes(), table(4030000000))


if __name__ == "__main__":
    unittest.main()
