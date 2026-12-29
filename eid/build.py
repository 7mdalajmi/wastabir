"""Checks where the Eid prayer is held in Kuwait (eid/kw.json) and writes what the app downloads (eid/v1).

    python3 eid/build.py                                        check, and write v1/KW.json and v1/index.json if anything changed
    python3 eid/build.py --eid fitr --time 6:19 --where all     first write down what the ministry has announced: --where all
                                                                (the grounds and the mosques) or mosques; --time "" if it gave none

kw.json holds `on`, the day it was last changed on; `eid`, the Eid the announcement is for ("fitr-1448", "adha-1448", or ""
while there is none yet); `time`, the prayer's hour in it ("6:19" or ""); `squares`, false when the prayer is in the mosques
alone; `zakat`, what one person gives at al-Fitr, `kwd` in dinars and `kg` in kilos of rice; and `list`, one ground a line:
    i its number (never given to another) · n its name · a its area · p where in it, in a few words ("" for none) · la, lo its place
A mistake stops the build and says which line it is on: the phones keep what they have.
"""
import argparse, datetime as dt, hashlib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE, OUT = os.path.join(HERE, "kw.json"), os.path.join(HERE, "v1")
LIST, INDEX = os.path.join(OUT, "KW.json"), os.path.join(OUT, "index.json")
KEYS = {"i", "n", "a", "p", "la", "lo"}
HEAD = ("on", "eid", "time", "squares", "zakat")
KUWAIT = dt.timezone(dt.timedelta(hours=3))


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None


def is_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def is_hour(x):
    """The Eid prayer comes a while after the sun is up: from a quarter past four in June to half past seven in January."""
    return isinstance(x, str) and bool(re.fullmatch(r"[4-8]:[0-5]\d", x))


def problems(book, today):
    """What is wrong with it, in words."""
    out = []
    try:
        if dt.date.fromisoformat(book["on"]) > today + dt.timedelta(days=1):
            out.append(f"on: {book['on']} is still to come")
    except (KeyError, TypeError, ValueError):
        out.append("on: a day is needed, like 2027-03-05")
    eid, time = book.get("eid"), book.get("time")
    if not isinstance(eid, str) or not re.fullmatch(r"((fitr|adha)-14\d\d)?", eid):
        out.append('eid: "fitr-1448", "adha-1448", or "" while nothing is announced')
    if time != "" and not is_hour(time):
        out.append('time: "6:19", or ""')
    if time and not eid:
        out.append("time: of which Eid? eid is empty")
    if not isinstance(book.get("squares"), bool):
        out.append("squares: true, or false when the prayer is in the mosques alone")
    z = book.get("zakat")
    if not isinstance(z, dict) or z.keys() != {"kwd", "kg"} or not all(map(is_number, z.values())) or not (0 < z["kwd"] <= 10 and 1 <= z["kg"] <= 5):
        out.append('zakat: {"kwd": 1, "kg": 2.5}')
    seen = {}
    for k, row in enumerate(book.get("list") or []):
        def wrong(what):
            out.append(f"line {k + 2} ({row.get('n') if isinstance(row, dict) else row}): {what}")
        if not isinstance(row, dict) or row.keys() != KEYS:
            wrong("the keys are i, n, a, p, la, lo")
            continue
        if not isinstance(row["i"], int) or isinstance(row["i"], bool):
            wrong("i: a number")
        elif row["i"] in seen:
            wrong(f"i: {row['i']} is line {seen[row['i']]}'s number")
        else:
            seen[row["i"]] = k + 2
        if not all(isinstance(row[w], str) for w in "nap") or not row["n"].strip() or not row["a"].strip():
            wrong("n, a and p: words")
        if not (is_number(row["la"]) and is_number(row["lo"]) and 28.4 <= row["la"] <= 30.2 and 46.4 <= row["lo"] <= 48.9):
            wrong("la, lo: not a place in Kuwait")
    if not seen:
        out.append("list: no grounds")
    return out


def source(book):
    """kw.json's own look: the announcement on the first line, and one ground a line, to be put right by hand."""
    head = ", ".join(f'"{k}": {json.dumps(book[k], ensure_ascii=False)}' for k in HEAD)
    rows = ",\n".join(json.dumps(r, ensure_ascii=False, separators=(", ", ": ")) for r in book["list"])
    return f'{{{head}, "list": [\n{rows}\n]}}\n'


# ---- which Eid is the next one

def hijri(day):
    """The tabular Hijri date, a day off at the most: enough to tell one Eid from the next."""
    n = day.toordinal() + 1721425 - 1948440 + 10632
    a = (n - 1) // 10631
    n = n - 10631 * a + 354
    j = (10985 - n) // 5316 * (50 * n // 17719) + n // 5670 * (43 * n // 15238)
    n = n - (30 - j) // 15 * (17719 * j // 50) - j // 16 * (15238 * j // 43) + 29
    month = 24 * n // 709
    return 30 * a + j - 30, month, n - 709 * month // 24


def coming(kind, today):
    """The Hijri year of the Eid that comes next, or was in the last days."""
    month, day = (10, 1) if kind == "fitr" else (12, 10)
    for k in range(-4, 360):
        y, m, d = hijri(today + dt.timedelta(days=k))
        if (m, d) == (month, day):
            return y
    raise ValueError(kind)


def announce(book, kind, time, where, today):
    kind = {"عيد الفطر": "fitr", "عيد الأضحى": "adha"}.get(kind, kind)
    book.update(on=today.isoformat(), eid=f"{kind}-{coming(kind, today)}", time=time.strip(), squares=where not in ("mosques", "المساجد فقط"))
    return book


# ---- what is published

def build(announced=None):
    today = dt.datetime.now(KUWAIT).date()
    try:
        book = read(SOURCE) or {}
    except json.JSONDecodeError as e:
        print(f"line {e.lineno}, letter {e.colno}: {e.msg}. A comma or a bracket, most likely. Nothing was published.", file=sys.stderr)
        return False
    if announced:
        book = announce(book, *announced, today)
    wrong = problems(book, today)
    if wrong:
        print("\n".join(wrong[:40]), file=sys.stderr)
        print(f"{len(wrong)} to put right. Nothing was published.", file=sys.stderr)
        return False
    if announced:
        with open(SOURCE, "w", encoding="utf-8") as f:
            f.write(source(book))
    raw = json.dumps({k: book[k] for k in (*HEAD, "list")}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    sha = hashlib.sha256(raw).hexdigest()[:16]
    if (read(INDEX) or {}).get("sha") == sha and os.path.exists(LIST) and open(LIST, "rb").read() == raw:
        print("nothing changed")
        return True
    os.makedirs(OUT, exist_ok=True)
    with open(LIST, "wb") as f:
        f.write(raw)
    with open(INDEX, "w", encoding="utf-8") as f:
        json.dump({"v": 1, "on": book["on"], "eid": book["eid"], "file": "KW.json", "sha": sha, "bytes": len(raw), "grounds": len(book["list"]),
                   "updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}, f, ensure_ascii=False, indent=1)
    print(f"{len(book['list'])} grounds · {book['eid'] or 'nothing announced yet'} · {book['time'] or 'no hour'} · {'grounds and mosques' if book['squares'] else 'mosques alone'}")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--eid", choices=["fitr", "adha", "عيد الفطر", "عيد الأضحى"])
    parser.add_argument("--time", default="")
    parser.add_argument("--where", choices=["all", "mosques", "المصليات والمساجد", "المساجد فقط"], default="all")
    a = parser.parse_args()
    sys.exit(0 if build((a.eid, a.time, a.where) if a.eid else None) else 1)
