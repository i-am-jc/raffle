"""Hard-coded super-admins, stored only as salted HMAC-SHA256 hashes."""
import hashlib
import hmac

SALT = bytes.fromhex("089b1be2403b584eb7a2d170edaf342d")

# Generate entries with: python scripts/hash_email.py someone@example.com
SUPER_ADMIN_HASHES = frozenset({
    "a4c07362d83d9dd7ff6d9d892b8c7efb64e002cdbe52a40f112a4f15d3ddb53c",
    "eec144721cf53c069fb3d9e41d967f2085c5d72b5eaa9318d92efb82e1f16b17",
})


def hash_email(email: str) -> str:
    return hmac.new(SALT, email.strip().lower().encode(), hashlib.sha256).hexdigest()


def is_super_admin(email: str | None) -> bool:
    if not email:
        return False
    digest = hash_email(email)
    return any(hmac.compare_digest(digest, h) for h in SUPER_ADMIN_HASHES)
