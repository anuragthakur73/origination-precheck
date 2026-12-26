# Login keys for the hosted demo (ADR-040): one key per guest, good until a date, with which the guest acts as the officer, the authority or the releaser.
#
#   python -m hosted_demo.keys new guest1 --days 30     prints the key ONCE; its fingerprint goes into demo-guests.json
#   python -m hosted_demo.keys list
#   python -m hosted_demo.keys remove guest1
#   python -m hosted_demo.keys secret                   the line for `fly secrets import`: fingerprints and dates, no key
#
# demo-guests.json stays on your machine (.gitignore). It holds no key: a lost key cannot be looked up, only replaced.
import argparse, base64, binascii, datetime, json, os, pathlib, re, secrets

from hosted_demo.spend import IST
from precheck.auth import ConfigError, key_hash

FILE = pathlib.Path(__file__).resolve().parent.parent / "demo-guests.json"
NAME = re.compile(r"[a-z][a-z0-9]{1,19}")
ROLES = {"officer": "officer", "authority": "authority", "releaser": "authority"}        # who the guest acts as -> the service's role

def check(guests) -> dict:
    if not isinstance(guests, dict):
        raise ConfigError("the guests are not a list of names")
    for name, g in guests.items():
        if not NAME.fullmatch(name) or not isinstance(g, dict) or set(g) != {"key", "until"} or not re.fullmatch(r"[0-9a-f]{64}", str(g["key"])):
            raise ConfigError(f"guest {name[:20]!r}: a name of 2 to 20 small letters and digits, the key's SHA-256, and a last day")
        try:
            datetime.date.fromisoformat(g["until"])
        except (TypeError, ValueError):
            raise ConfigError(f"guest {name}: the last day is not a date") from None
    if len({g["key"] for g in guests.values()}) < len(guests):
        raise ConfigError("two guests have the same key")
    return guests

def from_env(env=os.environ) -> dict:
    raw = env.get("DEMO_GUESTS")
    if not raw:
        raise ConfigError("DEMO_GUESTS is not set: without guests nobody could sign in; refusing to start")
    try:
        return check(json.loads(base64.b64decode(raw, validate=True)))
    except (binascii.Error, ValueError):
        raise ConfigError("DEMO_GUESTS is not what `python -m hosted_demo.keys secret` prints") from None

def today() -> datetime.date:
    return datetime.datetime.now(IST).date()

def new(guests: dict, name: str, days: int) -> str:
    if not NAME.fullmatch(name):
        raise SystemExit("the name: 2 to 20 small letters and digits, such as guest1")
    key = secrets.token_urlsafe(32)
    guests[name] = {"key": key_hash(key), "until": (today() + datetime.timedelta(days=days)).isoformat()}
    return key

def secret(guests: dict) -> str:
    return "DEMO_GUESTS=" + base64.b64encode(json.dumps(check(guests), sort_keys=True).encode()).decode()

def main(argv=None) -> None:
    p = argparse.ArgumentParser(description="Login keys for the hosted demo (ADR-040)")
    sub = p.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("new"); n.add_argument("name"); n.add_argument("--days", type=int, default=30, choices=range(1, 366), metavar="1-365")
    sub.add_parser("remove").add_argument("name")
    sub.add_parser("list"); sub.add_parser("secret")
    a = p.parse_args(argv)
    guests = check(json.loads(FILE.read_text(encoding="utf-8"))) if FILE.exists() else {}
    if a.cmd == "secret":
        if not guests:
            raise SystemExit("no guests yet: python -m hosted_demo.keys new guest1")
        return print(secret(guests))
    if a.cmd == "list":
        return print("\n".join(f"{k}  until {g['until']}" for k, g in guests.items()) or "no guests")
    if a.cmd == "new":
        key = new(guests, a.name, a.days)
        print(f"Key for {a.name}, good until {guests[a.name]['until']} (shown once, stored nowhere):\n\n  {key}\n")
    elif guests.pop(a.name, None) is None:
        raise SystemExit(f"no guest {a.name}")
    FILE.write_text(json.dumps(guests, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("Now send the list to Fly:  python -m hosted_demo.keys secret | fly secrets import -a loan-agents-demo")

if __name__ == "__main__":
    main()
