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

    def test_existing_directory_is_rejected_without_download_or_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "input.csv"
            dest.mkdir()
            marker = dest / "keep"
            marker.write_bytes(b"do not change")
            with patch("aevum.acquire.urlopen") as request:
                with self.assertRaisesRegex(ValueError, "differs from the pinned bytes"):
                    _download("https://example.test/input.csv", dest,
                              sha256(b"pinned bytes").hexdigest(), 1_000_000)
                request.assert_not_called()
            self.assertEqual(marker.read_bytes(), b"do not change")
            self.assertEqual(list(dest.iterdir()), [marker])
