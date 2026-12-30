"""Quick pre-demo diagnostic for the Windows target machine."""
from __future__ import annotations
import importlib, platform, subprocess, sys, tempfile, shutil
import requests
REQUIRED=["streamlit","flask","qdrant_client","sentence_transformers","transformers","torch","pypdf","PIL","mutagen","dotenv"]
print("Python:",sys.version.split()[0],"|",platform.platform())
failed=[]
for name in REQUIRED:
    try:
        mod=importlib.import_module(name)
        print(f"[OK] {name} {getattr(mod,'__version__','')}")
    except Exception as exc:
        failed.append(name); print(f"[FAIL] {name}: {type(exc).__name__}: {exc}")
try:
    r=requests.get("http://127.0.0.1:11434/api/tags",timeout=3); r.raise_for_status()
    names=[m.get("name") for m in r.json().get("models",[])]
    print("[OK] Ollama API is reachable. Models:",names)
    if not any("qwen2.5:1.5b-instruct-q4_K_M" in (x or "") for x in names):
        print("[WARN] Pull required model: ollama pull qwen2.5:1.5b-instruct-q4_K_M")
except Exception as exc:
    print("[WARN] Ollama API not reachable:",type(exc).__name__,exc)
try:
    out=subprocess.run(["nvidia-smi"],capture_output=True,text=True,timeout=5)
    if out.returncode==0: print("[OK] NVIDIA driver/GPU detected:\n"+out.stdout[:2500])
    else: print("[WARN] nvidia-smi returned non-zero:",out.stderr[:500])
except Exception:
    print("[WARN] nvidia-smi not found; CPU LLM inference can still work but will be slower.")
if not failed:
    try:
        import gc
        from qdrant_client import QdrantClient, models
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            client=QdrantClient(path=td)
            client.create_collection("honeyrag_preflight",vectors_config=models.VectorParams(size=8,distance=models.Distance.COSINE))
            client.upsert("honeyrag_preflight",[models.PointStruct(id=1,vector=[1.0]+[0.0]*7,payload={"status":"ok"})])
            result=client.query_points("honeyrag_preflight",query=[1.0]+[0.0]*7,limit=1,with_payload=True)
            assert result.points and result.points[0].payload.get("status")=="ok"
            client.close()
            del client
            gc.collect()
        print("[OK] Qdrant Local persistent-mode smoke test")
    except Exception as exc:
        failed.append("qdrant-local-mode"); print(f"[FAIL] Qdrant local mode: {type(exc).__name__}: {exc}")
for executable in ("tesseract", "ffmpeg", "ffprobe"):
    print(("[OK] " if shutil.which(executable) else "[OPTIONAL MISSING] ") + executable)
for module in ("fitz", "pytesseract", "faster_whisper", "cv2"):
    try:
        imported=importlib.import_module(module)
        print(f"[OPTIONAL OK] {module} {getattr(imported,'__version__','')}")
    except Exception:
        print(f"[OPTIONAL MISSING] {module}")
if failed:
    print("\nMissing/broken dependencies:",", ".join(failed)); raise SystemExit(1)
print("\nDependency check complete. Run preload_models.bat before a demo.")
