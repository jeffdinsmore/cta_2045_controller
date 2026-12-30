"""Install IANA leap seconds for the current station user, outside the checkout."""
import hashlib
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from datetime import datetime, timezone
from urllib.request import urlopen

URL = "https://data.iana.org/time-zones/tzdb/leap-seconds.list"
NTP_EPOCH = 2208988800
LIMIT = 128 * 1024


def validate(data, now):
    """Check IANA's NTP format, content checksum and UTC validity."""
    if len(data) > LIMIT:
        raise ValueError("oversized leap-second file")
    # HTTPS authenticates the source. The file's SHA-1 detects damaged data.
    digest = hashlib.sha1(usedforsecurity=False)
    metadata = {}
    entries = {}
    expected = None
    previous = 0
    for line in data.decode("ascii").splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("#h"):
            words = line[2:].split()
            if expected or len(words) != 5 or not all(re.fullmatch(r"[a-fA-F0-9]{1,8}", w) for w in words):
                raise ValueError("invalid checksum field")
            expected = "".join(w.lower().zfill(8) for w in words)
        elif line.startswith(("#@", "#$")):
            key = line[:2]
            value = line[2:].partition("#")[0].strip()
            if key in metadata or not value.isdecimal():
                raise ValueError("invalid issue or expiration field")
            metadata[key] = int(value)
            digest.update(value.encode())
        elif not line.startswith("#"):
            fields = line.partition("#")[0].split()
            if len(fields) != 2 or not all(f.isdecimal() for f in fields):
                raise ValueError("malformed leap-second entry")
            stamp, offset = map(int, fields)
            if stamp <= previous or stamp % 86400 or offset > 1000 or (
                previous and abs(offset - entries[previous]) != 1
            ):
                raise ValueError("invalid date or offset sequence")
            entries[stamp] = offset
            previous = stamp
            digest.update("".join(fields).encode())
    if not expected or digest.hexdigest() != expected:
        raise ValueError("missing or incorrect IANA checksum")
    if entries.get(3124137600) != 32 or entries.get(3692217600) != 37:
        raise ValueError("missing CTA leap-second history")
    issued = metadata.get("#$", 0)
    expires = metadata.get("#@", 0)
    if not 0 < issued <= now + NTP_EPOCH < expires or previous >= expires:
        raise ValueError("table expired or not current, check the station clock")
    return expires - NTP_EPOCH, issued


def install(data, path, now):
    expires, issued = validate(data, now)
    date = datetime.fromtimestamp(expires, timezone.utc).isoformat()
    if path.exists():
        try:
            old = validate(path.read_bytes(), now)
        except ValueError:
            pass  # A damaged or expired copy can be replaced.
        else:
            if expires < old[0] or issued < old[1]:
                raise ValueError("download is older than the installed controller table")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temporary = Path(f.name)
    try:
        temporary.write_bytes(data)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    print(f"Installed {path} (expires {date}, {(expires-now)//86400} full days remaining)")
    if expires - now <= 30 * 86400:
        print("Warning: IANA table expires within 30 days. Check again soon.")


def main():
    try:
        with urlopen(URL, timeout=20) as response:
            if not response.geturl().startswith("https://"):
                raise ValueError("insecure redirect")
            data = response.read(LIMIT + 1)
        install(data, Path.home() / ".local/share/cta2045/leap-seconds.list", int(time.time()))
    except (OSError, ValueError, OverflowError) as exc:
        sys.exit(f"Leap-second update failed: {exc}")


if __name__ == "__main__":
    main()
