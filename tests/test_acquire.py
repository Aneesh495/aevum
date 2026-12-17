from hashlib import sha256
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from aevum.acquire import _download


class AcquisitionPublicationTests(unittest.TestCase):
    def test_concurrent_destination_is_never_overwritten(self):
        expected = b"pinned bytes"
        for concurrent in (expected, b"different bytes"):
            with self.subTest(concurrent=concurrent), tempfile.TemporaryDirectory() as tmp:
                dest = Path(tmp) / "input.csv"

                class Response(BytesIO):
                    url = "https://example.test/input.csv"

                    def read(self, *args):
                        if not dest.exists():
                            dest.write_bytes(concurrent)
                        return super().read(*args)

                digest = sha256(expected).hexdigest()
                with patch("aevum.acquire.urlopen", return_value=Response(expected)):
                    if concurrent == expected:
                        _download(Response.url, dest, digest, 100)
                    else:
                        with self.assertRaisesRegex(ValueError, "differs from the pinned bytes"):
                            _download(Response.url, dest, digest, 100)
                self.assertEqual(dest.read_bytes(), concurrent)
                self.assertEqual(list(dest.parent.iterdir()), [dest])
