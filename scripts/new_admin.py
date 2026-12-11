"""Set the operator's admin password locally, storing only its bcrypt hash."""
import getpass
import re
import sys

import bcrypt

from license_sahulat.dataset import ROOT


def main():
    if sys.argv[1:] == ["--from-stdin"]:
        password = sys.stdin.buffer.readline(256).rstrip(b"\r\n")
        confirmation = password
    else:
        password = getpass.getpass("Admin password (16–72 UTF-8 bytes): ").encode()
        confirmation = getpass.getpass("Confirm admin password: ").encode()
    if not 16 <= len(password) <= 72 or password != confirmation:
        raise SystemExit("Password requirements were not met or the values did not match.")
    path = ROOT / ".env"
    existing = path.read_text(encoding="utf-8") if path.is_file() else ""
    new_hash = bcrypt.hashpw(password, bcrypt.gensalt(rounds=12)).decode()
    entries = [line for line in existing.splitlines() if not re.match(r"^\s*(?:export\s+)?GRIPHENS_ADMIN_HASH\s*=", line)]
    entries.append(f"GRIPHENS_ADMIN_HASH='{new_hash}'")
    temporary = path.with_suffix(".env.new")
    temporary.write_text("\n".join(entries) + "\n", encoding="utf-8")
    temporary.replace(path)
    print("Admin password saved as a bcrypt hash. Restart Streamlit to load it.")


if __name__ == "__main__":
    main()
