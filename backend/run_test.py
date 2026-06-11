import subprocess, time, urllib.request, json, os, sys
cwd = os.path.dirname(os.path.abspath(__file__))
os.chdir(cwd)
for fname in ["codex_sync.db"]:
    if os.path.exists(fname): os.remove(fname)
env = os.environ.copy()
env["SECRET_KEY"] = "test-dev-key-change-in-prod"
errfile = os.path.join(cwd, "server_stderr.log")
proc = subprocess.Popen(
    [sys.executable, "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"],
    cwd=cwd, env=env, stdout=subprocess.DEVNULL, stderr=open(errfile, "w"))
time.sleep(5)
try:
    r = urllib.request.urlopen("http://localhost:8000/health", timeout=2)
    print("Health:", r.status)
except Exception as e:
    print("Server failed:", e)
    proc.kill()
    sys.exit(1)
try:
    r = urllib.request.urlopen(urllib.request.Request(
        "http://localhost:8000/api/auth/register",
        data=json.dumps({"email":"test@test.com","password":"test123"}).encode(),
        headers={"Content-Type":"application/json"}))
    print("Register:", r.status, json.loads(r.read()))
except urllib.error.HTTPError as e:
    print("Register ERROR", e.code)
print()
print("=== SERVER STDERR LOG ==="")
with open(errfile) as ef:
    print(ef.read(3000))
proc.terminate()
proc.wait(timeout=5)
