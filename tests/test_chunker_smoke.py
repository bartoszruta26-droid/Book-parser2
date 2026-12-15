"""Offline regression tests using only synthetic text and temporary paths."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

BINARY = Path(__file__).resolve().parents[1] / "chunker"

class ChunkerSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="book-parser-test-")
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        cls.input = cls.root / "input"
        cls.output = cls.root / "chunk"
        cls.logs = cls.root / "logs"
        for path in (cls.input, cls.output, cls.logs):
            path.mkdir()
        cls.fixture = "# Rozdzial 1\nTo jest prosty tekst. Druga linia. Trzecie zdanie.\n"
        (cls.input / "test1.txt").write_text(cls.fixture, encoding="utf-8")
        (cls.input / "ignored.bin").write_bytes(b"synthetic unsupported data")
        cls.process = subprocess.run(
            [str(BINARY), "--input", str(cls.input), "--output", str(cls.output),
             "--logs", str(cls.logs), "--chunk-size", "4096", "--verbose"],
            cwd=cls.root, capture_output=True, text=True, timeout=30, check=False,
        )

    def records(self):
        return [json.loads(p.read_text(encoding="utf-8"))
                for p in sorted(self.output.glob("test1_chunk_*.json"))]

    def test_exit_code(self):
        self.assertEqual(self.process.returncode, 0, self.process.stderr)

    def test_input_unchanged(self):
        self.assertEqual((self.input / "test1.txt").read_text(encoding="utf-8"), self.fixture)

    def test_text_output(self):
        self.assertTrue(list(self.output.glob("test1_chunk_*.txt")))

    def test_json_output(self):
        self.assertTrue(self.records())

    def test_pairs(self):
        self.assertEqual({p.stem for p in self.output.glob("*.txt")},
                         {p.stem for p in self.output.glob("*.json")})

    def test_metadata_source(self):
        for record in self.records():
            self.assertEqual(record["source_file"], "test1.txt")

    def test_metadata_indices(self):
        records = self.records()
        self.assertEqual(sorted(r["chunk_index"] for r in records), list(range(len(records))))
        self.assertTrue(all(r["total_chunks"] == len(records) for r in records))

    def test_content_matches_text(self):
        for record in self.records():
            text = self.output / f'test1_chunk_{record["chunk_index"]}.txt'
            self.assertEqual(record["content"], text.read_text(encoding="utf-8"))

    def test_context_and_tokens(self):
        records = self.records()
        self.assertTrue(records)
        self.assertTrue(all(r["token_count"] > 0 and isinstance(r["context"], dict)
                            and r["page_number"] >= 1 for r in records))

    def test_unsupported_file_ignored(self):
        self.assertFalse(list(self.output.glob("ignored*")))

if __name__ == "__main__":
    unittest.main()
