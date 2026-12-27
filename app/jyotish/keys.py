"""Prints fresh random values for the Jyotish part of .env. Run: python -m app.jyotish.keys"""
import base64
import secrets


def code() -> str:
    return secrets.token_urlsafe(8).replace("-", "x").replace("_", "x")


if __name__ == "__main__":
    print(f"KAAMYA_API_KEY={secrets.token_urlsafe(24)}")
    print(f"KAAMYA_ADMIN_KEY={secrets.token_urlsafe(24)}")
    print(f"KAAMYA_WEBHOOK_SECRET={secrets.token_urlsafe(24)}")
    print(f"KAAMYA_DATA_KEY={base64.b64encode(secrets.token_bytes(32)).decode()}")
    print(f"KAAMYA_JYOTISH_ADMINS=Praneeth:{code()},Priyanka:{code()},Vinay:{code()}")
    print(f"KAAMYA_JYOTISH_REVIEWERS=Astrologer 1:{code()},Astrologer 2:{code()},Astrologer 3:{code()}")
