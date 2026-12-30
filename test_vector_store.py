"""Qdrant Local integration tests; skipped when qdrant-client is not installed."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

if importlib.util.find_spec("qdrant_client"):
    import vector_store
else:
    vector_store = None


@unittest.skipIf(vector_store is None, "qdrant-client is not installed")
class QdrantLocalTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.patchers=[
            patch.object(vector_store,"QDRANT_DIR",Path(self.tmp.name)/"qdrant"),
            patch.object(vector_store,"COLLECTION_NAME","test_honeyrag"),
            patch.object(vector_store,"encode_documents",side_effect=lambda texts:[[1.0]+[0.0]*383 for _ in texts]),
            patch.object(vector_store,"encode_query",return_value=[1.0]+[0.0]*383),
        ]
        for p in self.patchers: p.start()
        vector_store._client=None

    def tearDown(self):
        if vector_store._client is not None:
            vector_store._client.close()
        vector_store._client=None
        for p in reversed(self.patchers): p.stop()
        self.tmp.cleanup()

    def test_persistent_upsert_retrieval_and_restart(self):
        count=vector_store.upsert_documents([{"source":"a.txt","text":"incident response evidence",
            "source_id":"source-a","content_sha256":"abc","trust_class":"untrusted_evidence"}])
        self.assertEqual(count,1)
        rows=vector_store.search("incident response")
        self.assertEqual(rows[0]["source"],"a.txt")
        self.assertEqual(rows[0]["metadata"]["source_id"],"source-a")
        vector_store.get_client().close()
        vector_store._client=None
        rows_after_restart=vector_store.search("incident response")
        self.assertEqual(len(rows_after_restart),1)

    def test_duplicate_reingestion_replaces_source_chunks(self):
        vector_store.upsert_documents([{"source":"same.txt","text":"old evidence"}])
        vector_store.upsert_documents([{"source":"same.txt","text":"new evidence"}])
        info=vector_store.collection_info()
        self.assertEqual(info["points_count"],1)

    def test_exact_source_filter_and_delete(self):
        vector_store.upsert_documents([
            {"source":"one.txt","text":"first source"},
            {"source":"two.txt","text":"second source"},
        ])
        rows=vector_store.search("source",source="one.txt")
        self.assertEqual({x["source"] for x in rows},{"one.txt"})
        vector_store.delete_source("one.txt")
        self.assertEqual(vector_store.collection_info()["points_count"],1)


if __name__=="__main__":
    unittest.main(verbosity=2)
