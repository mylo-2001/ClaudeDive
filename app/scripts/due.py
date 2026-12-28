"""When a job at a set time has to run: the same rule on the computer and on the server."""
from __future__ import annotations

import re
import time


def due(job: dict, now: float) -> bool:
    """Its time came, at most three hours ago, and it was not done yet."""
    n = time.localtime(now)
    day = time.strftime("%Y-%m-%d", n)
    if job.get("last") == day or not (job["days"] == "all" or job["days"] == "work" and n.tm_wday < 5 or job["days"] in (str(n.tm_wday), day)):
        return False
    h, m = map(int, job["at"].split(":"))
    late = n.tm_hour * 60 + n.tm_min - h * 60 - m
    return 0 <= late < 180 and now > job.get("born", 0)


def over(job: dict, now: float) -> bool:
    return bool(re.match(r"\d{4}-", job["days"])) and (job.get("last") == job["days"] or job["days"] < time.strftime("%Y-%m-%d", time.localtime(now)))
