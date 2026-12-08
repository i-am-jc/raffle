"""Print the salted hash for an email: python scripts/hash_email.py someone@example.com"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from admins import hash_email  # noqa: E402

for email in sys.argv[1:]:
    print(f"{email}: {hash_email(email)}")
