"""Run the full enterprise stack locally (backend + Streamlit + Celery + Beat) with sqlite.

Usage:
  python run_all.py

This script will:
 - Ensure the sqlite DB and enterprise RBAC users exist (calls backend.reset_db)
 - Start a uvicorn server for the FastAPI backend on port 8000
 - Start Celery Worker for background tasks
 - Start Celery Beat for scheduled reports and alerts
 - Start Streamlit for the frontend on port 8502
 - Open the Streamlit URL in the default browser
"""
from __future__ import annotations
import os
import subprocess
import sys
import time
import webbrowser
import signal

PY = sys.executable
ROOT = os.path.dirname(os.path.abspath(__file__))

def run_cmd(cmd, cwd=ROOT, env=None):
    return subprocess.Popen(cmd, cwd=cwd, env=env)

def main():
    print("🚀 Starting Lumen Enterprise Analytics Stack...")

    # Ensure env defaults for local dev
    os.environ.setdefault("DATABASE_URL", f"sqlite:///{os.path.join(ROOT, 'backend', 'dev.db')}")
    os.environ.setdefault("JWT_SECRET", "devsecret")
    os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
    os.environ.setdefault("PYTHONPATH", ".")

    # Check Redis connectivity
    try:
        import socket
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(1)
        s.connect(("localhost", 6379))
        s.close()
        print("✅ Redis detected on port 6379.")
    except:
        print("⚠️  Redis not found. Services will use SQLite fallback for messaging/tasks.")

    # 1) Re-initialize DB + RBAC Users (idempotent for testing)
    print("📦 Initializing database with Enterprise RBAC schema...")
    try:
        subprocess.check_call([PY, "backend/reset_db.py"], cwd=ROOT)
    except subprocess.CalledProcessError:
        print("Warning: Database initialization failed. Ensure you have the required dependencies.")

    # 1.1) Cleanup corrupted celerybeat-schedule files if they exist
    for f in ["celerybeat-schedule.bak", "celerybeat-schedule.dat", "celerybeat-schedule.dir"]:
        path = os.path.join(ROOT, f)
        if os.path.exists(path):
            try:
                os.remove(path)
                print(f"🧹 Cleaned up {f}")
            except Exception as e:
                print(f"⚠️ Could not remove {f}: {e}")

    processes = []

    # 2) Start backend
    backend_cmd = [PY, "-m", "uvicorn", "backend.app.main:app", "--port", "8000", "--reload"]
    print("🟢 Starting backend on port 8000...")
    processes.append(run_cmd(backend_cmd))

    # 3) Start Celery Worker
    worker_cmd = [PY, "-m", "celery", "-A", "backend.celery_worker.celery_app", "worker", "--loglevel=info", "-P", "solo"]
    print("🟢 Starting Celery Worker (background tasks)...")
    processes.append(run_cmd(worker_cmd))

    # 4) Start Celery Beat
    beat_cmd = [PY, "-m", "celery", "-A", "backend.celery_worker.celery_app", "beat", "--loglevel=info"]
    print("🟢 Starting Celery Beat (scheduler)...")
    processes.append(run_cmd(beat_cmd))

    # Wait briefly for services to boot
    time.sleep(3)

    # 5) Start Streamlit
    streamlit_cmd = [PY, "-m", "streamlit", "run", "app.py", "--server.port", "8502"]
    print("🟢 Starting Streamlit frontend on port 8502...")
    streamlit_proc = run_cmd(streamlit_cmd)
    processes.append(streamlit_proc)

    # 6) Open browser to Streamlit
    url = "http://localhost:8502"
    print(f"🌍 Opening dashboard at {url}...")
    try:
        webbrowser.open(url)
    except Exception:
        pass

    # Handle termination: forward SIGINT/SIGTERM to child processes
    def shutdown(signum, frame):
        print("\n🛑 Shutting down all processes...")
        for p in processes:
            if p and p.poll() is None:
                try:
                    # On Windows, terminate() works better for subprocesses
                    p.terminate()
                except Exception:
                    pass
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    # Monitor processes
    try:
        while True:
            for name, p in [("Backend", processes[0]), ("Worker", processes[1]), 
                            ("Beat", processes[2]), ("Streamlit", processes[3])]:
                if p.poll() is not None:
                    print(f"\n❌ Process '{name}' exited unexpectedly. Shutting down stack...")
                    shutdown(None, None)
            time.sleep(1)
    except KeyboardInterrupt:
        shutdown(None, None)

if __name__ == "__main__":
    main()




#python streamlit-dashboard/run_all.py
