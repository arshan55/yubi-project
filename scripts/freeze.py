import subprocess

sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
subprocess.run(["git", "tag", "submission", sha], check=True)
print(sha)
