import subprocess
import time
import datetime
import os
import sys

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def run_cmd(cmd_list):
    try:
        res = subprocess.run(cmd_list, cwd=REPO_DIR, capture_output=True, text=True, check=True)
        return res.stdout.strip()
    except subprocess.CalledProcessError as e:
        return f"Error: {e.stderr.strip()}"

def auto_push():
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    status = run_cmd(["git", "status", "--porcelain"])
    
    if not status or status.startswith("Error:"):
        print(f"[{timestamp}] Tidak ada perubahan di working directory. Skip commit.")
        return
        
    print(f"[{timestamp}] Terdeteksi perubahan:\n{status}")
    print(f"[{timestamp}] Menjalankan git add...")
    run_cmd(["git", "add", "."])
    
    commit_msg = f"chore(auto-sync): automated backup commit at {timestamp}"
    print(f"[{timestamp}] Menjalankan git commit...")
    commit_res = run_cmd(["git", "commit", "-m", commit_msg])
    print(commit_res)
    
    print(f"[{timestamp}] Menjalankan git push origin main...")
    push_res = run_cmd(["git", "push", "origin", "main"])
    print(push_res)
    print(f"[{timestamp}] Berhasil auto-push ke GitHub!")

if __name__ == "__main__":
    auto_push()
