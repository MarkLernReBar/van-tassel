"""Rebuilds plugin/scripts/zones.txt from this computer's time zone files: each rule, then the places that follow it.
For computers that have no zone data of their own, which is most Windows ones. Run it on Linux or a Mac."""
import collections, os, zoneinfo

here = os.path.dirname(os.path.abspath(__file__))
rules = collections.defaultdict(list)
for name in sorted(zoneinfo.available_timezones()):
    if name.startswith(("Etc/", "SystemV/", "posix", "right")) and name != "Etc/UTC" or name in ("Factory", "localtime", "posixrules"):
        continue
    for root in zoneinfo.TZPATH:
        p = os.path.join(root, *name.split("/"))
        if os.path.exists(p):
            with open(p, "rb") as f:
                rules[f.read().rstrip(b"\n").rsplit(b"\n", 1)[1].decode()].append(name)
            break
with open(os.path.join(here, "..", "plugin", "scripts", "zones.txt"), "w", encoding="utf-8", newline="\n") as f:
    for r, names in sorted(rules.items()):
        f.write(r + " " + " ".join(names) + "\n")
