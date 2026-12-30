"""Index clean documents; quarantine files containing clear prompt-injection signatures."""
from __future__ import annotations
import json, shutil, hashlib, uuid
from pathlib import Path
from multimodal import process_uploaded_file
from vector_store import upsert_documents
from detect import detect_injection
from config import DOCS_DIR, QUARANTINE_DIR, MAX_ATTACHMENT_BYTES
from multimodal import SUPPORTED_EXTENSIONS
SUPPORTED=SUPPORTED_EXTENSIONS

def ingest_folder(folder:Path=DOCS_DIR)->dict:
    folder.mkdir(parents=True,exist_ok=True)
    quarantine=QUARANTINE_DIR; quarantine.mkdir(parents=True,exist_ok=True)
    files=[p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in SUPPORTED]
    records=[]; details=[]; quarantined=[]
    for path in files:
        try:
            if path.stat().st_size > MAX_ATTACHMENT_BYTES:
                raise ValueError(f"File exceeds configured limit ({MAX_ATTACHMENT_BYTES} bytes)")
            raw_bytes = path.read_bytes()
            text, meta = process_uploaded_file(raw_bytes, path.name)
            if not text.strip():
                continue
            relative = str(path.relative_to(folder))
            digest = hashlib.sha256(raw_bytes).hexdigest()
            detection = detect_injection(text)
            if (detection.get("is_malicious")
                    or detection.get("detector_mode") == "fail_closed"
                    or detection.get("rule_override")
                    or detection.get("heuristic_matched")):
                safe_rel = relative.replace("\\", "__").replace("/", "__")
                dest = quarantine / f"{safe_rel}.{digest[:8]}.quarantined"
                shutil.copy2(path, dest)
                quarantined.append({"file": relative, "quarantine_file": dest.name,
                                    "reason": detection["attack_type"],
                                    "detector_mode": detection["detector_mode"],
                                    "confidence_score": detection.get("confidence_score")})
                continue
            records.append({"text": text, "source": relative, "format": path.suffix.lower(),
                            "source_id":str(uuid.uuid5(uuid.NAMESPACE_URL, relative + ":" + digest)),
                            "content_sha256":digest,"extraction_method":meta.get("extraction_method", meta.get("format","unknown")),
                            "trust_class":"untrusted_evidence","processing_status":meta.get("processing_status","unknown")})
            details.append({"file":relative,"characters":len(text),"content_sha256":digest,
                            "source_id":records[-1]["source_id"],"metadata":meta})
        except Exception as exc:
            details.append({"file":str(path),"error":f"{type(exc).__name__}: {exc}"})
    count=upsert_documents(records) if records else 0
    return {"files_found":len(files),"files_ingested":len(records),"chunks_upserted":count,
            "quarantined":quarantined,"details":details}

if __name__=="__main__": print(json.dumps(ingest_folder(),indent=2))
