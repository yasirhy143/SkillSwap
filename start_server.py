import subprocess, time, sys, threading

def read_output(proc):
    for line in proc.stdout:
        print("[SERVER]", line.decode('utf-8', errors='replace').rstrip())

proc = subprocess.Popen(
    [sys.executable, "-u", "run.py"],
    cwd=r"E:\2nd website\SwapSkills",
    creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0,
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    bufsize=1,
)

t = threading.Thread(target=read_output, args=(proc,), daemon=True)
t.start()

time.sleep(8)
print("Server PID:", proc.pid)
print("Server poll:", proc.poll())

import urllib.request
try:
    r = urllib.request.urlopen("http://127.0.0.1:5000/", timeout=5)
    print(f"Homepage: {r.status}")
except Exception as e:
    print(f"Homepage error: {e}")

# keep alive
print("Server running. Press Ctrl+C to stop.")
while proc.poll() is None:
    time.sleep(2)
print("Server exited with code:", proc.returncode)
