"""Checks the mosques of Kuwait (mosques/kw.json) and writes what the app downloads (mosques/v1).

    python3 mosques/build.py            check, and write v1/KW.json and v1/index.json if anything changed
    python3 mosques/build.py --fewer    the same, when many mosques are meant to go at once

kw.json holds `on`, the day the iqamas were taken on, and `list`, one mosque a line:
    i its number (never given to another) · n its name · a its area · la, lo its place
    q its five iqamas, Fajr, Dhuhr, Asr, Maghrib, Isha: minutes after the adhan, "12:15" for a fixed time, or null
    x 1 when it is closed (left out otherwise)
mosques/changes holds the iqamas worshippers reported and Hamad agreed to (reports.py), one file for a prayer of a mosque:
they are laid over the list for as long as it still gives what it gave then. A later list with another iqama has its own way.
A mistake stops the build and says which line it is on: the phones keep what they have.
"""
import datetime as dt, hashlib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE, OUT = os.path.join(HERE, "kw.json"), os.path.join(HERE, "v1")
LIST, INDEX = os.path.join(OUT, "KW.json"), os.path.join(OUT, "index.json")
CHANGES = os.path.join(HERE, "changes")
PRAYERS = ("fajr", "dhuhr", "asr", "maghrib", "isha")
KEYS = {"i", "n", "a", "la", "lo", "q", "x"}


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None


def is_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def is_iqama(x):
    if x is None:
        return True
    if isinstance(x, str):
        return bool(re.fullmatch(r"([01]?\d|2[0-3]):[0-5]\d", x))
    return isinstance(x, int) and not isinstance(x, bool) and 0 <= x <= 90


def problems(book, today):
    """What is wrong with it, in words."""
    out = []
    try:
        on = dt.date.fromisoformat(book["on"])
        if on > today + dt.timedelta(days=1):
            out.append(f"on: {book['on']} is still to come")
    except (KeyError, TypeError, ValueError):
        out.append("on: a day is needed, like 2027-01-31")
    seen = {}
    for k, row in enumerate(book.get("list") or []):
        def wrong(what):
            out.append(f"line {k + 2} ({row.get('n') if isinstance(row, dict) else row}): {what}")
        if not isinstance(row, dict) or KEYS - {"x"} - row.keys() or row.keys() - KEYS:
            wrong("the keys are i, n, a, la, lo, q, and x for a closed one")
            continue
        if not isinstance(row["i"], int) or isinstance(row["i"], bool):
            wrong("i: a number")
        elif row["i"] in seen:
            wrong(f"i: {row['i']} is line {seen[row['i']]}'s number")
        else:
            seen[row["i"]] = k + 2
        if not isinstance(row["n"], str) or not isinstance(row["a"], str) or not row["a"].strip():
            wrong("n and a: words")
        if not (is_number(row["la"]) and is_number(row["lo"]) and 28.4 <= row["la"] <= 30.2 and 46.4 <= row["lo"] <= 48.9):
            wrong("la, lo: not a place in Kuwait")
        if not isinstance(row["q"], list) or len(row["q"]) != 5 or not all(map(is_iqama, row["q"])):
            wrong('q: five iqamas, each 0 to 90 minutes, "12:15", or null')
        if row.get("x", 1) != 1:
            wrong("x: 1, or left out")
    if not seen:
        out.append("list: no mosques")
    return out


def applied(book, folder=None):
    """The list with the changes he has agreed to laid over it, and what is wrong with them."""
    folder, rows, wrong = folder or CHANGES, {r["i"]: dict(r, q=list(r["q"])) for r in book["list"]}, []
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if not name.endswith(".json"):
            continue
        try:
            c = read(os.path.join(folder, name))
            mosque, place, was, now = c["mosque"], PRAYERS.index(c["prayer"]), c["was"], c["now"]
        except (KeyError, TypeError, ValueError):
            wrong.append(f"changes/{name}: mosque, prayer, was and now are needed")
            continue
        if now is None or not is_iqama(now) or not is_iqama(was):
            wrong.append(f"changes/{name}: was and now, each 0 to 90 minutes or \"12:15\"")
        elif mosque in rows and rows[mosque]["q"][place] == was:
            rows[mosque]["q"][place] = now
    return {**book, "list": [rows[r["i"]] for r in book["list"]]}, wrong


def compact(book):
    return json.dumps(book, ensure_ascii=False, separators=(",", ":"))


def source(book):
    """kw.json's own look: one mosque a line, to be read and put right by hand."""
    rows = ",\n".join(json.dumps(r, ensure_ascii=False, separators=(", ", ": ")) for r in book["list"])
    return f'{{"on": "{book["on"]}", "list": [\n{rows}\n]}}\n'


def changes(old, new):
    a, b = {r["i"]: r for r in old}, {r["i"]: r for r in new}
    both = a.keys() & b.keys()
    return (f"new {len(b.keys() - a.keys())} · gone {len(a.keys() - b.keys())} · "
            f"other iqamas {sum(a[i]['q'] != b[i]['q'] for i in both)} · "
            f"other places {sum((a[i]['la'], a[i]['lo']) != (b[i]['la'], b[i]['lo']) for i in both)} · "
            f"other names {sum((a[i]['n'], a[i]['a']) != (b[i]['n'], b[i]['a']) for i in both)} · "
            f"closed {sum('x' in r for r in old)} → {sum('x' in r for r in new)}")


def build(fewer=False):
    try:
        book = read(SOURCE) or {}
    except json.JSONDecodeError as e:
        print(f"line {e.lineno}, letter {e.colno}: {e.msg}. A comma or a bracket, most likely. Nothing was published.", file=sys.stderr)
        return False
    wrong = problems(book, dt.date.today())
    if not wrong:
        book, wrong = applied(book)
    old = (read(LIST) or {}).get("list") or []
    if old and len(book.get("list") or []) < len(old) * 0.9 and not fewer:
        wrong.append(f"list: {len(old)} mosques are now {len(book['list'])}. If that is meant: --fewer")
    if wrong:
        print("\n".join(wrong[:40]), file=sys.stderr)
        print(f"{len(wrong)} to put right. Nothing was published.", file=sys.stderr)
        return False
    text = compact({"on": book["on"], "list": book["list"]})
    raw = text.encode("utf-8")
    sha = hashlib.sha256(raw).hexdigest()[:16]
    if (read(INDEX) or {}).get("sha") == sha and os.path.exists(LIST) and open(LIST, "rb").read() == raw:
        print("nothing changed")
        return True
    os.makedirs(OUT, exist_ok=True)
    with open(LIST, "wb") as f:
        f.write(raw)
    with open(INDEX, "w", encoding="utf-8") as f:
        json.dump({"v": 1, "on": book["on"], "file": "KW.json", "sha": sha, "bytes": len(raw), "mosques": len(book["list"]),
                   "updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}, f, ensure_ascii=False, indent=1)
    print(f"{len(old)} → {len(book['list'])} mosques, as they were on {book['on']}: {changes(old, book['list'])}")
    return True


if __name__ == "__main__":
    sys.exit(0 if build("--fewer" in sys.argv) else 1)
