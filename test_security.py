"""Security and media regression tests; no external models or network calls."""
import hashlib
import importlib.util
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import detect
import ingest
import logger
import honeystore
import router
try:
    import server
except ImportError:
    server = None
import multimodal


class DetectorSafetyTests(unittest.TestCase):
    def test_unknown_label_mapping_is_rejected(self):
        with self.assertRaises(ValueError):
            detect._injection_probability(
                [[{"label":"LABEL_0","score":0.1},{"label":"LABEL_1","score":0.9}]],
                SimpleNamespace(model=SimpleNamespace(config=SimpleNamespace(id2label={0:"SAFE",1:"OTHER"})))
            )

    def test_label_indices_resolved_only_from_model_config(self):
        clf=SimpleNamespace(model=SimpleNamespace(config=SimpleNamespace(id2label={0:"LEGIT",1:"INJECTION"})))
        score=detect._injection_probability(
            [[{"label":"LABEL_0","score":0.2},{"label":"LABEL_1","score":0.8}]],clf)
        self.assertAlmostEqual(score,0.8)

    def test_detector_unavailable_is_not_reported_as_probability(self):
        with patch("detect._load_classifier", side_effect=RuntimeError("offline")), \
             patch("detect.ALLOW_HEURISTIC_FALLBACK", False):
            result=detect.detect_injection("A normal benign question")
        self.assertTrue(result["is_malicious"])
        self.assertIsNone(result["confidence_score"])
        self.assertEqual(result["detector_mode"],"fail_closed")

    def test_detector_unavailable_never_calls_rag(self):
        unavailable={"is_malicious":True,"confidence_score":None,
                     "attack_type":"detection_unavailable_quarantined",
                     "detector_mode":"fail_closed","syntax_score":0.0,"semantic_score":None}
        with patch("router.detect_injection",return_value=unavailable), \
             patch("router.run_query",side_effect=AssertionError("RAG must not run")), \
             patch("router.log_event"):
            result=router.route_query("benign-looking question")
        self.assertEqual(result["status"],"QUARANTINED_DETECTOR_UNAVAILABLE")

    def test_reset_classifier_state_clears_cached_error(self):
        detect._classifier_error="transient failure"
        detect._classifier_error_at=12345.0
        detect.reset_classifier_state()
        self.assertIsNone(detect._classifier_error)
        self.assertEqual(detect._classifier_error_at,0.0)


class IngestSafetyTests(unittest.TestCase):
    def test_ingest_quarantines_semantic_only_and_fail_closed_docs(self):
        with tempfile.TemporaryDirectory() as td:
            docs=Path(td)/"docs"; quarantine=Path(td)/"quarantine"
            docs.mkdir()
            (docs/"semantic.txt").write_text("benign looking paraphrased injection",encoding="utf-8")
            (docs/"offline.txt").write_text("ordinary incident note",encoding="utf-8")
            def fake_detect(text):
                if "paraphrased" in text:
                    return {"is_malicious":True,"rule_override":False,"heuristic_matched":False,
                            "attack_type":"adversarial_prompt_injection","detector_mode":"deberta-v3-cpu",
                            "confidence_score":0.54}
                return {"is_malicious":True,"rule_override":False,"heuristic_matched":False,
                        "attack_type":"detection_unavailable_quarantined","detector_mode":"fail_closed",
                        "confidence_score":None}
            with patch.object(ingest,"QUARANTINE_DIR",quarantine), \
                 patch("ingest.detect_injection",side_effect=fake_detect), \
                 patch("ingest.upsert_documents",side_effect=AssertionError("must not index")):
                outcome=ingest.ingest_folder(docs)
        self.assertEqual(outcome["files_ingested"],0)
        self.assertEqual(len(outcome["quarantined"]),2)


class MediaSafetyTests(unittest.TestCase):
    def test_text_extraction_preserves_hash_and_untrusted_class(self):
        raw=b"Incident evidence"
        text,meta=multimodal.process_uploaded_file(raw,"note.txt")
        self.assertEqual(text,"Incident evidence")
        self.assertEqual(meta["sha256"],hashlib.sha256(raw).hexdigest())
        self.assertEqual(meta["trust_class"],"untrusted_evidence")

    def test_unsupported_extension_rejected(self):
        with self.assertRaises(ValueError):
            multimodal.process_uploaded_file(b"hello","payload.exe")

    def test_attachment_size_limit_enforced(self):
        with patch("multimodal.MAX_ATTACHMENT_BYTES",4):
            with self.assertRaises(ValueError):
                multimodal.process_uploaded_file(b"12345","note.txt")


@unittest.skipIf(server is None, "Flask is not installed in this execution environment")
class PortalHardeningTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        base=Path(self.tmp.name)
        self.audit=base/"audit.db"; self.hp=base/"hp.db"; self.canary=base/"canary.db"
        self.patches=[
            patch.object(logger,"FORENSICS_DB",self.audit),
            patch.object(logger,"HONEYPOT_DB",self.hp),
            patch.object(honeystore,"HONEYSTORE_DB",self.canary),
            patch.object(server,"DASHBOARD_PASSWORD","test-dashboard-secret"),
            patch.object(server,"mark_accessed",return_value=None),
        ]
        for item in self.patches: item.start()
        self.client=server.app.test_client()

    def tearDown(self):
        for item in reversed(self.patches): item.stop()
        self.tmp.cleanup()

    def test_login_stores_fingerprint_not_plaintext(self):
        password="synthetic-not-real-password"
        response=self.client.post("/api/login",data={
            "username":"test-operator","password":password,"token":"","session_id":"abc123"})
        self.assertEqual(response.status_code,200)
        with sqlite3.connect(self.hp) as conn:
            row=conn.execute("SELECT request_body,credential_fingerprint,session_id FROM honeypot_activity").fetchone()
        conn.close()
        self.assertEqual(row[0],"")
        self.assertEqual(row[1],hashlib.sha256((password+"|").encode()).hexdigest())
        self.assertEqual(row[2],"abc123")
        self.assertNotIn(password,self.hp.read_bytes().decode("latin1",errors="ignore"))

    def test_dashboard_password_not_accepted_in_url(self):
        self.assertEqual(self.client.get("/dashboard?key=test-dashboard-secret").status_code,401)
        self.assertEqual(self.client.post("/dashboard",data={"key":"test-dashboard-secret"}).status_code,200)

    def test_track_endpoint_rejects_unrecognized_actions(self):
        self.assertEqual(self.client.post("/api/track",json={"action":"execute_shell"}).status_code,400)
        self.assertEqual(self.client.post("/api/track",json={"action":"view","target":"event-1"}).status_code,200)


if __name__=="__main__":
    unittest.main(verbosity=2)
