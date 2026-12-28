"""Reads the iqamas worshippers have reported (CloudKit) and asks for each that enough of them agree on: one pull request.

    python3 mosques/reports.py          read, and open the pull requests
    python3 mosques/reports.py --dry    read, and only say what they would be

A report is a mosque, a prayer and the minutes from the adhan to the iqama. Apple keeps them in the app's public
database and gives every person one number of his own there, so nobody counts twice. When PEOPLE of them have sent the
same minutes in DAYS days, the change is written to mosques/changes in a branch of its own. Nothing reaches a phone
until that is merged, on GitHub or in the app. A decision, yes or no, starts the count for that prayer over.

Needs CK_KEY_ID and CK_PRIVATE_KEY (the server-to-server key of the CloudKit Console); without them it does nothing.
"""
import base64, collections, datetime as dt, hashlib, json, os, subprocess, sys, tempfile, urllib.error, urllib.request

import build

CONTAINER = "iCloud.Hmd.Wastabir2"
PATH = f"/database/1/{CONTAINER}/production/public/records/query"
OWNER, REPO = "7mdalajmi", "7mdalajmi/wastabir"
PEOPLE, DAYS = 3, 30
NAMES = {"fajr": "الفجر", "dhuhr": "الظهر", "asr": "العصر", "maghrib": "المغرب", "isha": "العشاء"}

Report = collections.namedtuple("Report", "mosque prayer minutes who at")


# MARK: what to ask for

def decide(reports, book, decided, now, people=PEOPLE):
    """The changes enough people agree on: [{mosque, prayer, was, now, people}].
    decided: {(mosque, prayer): when he last said yes or no}."""
    rows = {r["i"]: r for r in book["list"]}
    since = now - dt.timedelta(days=DAYS)
    votes = {}
    for r in sorted(reports, key=lambda r: r.at):
        key = (r.mosque, r.prayer)
        if r.mosque not in rows or r.prayer not in build.PRAYERS or not r.who:
            continue
        if isinstance(r.minutes, bool) or not isinstance(r.minutes, int) or not 0 <= r.minutes <= 90:
            continue
        if not since <= r.at <= now + dt.timedelta(minutes=10) or r.at <= decided.get(key, since):
            continue
        votes.setdefault(key, {})[r.who] = r.minutes  # his last word
    out = []
    for (mosque, prayer), said in sorted(votes.items()):
        (minutes, count), *rest = collections.Counter(said.values()).most_common()
        was = rows[mosque]["q"][build.PRAYERS.index(prayer)]
        if count < people or minutes == was or (rest and rest[0][1] == count):
            continue
        out.append({"mosque": mosque, "prayer": prayer, "was": was, "now": minutes, "people": count})
    return out


def branch(change):
    return f"iqama/{change['mosque']}-{change['prayer']}-{change['now']}"


def spoken(rule):
    if rule is None:
        return "غير معروفة"
    return f"الساعة {rule}" if isinstance(rule, str) else f"بعد الأذان بـ {rule} د"


def words(change, row):
    title = f"إقامة {NAMES[change['prayer']]} في {row['n']} ({row['a']}): {spoken(change['now'])}"
    body = (f"**{row['n']}** · {row['a']}\n\n| | إقامة {NAMES[change['prayer']]} |\n|---|---|\n| الحين | {spoken(change['was'])} |\n"
            f"| الجديد | {spoken(change['now'])} |\n\nأرسلها {change['people']} من المصلين.\n\n"
            f"Merge = موافق وتنزل لكل الأجهزة. Close = مرفوض.\n\n<!-- iqama {json.dumps(change, separators=(',', ':'))} -->")
    return title, body


# MARK: CloudKit

def sign(message, key):
    with tempfile.NamedTemporaryFile("w", suffix=".pem") as f:
        os.chmod(f.name, 0o600)
        f.write(key.strip() + "\n")
        f.flush()
        return subprocess.run(["openssl", "dgst", "-sha256", "-sign", f.name], input=message.encode(), check=True, capture_output=True).stdout


def ask(body, key_id, key):
    raw = json.dumps(body).encode()
    date = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    digest = base64.b64encode(hashlib.sha256(raw).digest()).decode()
    request = urllib.request.Request("https://api.apple-cloudkit.com" + PATH, data=raw, headers={
        "Content-Type": "application/json",
        "X-Apple-CloudKit-Request-KeyID": key_id,
        "X-Apple-CloudKit-Request-ISO8601Date": date,
        "X-Apple-CloudKit-Request-SignatureV1": base64.b64encode(sign(f"{date}:{digest}:{PATH}", key)).decode()})
    try:
        with urllib.request.urlopen(request, timeout=60) as answer:
            return json.load(answer)
    except urllib.error.HTTPError as e:
        sys.exit(f"CloudKit said {e.code}: {e.read(600).decode(errors='replace')}")


