#!/usr/bin/env python3
"""Fetch the U.S. Treasury daily par yield curve and write data/treasury.json.

Browsers cannot read home.treasury.gov directly (no cross-origin access), so the
deploy workflow runs this and the site reads the small JSON file it writes.
"""
import datetime, json, os, re, sys, urllib.request

URL = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml"
       "?data=daily_treasury_yield_curve&field_tdr_date_value_month=%s")
FIELDS = {"y5": "BC_5YEAR", "y7": "BC_7YEAR", "y10": "BC_10YEAR", "y30": "BC_30YEAR"}


def months(n):
    d = datetime.date.today().replace(day=1)
    out = []
    for _ in range(n):
        out.append("%04d%02d" % (d.year, d.month))
        d = (d - datetime.timedelta(days=1)).replace(day=1)
    return list(reversed(out))


def fetch(ym):
    req = urllib.request.Request(URL % ym, headers={"User-Agent": "Mozilla/5.0 (harborview-site rates fetch)"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8", "replace")


def main():
    series = {k: [] for k in FIELDS}
    for ym in months(4):
        try:
            xml = fetch(ym)
        except Exception as e:  # one bad month should not lose the rest
            print("warn: %s failed: %s" % (ym, e), file=sys.stderr)
            continue
        for entry in xml.split("<entry>")[1:]:
            dm = re.search(r"<d:NEW_DATE[^>]*>([^<]+)<", entry)
            if not dm:
                continue
            day = dm.group(1)[:10]
            for k, tag in FIELDS.items():
                m = re.search(r"<d:%s[^>]*>([^<]+)<" % tag, entry)
                if m and m.group(1).strip():
                    series[k].append({"d": day, "v": float(m.group(1))})
    for k in series:
        seen = {}
        for p in series[k]:
            seen[p["d"]] = p
        series[k] = [seen[d] for d in sorted(seen)][-120:]
    if not all(series[k] for k in series):
        print("error: no Treasury data parsed", file=sys.stderr)
        return 1
    out = {"updated": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
           "source": "U.S. Department of the Treasury, daily par yield curve rates"}
    out.update(series)
    os.makedirs("data", exist_ok=True)
    with open("data/treasury.json", "w") as f:
        json.dump(out, f, separators=(",", ":"))
    last = {k: series[k][-1] for k in series}
    print("ok:", json.dumps(last))
    return 0


if __name__ == "__main__":
    sys.exit(main())
