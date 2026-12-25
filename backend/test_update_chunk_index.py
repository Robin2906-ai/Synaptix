import unittest
from unittest.mock import MagicMock, patch
from update_chunk_index import update_chunk_index


class IndexTests(unittest.TestCase):
    def run_index(self, apply, vector):
        conn = MagicMock()
        conn.__enter__.return_value = conn
        cursor = conn.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = ("article_chunks_v2",)
        cursor.fetchall.return_value = [(1, "Title", "Description", "Summary", "Explanation", "Why")]
        cursor.rowcount = 1
        model = MagicMock()
        model.encode.return_value = [vector]
        with (patch("psycopg.connect", return_value=conn),
              patch("chunking_engine.chunk_text", return_value=[{"content": "Text", "chunk_index": 0, "token_count": 1}]),
              patch("local_embeddings.get_embedding_model", return_value=model) as loader):
            report = update_chunk_index(apply=apply)
        return report, conn, cursor, loader

    def test_preview_no_insert_or_model_load(self):
        report, conn, cursor, loader = self.run_index(False, [])
        self.assertTrue(conn.read_only)
        loader.assert_not_called()
        conn.commit.assert_not_called()
        self.assertFalse(any("INSERT INTO" in str(c.args[0]) for c in cursor.execute.call_args_list))
        self.assertEqual(report["chunks"], 1)

    def test_apply_inserts_only_missing_chunks(self):
        report, conn, cursor, loader = self.run_index(True, [1.0] * 384)
        self.assertEqual(report["chunks"], 1)
        self.assertIn("ON CONFLICT", str(cursor.execute.call_args_list[-1].args[0]))
        conn.commit.assert_called_once()

    def test_bad_vector_rolls_back(self):
        report, conn, cursor, loader = self.run_index(True, [1.0]*383)
        self.assertEqual(report["errors"], 1)
        conn.rollback.assert_called_once()
        conn.commit.assert_not_called()

    def test_bad_limit(self):
        with self.assertRaises(ValueError):
            update_chunk_index(limit=0)


if __name__ == "__main__":
    unittest.main()
