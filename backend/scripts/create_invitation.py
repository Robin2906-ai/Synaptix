"""Generate one random pilot invitation locally. Never redirect output into Git."""
import hashlib
import secrets


def main():
    token = secrets.token_urlsafe(32)
    print("Share privately with one tester:", token)
    print("Add only this digest to SYNAPTIX_INVITE_TOKEN_HASHES:")
    print(hashlib.sha256(token.encode("ascii")).hexdigest())


if __name__ == "__main__":
    main()
