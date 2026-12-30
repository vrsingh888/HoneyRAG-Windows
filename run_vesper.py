"""Launch the Windows-native portal and Streamlit UI; stop both cleanly."""
from __future__ import annotations
import os, subprocess, sys, time, urllib.error, urllib.request, webbrowser
from pathlib import Path
from config import HOST, PORTAL_PORT, STREAMLIT_PORT
BASE=Path(__file__).resolve().parent

def wait_http(url: str, process: subprocess.Popen, timeout: int = 45) -> bool:
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        if process.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(url,timeout=1) as response:
                if 200 <= response.status < 500:
                    return True
        except (urllib.error.URLError, TimeoutError, OSError):
            time.sleep(0.5)
    return False

def main():
    env=os.environ.copy(); env.setdefault("PYTHONUTF8","1")
    processes=[]
    try:
        portal=subprocess.Popen([sys.executable,"server.py"],cwd=BASE,env=env)
        processes.append(portal)
        if not wait_http(f"http://{HOST}:{PORTAL_PORT}/health",portal):
            raise RuntimeError("Flask portal did not become healthy. Check logs/ and port availability.")
        ui=subprocess.Popen([sys.executable,"-m","streamlit","run","app.py",
            f"--server.address={HOST}",f"--server.port={STREAMLIT_PORT}",
            "--server.headless=true","--browser.gatherUsageStats=false"],cwd=BASE,env=env)
        processes.append(ui)
        ui_url=f"http://{HOST}:{STREAMLIT_PORT}"
        if not wait_http(ui_url+"/_stcore/health",ui):
            raise RuntimeError("Streamlit did not become ready. Check logs/ and port availability.")
        print("\nHoneyRAG / Vesper Sentinel is ready")
        print(f"Sentinel UI:  {ui_url}")
        print(f"Login portal: http://{HOST}:{PORTAL_PORT}/login")
        print(f"SOC web view: http://{HOST}:{PORTAL_PORT}/dashboard")
        print("Press Ctrl+C in this window to stop both services.\n")
        try: webbrowser.open(ui_url)
        except Exception: pass
        while all(p.poll() is None for p in processes): time.sleep(1)
        codes=[p.returncode for p in processes if p.returncode not in (0,None)]
        if codes: raise RuntimeError(f"A service exited unexpectedly: {codes}")
    except KeyboardInterrupt:
        print("Stopping HoneyRAG services…")
    finally:
        for proc in processes:
            if proc.poll() is None: proc.terminate()
        for proc in processes:
            try: proc.wait(timeout=8)
            except subprocess.TimeoutExpired: proc.kill()

if __name__=="__main__": main()
