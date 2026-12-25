import tempfile
import unittest
from pathlib import Path

from claims_tool import db
from claims_tool.data_dictionary import build_data_dictionary, write_data_dictionary


class TestDataDictionary(unittest.TestCase):
    def test_build_data_dictionary_lists_every_table_and_column(self):
        text = build_data_dictionary()
        for table, columns in db.SCHEMA.items():
            self.assertIn(f"## {table}", text)
            for name, sql_type, _, _ in columns:
                self.assertIn(name, text)
                self.assertIn(sql_type, text)

    def test_write_data_dictionary_creates_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "docs" / "data_dictionary.md"
            written = write_data_dictionary(out_path)
            self.assertTrue(written.exists())
            self.assertIn("# Data Dictionary", written.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
