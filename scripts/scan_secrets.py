import re
import subprocess
from pathlib import Path

PATTERNS = {
    "Google API key": r"AIza[0-9A-Za-z_-]{35}",
    "Twilio account SID": r"AC[a-fA-F0-9]{32}",
    "GitHub token": r"gh[pousr]_[A-Za-z0-9]{30,}",
    "Private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "Hardcoded credential": (
        r"""(?i)["']?(?:api_key|auth_token|smtp_password|"""
        r"""auth_secret_key|notification_admin_token|"""
        r"""gemini_api_key|twilio_auth_token)["']?\s*"""
        r"""[:=]\s*["'][^"'\n]{12,}["']"""
    ),
}

EXTENSIONS = {
    ".py", ".js", ".html", ".css", ".json",
    ".ipynb", ".txt", ".md", ".yaml", ".yml",
    ".toml", ".csv", ".sh"
}

result = subprocess.check_output([
    "git", "ls-files", "-z",
    "--cached", "--others", "--exclude-standard"
])

files = set(result.decode().split("\0"))

findings = 0
scanned = 0
errors = 0

for name in sorted(files):

    if not name:
        continue

    path = Path(name)

    if not path.is_file():
        continue

    if path.name.startswith(".env") and path.name != ".env.example":
        print(f"WARNING: Private environment file visible: {path}")
        findings += 1
        continue

    if path.suffix.lower() not in EXTENSIONS:
        continue

    try:
        content = path.read_text(encoding="utf-8")
    except (UnicodeError, OSError):
        print(f"Unable to scan: {path}")
        errors += 1
        continue

    scanned += 1

    for label, pattern in PATTERNS.items():

        for match in re.finditer(pattern, content):

            line = content.count("\n", 0, match.start()) + 1

            print(f"WARNING: {label} | {path}:{line}")

            findings += 1

print("\n" + "=" * 50)
print("DISASTERGUARD AI - SECURITY SCAN")
print("=" * 50)

print("Files scanned:", scanned)
print("Potential secrets:", findings)
print("Read errors:", errors)

if findings or errors:
    print("STATUS: REVIEW REQUIRED")
    raise SystemExit(1)

print("STATUS: PASSED - No matching secret patterns")