def parse(record):
    """nil fields or another shape: no report."""
    try:
        f = record["fields"]
        return Report(f["mosque"]["value"], f["prayer"]["value"], f["minutes"]["value"], record["created"]["userRecordName"],
                      dt.datetime.fromtimestamp(record["modified"]["timestamp"] / 1000, dt.timezone.utc))
    except (KeyError, TypeError, ValueError):
        return None


def fetch(key_id, key, now):
    since = int((now - dt.timedelta(days=DAYS)).timestamp() * 1000)
    body = {"resultsLimit": 200, "query": {"recordType": "IqamaReport", "filterBy": [
        {"comparator": "GREATER_THAN", "fieldName": "at", "fieldValue": {"value": since, "type": "TIMESTAMP"}}]}}
    out = []
    while True:
        answer = ask(body, key_id, key)
        out += filter(None, map(parse, answer.get("records", [])))
        if not answer.get("continuationMarker"):
            return out
        body["continuationMarker"] = answer["continuationMarker"]


# MARK: GitHub

def run(*command):
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout


def pulls():
    """Our own: from a branch of this repository, never from somebody's copy of it."""
    pages = json.loads(run("gh", "api", "--paginate", "--slurp", f"repos/{REPO}/pulls?state=all&per_page=100"))
    return [p for page in pages for p in page
            if p["head"]["ref"].startswith("iqama/") and (p["head"]["repo"] or {}).get("full_name") == REPO]


def key_of(pull):
    mosque, prayer, _ = pull["head"]["ref"].removeprefix("iqama/").split("-")
    return int(mosque), prayer


def decisions(all_pulls):
    out = {}
    for p in all_pulls:
        if p["closed_at"]:
            at = dt.datetime.fromisoformat(p["closed_at"].replace("Z", "+00:00"))
            out[key_of(p)] = max(at, out.get(key_of(p), at))
    return out


def kept(change, source, today):
    """What goes into mosques/changes. Its `was` is what kw.json itself gives, under any change agreed to before this one:
    build.py lays the new one over that."""
    given = next(r for r in source["list"] if r["i"] == change["mosque"])["q"][build.PRAYERS.index(change["prayer"])]
    return {**change, "was": given, "on": today.isoformat()}


def propose(change, row, source, today):
    name, (title, body) = branch(change), words(change, row)
    path = os.path.join(build.CHANGES, f"{change['mosque']}-{change['prayer']}.json")
    run("git", "checkout", "-q", "-B", name, "origin/main")
    with open(path, "w", encoding="utf-8") as f:
        f.write(json.dumps(kept(change, source, today), ensure_ascii=False) + "\n")
    run("git", "add", path)
    run("git", "commit", "-q", "-m", title)
    run("git", "push", "-q", "-f", "origin", name)
    run("git", "checkout", "-q", "main")
    print(run("gh", "pr", "create", "--base", "main", "--head", name, "--title", title, "--body", body, "--assignee", OWNER, "--reviewer", OWNER).strip())


def main():
    key_id, key = os.environ.get("CK_KEY_ID", "").strip(), os.environ.get("CK_PRIVATE_KEY", "")
    if not key_id or not key.strip():
        return print("no CloudKit key yet: nothing to do")
    now = dt.datetime.now(dt.timezone.utc)
    source = build.read(build.SOURCE)
    book = build.applied(source)[0]
    reports = fetch(key_id, key, now)
    ours = pulls()
    changes = decide(reports, book, decisions(ours), now)
    waiting = {p["head"]["ref"]: p for p in ours if p["state"] == "open"}
    print(f"{len(reports)} reports · {len(changes)} agreed on · {len(waiting)} waiting")
    rows = {r["i"]: r for r in book["list"]}
    for change in changes:
        if branch(change) in waiting:
            continue
        print(branch(change), change)
        if "--dry" in sys.argv:
            continue
        # one question at a time for a prayer: another answer has overtaken this one
        stale = [p for p in waiting.values() if key_of(p) == (change["mosque"], change["prayer"])]
        propose(change, rows[change["mosque"]], source, now.date())
        for p in stale:
            run("gh", "pr", "close", str(p["number"]), "--delete-branch", "--comment", "وصل وقت أحدث من المصلين.")


if __name__ == "__main__":
    main()
