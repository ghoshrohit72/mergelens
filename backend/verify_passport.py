"""Usage: python verify_passport.py passport.json"""
import argparse
import json
from pathlib import Path
from app.engine import verify_passport
parser = argparse.ArgumentParser(description="Check the internal SHA-256 digest of a MergeLens passport.")
parser.add_argument("file",type=Path)
args = parser.parse_args()
try:
    valid = verify_passport(json.loads(args.file.read_text()))
except (ValueError, OSError, TypeError, AttributeError):
    valid = False
print("Digest matches" if valid else "Digest mismatch or invalid passport")
raise SystemExit(0 if valid else 1)
