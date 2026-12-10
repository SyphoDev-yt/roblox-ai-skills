"""saves.py - funnel, economy, progress and mailbox check from the game's LIVE saves (read-only).

The Analytics API says how many players come back; it cannot say where new players stop or what
they hold. The saves can: every roblox-liveops game keeps a funnel ledger in each save
(save.liveops.steps = funnel name -> last step index reached, "_onboarding" for the onboarding
funnel), and the save holds the currencies and progress themselves. This script reads every save
of the live player store, never writes, and reports:

  * the onboarding funnel per cohort (split at the dates in <game>/design/health.json "cohorts",
    e.g. the release of an onboarding change), each step's conversion with a 95% range, and the
    biggest drop;
  * the open liveops changes (liveops/changes.md "result: open") measured before vs after;
  * every other funnel (pooled), the economy fields (median / quartiles / share at zero),
    purchases (payers), progress fields and how many players came back for a second session;
  * the mailbox notes newer than the last run.

Two ways to read the saves, tried in this order:
  1. Open Cloud data stores, when ROBLOX_GROUP_KEY (a group-owned game) or ROBLOX_ANALYTICS_KEY has the
     data-store scopes (universe-datastores.objects:list + :read). Needs no Studio. Check your first cloud
     result against a Studio run.
  2. Roblox Studio with the place open and the Studio MCP connected (the create-roblox-game
     studio_mcp.py client): a generated Luau reads the store and hands back compact rows in pages.

Settings: the stores, funnels and universe come from <game>/design/liveops.json (roblox-liveops' contract);
<game>/design/health.json adds the economy/progress field paths and can stand in for liveops.json in a game
without it (universe_id, player_store, onboarding_steps, funnels). See SKILL.md, Setup.

Usage:
  python saves.py <game_dir> [--source auto|studio|cloud] [--studio <name>] [--dm Edit|Server]

Writes <game>/work/stats/funnels/saves_<date>_<time>.json and <game>/work/stats/reports/funnel_<date>.md
and prints the report.
"""
import argparse
import datetime as dt
import glob
import json
import time
import math
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO_MCP = os.environ.get("CREATE_ROBLOX_GAME_SCRIPTS") or os.path.expanduser("~/.claude/skills/create-roblox-game/scripts")
PAGE = 40  # rows per Studio call (the MCP return value is capped at a few thousand characters)


# ---------------------------------------------------------------- config

def load_cfg(game):
    # design/liveops.json (roblox-liveops' contract) is the default source of the stores, funnels and universe.
    # A game without it describes its own saves in design/health.json: "universe_id", "player_store",
    # "onboarding_steps" (list of step keys) and optionally "funnels", "feedback_store", "log_store".
    lp = os.path.join(game, "design", "liveops.json")
    hp = os.path.join(game, "design", "health.json")
    lo = json.load(open(lp, encoding="utf-8")) if os.path.exists(lp) else {}
    h = json.load(open(hp, encoding="utf-8")) if os.path.exists(hp) else {}
    if not lo and not h:
        sys.exit(f"no design/liveops.json or design/health.json in {game}: see SKILL.md (Setup, the saves check)")
    stores = lo.get("stores") or {}
    universe = h.get("universe_id") or (lo.get("place") or {}).get("universe_id") or os.environ.get("ROBLOX_UNIVERSE_ID")
    if not universe:
        sys.exit("no universe id: set place.universe_id in design/liveops.json, universe_id in design/health.json, "
                 "or the ROBLOX_UNIVERSE_ID environment variable")
    if not (h.get("player_store") or stores.get("Player")):
        sys.exit("no player store name: set stores.Player in design/liveops.json or player_store in design/health.json")
    onb = h.get("onboarding_steps") or [s["key"] for s in (lo.get("onboarding") or {}).get("steps", [])]
    funnels = [{"name": "Onboarding", "ledger": "_onboarding", "steps": onb}]
    for f in h.get("funnels") or lo.get("funnels", []):
        steps = [x["key"] if isinstance(x, dict) else x for x in f.get("steps") or []]
        steps = steps or list((f.get("targets_min") or {}).keys())
        funnels.append({"name": f["name"], "ledger": f["name"], "steps": steps})
    fields = h.get("economy", []) + h.get("progress", [])
    return {
        "universe": universe,
        "player_store": h.get("player_store") or stores["Player"],
        "feedback_store": h.get("feedback_store") or stores.get("Feedback"),
        "log_store": h.get("log_store") or stores.get("Health"),
        "log_from": h.get("log_from"),
        "ledger_path": h.get("ledger_path", "liveops"),
        "funnels": funnels,
        "economy": h.get("economy", []),
        "progress": h.get("progress", []),
        "purchases": h.get("purchases"),
        "fields": fields + ([dict(h["purchases"], name="_purchases")] if h.get("purchases") else []),
        "cohorts": h.get("cohorts", []),
        "studio": h.get("studio"),
        "exclude_users": h.get("exclude_users", []),
    }


# ---------------------------------------------------------------- field paths
# path "a.b.c"; a segment "x[]" walks every item of list/dict x; "|" joins several paths.
# agg: value (first), sum, max, min, count (items found), keys (entries of the table at the path)

def walk(v, segs):
    if not segs:
        return [v]
    s, rest = segs[0], segs[1:]
    if s.endswith("[]"):
        t = v.get(s[:-2]) if isinstance(v, dict) else None
        items = t.values() if isinstance(t, dict) else (t if isinstance(t, list) else [])
        return [x for it in items for x in walk(it, rest)]
    return walk(v.get(s), rest) if isinstance(v, dict) and s in v else []


def field(save, spec):
    vals = [x for p in spec["path"].split("|") for x in walk(save, p.split("."))]
    agg = spec.get("agg", "value")
    if agg == "keys":
        t = vals[0] if vals else None
        return len(t) if isinstance(t, (dict, list)) else 0
    if agg == "count":
        return len(vals)
    nums = [x for x in vals if isinstance(x, (int, float)) and not isinstance(x, bool)]
    if not nums:
        return None
    return {"value": nums[0], "sum": sum(nums), "max": max(nums), "min": min(nums)}[agg]


LUA_COLLECT = r'''
local HS = game:GetService("HttpService")
local DSS = game:GetService("DataStoreService")
local cfg = HS:JSONDecode([==[%s]==])
local function walk(v, segs, i, out)
	if i > #segs then table.insert(out, v) return end
	local s = segs[i]
	if type(v) ~= "table" then return end
	if s:sub(-2) == "[]" then
		local t = v[s:sub(1, -3)]
		if type(t) == "table" then for _, it in t do walk(it, segs, i + 1, out) end end
	elseif v[s] ~= nil then
		walk(v[s], segs, i + 1, out)
	end
end
local function field(save, spec)
	local vals = {}
	for p in string.gmatch(spec.path, "[^|]+") do
		local segs = {}
		for s in string.gmatch(p, "[^%%.]+") do table.insert(segs, s) end
		walk(save, segs, 1, vals)
	end
	local agg = spec.agg or "value"
	if agg == "keys" then
		local n = 0
		if type(vals[1]) == "table" then for _ in vals[1] do n += 1 end end
		return n
	elseif agg == "count" then
		return #vals
	end
	local nums = {}
	for _, x in vals do if type(x) == "number" then table.insert(nums, x) end end
	if #nums == 0 then return false end -- (nil would leave a hole and turn the row's list into an object)
	local r = if agg == "sum" then 0 else nums[1]
	for _, x in nums do
		if agg == "sum" then r += x
		elseif agg == "max" then r = math.max(r, x)
		elseif agg == "min" then r = math.min(r, x) end
	end
	return r
end
local store = DSS:GetDataStore(cfg.store)
local rows = {}
local listed, unread = 0, 0 -- a failed read used to drop its save silently (2026-11-06: 266 of 1,185 lost)
local pages = store:ListKeysAsync()
while true do
	for _, k in pages:GetCurrentPage() do
		listed += 1
		_G.HEALTH_PROGRESS = listed
		local ok, v, info
		for try = 1, 5 do
			while DSS:GetRequestBudgetForRequestType(Enum.DataStoreRequestType.GetAsync) < 2 do task.wait(1) end
			ok, v, info = pcall(function() return store:GetAsync(k.KeyName) end)
			if ok then break end
			task.wait(2 ^ try)
		end
		if not (ok and type(v) == "table") then unread += 1 end
		if ok and type(v) == "table" then
			local save, created, sessions, days = v, nil, nil, nil
			if type(v.Data) == "table" then
				save = v.Data
				local md = v.MetaData or {}
				created, sessions = md.ProfileCreateTime, md.SessionLoadCount
			elseif type(v.data) == "table" then
				save = v.data -- a hand-rolled locked save { data, lockedBy, lockedAt }
			end
			if type(save.sessions) == "number" then sessions = save.sessions end -- the game counts its own joins
			if type(save.days) == "number" then days = save.days end
			created = created or (info and math.floor(info.CreatedTime / 1000))
			local led = save[cfg.ledger] or {}
			local f = {}
			for i, spec in cfg.fields do f[i] = field(save, spec) end
			table.insert(rows, { k = k.KeyName, c = created, u = info and math.floor(info.UpdatedTime / 1000),
				s = sessions, d = days, st = led.steps or {}, lg = led.legacy == true, f = f })
		end
	end
	if pages.IsFinished then break end
	pages:AdvanceToNextPageAsync()
end
_G.HEALTH_ROWS = rows
local notes = {}
if cfg.feedback then
	local fb = DSS:GetDataStore(cfg.feedback)
	local fp = fb:ListKeysAsync()
	while true do
		for _, k in fp:GetCurrentPage() do
			local ok, v = pcall(function() return fb:GetAsync(k.KeyName) end)
			if ok and type(v) == "table" then
				if type(v.text) == "string" then v.text = v.text:sub(1, 300) end
				table.insert(notes, v)
			end
		end
		if fp.IsFinished then break end
		fp:AdvanceToNextPageAsync()
	end
end
_G.HEALTH_NOTES = notes
return #rows .. " " .. #notes .. " " .. listed .. " " .. unread
'''

# --log (2026-11-08): the game's HealthLog copies each save as it is written into one key per server and UTC hour
# (h<yyyymmddhh>-<JobId>[-part]) of the log store, { [saveKey] = { data, c = firstSeen, u = os.time() } }. Reading the
# keys from one hour on is a few hundred GetAsync a day where the full read is one per save (6,400 took 40 min).
# ListKeysAsync lags a few minutes behind a write (tested 2026-11-08: a key GetAsync could read was not listed yet), so the
# newest keys can be missed by one run and are picked up by the next.
_HEAD, _REST = LUA_COLLECT.split("local store = DSS:GetDataStore(cfg.store)", 1)
_MAILBOX = "local notes = {}" + _REST.split("local notes = {}", 1)[1]
LUA_LOG = _HEAD + r'''
local function row(key, save, created, updated)
	local sessions, days
	if type(save.sessions) == "number" then sessions = save.sessions end
	if type(save.days) == "number" then days = save.days end
	local led = save[cfg.ledger] or {}
	local f = {}
	for i, spec in cfg.fields do f[i] = field(save, spec) end
	return { k = key, c = created, u = updated, s = sessions, d = days, st = led.steps or {}, lg = led.legacy == true, f = f }
end
local log = DSS:GetDataStore(cfg.log)
local best = {}
local listed, unread = 0, 0
local pages = log:ListKeysAsync("h")
while true do
	for _, k in pages:GetCurrentPage() do
		if string.sub(k.KeyName, 2, 11) >= cfg.since then
			listed += 1
			_G.HEALTH_PROGRESS = listed
			local ok, v
			for try = 1, 5 do
				while DSS:GetRequestBudgetForRequestType(Enum.DataStoreRequestType.GetAsync) < 2 do task.wait(1) end
				ok, v = pcall(function() return log:GetAsync(k.KeyName) end)
				if ok then break end
				task.wait(2 ^ try)
			end
			if ok and type(v) == "table" then
				for key, e in v do
					if type(e) == "table" and type(e.data) == "table" then
						local prev = best[key]
						if not prev or (e.u or 0) > (prev.u or 0) then best[key] = row(key, e.data, e.c, e.u) end
					end
				end
			else
				unread += 1
			end
		end
	end
	if pages.IsFinished then break end
	pages:AdvanceToNextPageAsync()
end
local rows = {}
for _, r in best do table.insert(rows, r) end
_G.HEALTH_ROWS = rows
''' + _MAILBOX

LUA_PAGE = r'''
local HS = game:GetService("HttpService")
local rows, out = _G.HEALTH_ROWS or {}, {}
for i = %d, math.min(%d, #rows) do table.insert(out, rows[i]) end
return HS:JSONEncode(out)
'''

LUA_NOTES = r'''
local HS = game:GetService("HttpService")
local n = _G.HEALTH_NOTES or {}
local out = {}
for i = %d, math.min(%d, #n) do table.insert(out, n[i]) end
return HS:JSONEncode(out)
'''


READ_LIMIT_S = 5400  # GetAsync is held to ~60 + 10 per player a minute: ~4,000 saves took about an hour (2026-11-07)


def from_studio(cfg, want, dm, since=None):
    sys.path.insert(0, STUDIO_MCP)
    import studio_mcp  # noqa: E402  (the create-roblox-game Studio MCP client)
    c = studio_mcp.Client()
    try:
        sid = studio_mcp.studio_id(c, want)

        def run(code):
            ok, text = c.tool("execute_luau", {"code": code, "datamodel_type": dm, "studio_id": sid})
            if not ok:
                raise RuntimeError(text[:500])
            return text.strip()

        spec = {"store": cfg["player_store"], "feedback": cfg["feedback_store"],
                "ledger": cfg["ledger_path"], "fields": cfg["fields"], "log": cfg["log_store"], "since": since}
        # The reads run in a background thread inside Studio and are polled: done in one call, ~1,900 saves
        # (2026-11-06) ran past the MCP's request timeout.
        body = (LUA_LOG if since else LUA_COLLECT) % json.dumps(spec)
        if not getattr(from_studio, "attach", False):  # --attach: collect a read already running (it outlived a timeout)
            run("_G.HEALTH_STATUS = nil\n_G.HEALTH_PROGRESS = 0\ntask.spawn(function()\nlocal ok, r = pcall(function()\n"
                + body + "\nend)\n_G.HEALTH_STATUS = if ok then r else 'ERR ' .. tostring(r)\nend)\nreturn 'started'")
        t0, said = time.time(), time.time()
        while True:
            time.sleep(5)
            head = run("return _G.HEALTH_STATUS or ('running ' .. tostring(_G.HEALTH_PROGRESS or '?'))")
            if not head.startswith("running"):
                break
            if time.time() - said > 300:
                said = time.time()
                print(f"[saves] {head.split()[-1]} saves listed ({int(time.time() - t0) // 60} min)", file=sys.stderr)
            if time.time() - t0 > READ_LIMIT_S:
                raise RuntimeError(f"the save read did not finish in {READ_LIMIT_S // 60} minutes; it may still be "
                                   "running in Studio: run again with --attach to collect it")
        if head.startswith("ERR"):
            raise RuntimeError(head[:500])
        n_rows, n_notes, n_listed, n_unread = (int(x) for x in head.split()[-4:])
        if n_unread:
            print(f"[saves] WARNING: {n_unread} of {n_listed} saves could not be read and are left out", file=sys.stderr)
        from_studio.unread = (n_unread, n_listed)
        rows, notes = [], []
        for i in range(1, n_rows + 1, PAGE):
            rows += json.loads(run(LUA_PAGE % (i, i + PAGE - 1)))
        for i in range(1, n_notes + 1, 10):
            notes += json.loads(run(LUA_NOTES % (i, i + 9)))
        for r in rows:  # Luau's JSONEncode writes an empty table as [] and a missing field as false
            if not isinstance(r.get("st"), dict):
                r["st"] = {}
            r["f"] = [None if x is False else x for x in r.get("f", [])]
        return rows, notes
    finally:
        c.close()


# ---------------------------------------------------------------- Open Cloud

def cloud_key():
    """ROBLOX_GROUP_KEY first: for a group-owned game the data-store read scopes can sit on the group's own key
    (universe-datastores objects/versions read + list); else the analytics key."""
    import subprocess
    k = os.environ.get("ROBLOX_GROUP_KEY")
    if not k and os.name == "nt":
        r = subprocess.run(["powershell", "-NoProfile", "-Command", "[Environment]::GetEnvironmentVariable('ROBLOX_GROUP_KEY','User')"],
                           capture_output=True, text=True)
        k = r.stdout.strip() or None
    if k:
        return k
    sys.path.insert(0, HERE)
    import collect  # noqa: E402
    return collect.key()


def cloud_get(url, api_key, tries=8):
    """Backs off on HTTP 429 and 5xx (2026-11-09: a --log run lost 78 of 1,195 keys, then died, on 429s)."""
    req = urllib.request.Request(url, headers={"x-api-key": api_key, "User-Agent": "roblox-game-health"})
    for t in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read(), dict(r.headers)
        except urllib.error.HTTPError as e:
            if e.code != 429 and e.code < 500 or t == tries - 1:
                raise
            wait = e.headers.get("Retry-After")
            time.sleep(float(wait) if wait and wait.replace(".", "", 1).isdigit() else min(60, 2 ** t))


def cloud_entries(universe, store, api_key):
    base = f"https://apis.roblox.com/datastores/v1/universes/{universe}/standard-datastores/datastore/entries"
    cursor, keys = "", []
    while True:
        q = {"datastoreName": store, "limit": 100}
        if cursor:
            q["cursor"] = cursor
        body, _ = cloud_get(base + "?" + urllib.parse.urlencode(q), api_key)
        j = json.loads(body)
        keys += [k["key"] for k in j.get("keys", [])]
        cursor = j.get("nextPageCursor")
        if not cursor:
            break
    for k in keys:
        q = urllib.parse.urlencode({"datastoreName": store, "entryKey": k})
        body, hdr = cloud_get(base + "/entry?" + q, api_key)
        yield k, json.loads(body), hdr


def iso_s(s):
    if not s:
        return None
    return int(dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())


def from_cloud(cfg, api_key):
    rows = []
    for k, v, hdr in cloud_entries(cfg["universe"], cfg["player_store"], api_key):
        save, created, sessions = v, iso_s(hdr.get("roblox-entry-created-time")), None
        if isinstance(v, dict) and isinstance(v.get("Data"), dict):
            save = v["Data"]
            md = v.get("MetaData") or {}
            created, sessions = md.get("ProfileCreateTime") or created, md.get("SessionLoadCount")
        elif isinstance(v, dict) and isinstance(v.get("data"), dict):
            save = v["data"]  # a hand-rolled locked save { data, lockedBy, lockedAt }
        if isinstance(save, dict) and isinstance(save.get("sessions"), (int, float)):
            sessions = save["sessions"]  # the game counts its own joins
        days = save.get("days") if isinstance(save, dict) and isinstance(save.get("days"), (int, float)) else None
        led = save.get(cfg["ledger_path"]) or {}
        rows.append({"k": k, "c": created, "u": iso_s(hdr.get("roblox-entry-version-created-time")),
                     "s": sessions, "d": days, "st": led.get("steps") or {}, "lg": led.get("legacy") is True,
                     "f": [field(save, spec) for spec in cfg["fields"]]})
    notes = []
    if cfg["feedback_store"]:
        for _, v, _ in cloud_entries(cfg["universe"], cfg["feedback_store"], api_key):
            if isinstance(v, dict):
                notes.append(v)
    return rows, notes



def cloud_log(cfg, api_key, since):
    """--log over Open Cloud (2026-11-08): the same HealthLog keys LUA_LOG reads, with no Studio open. Lists the keys from
    hour `since` on, keeps each save's newest copy, and reads the mailbox the same way."""
    base = f"https://apis.roblox.com/datastores/v1/universes/{cfg['universe']}/standard-datastores/datastore/entries"
    cursor, keys = "", []
    while True:
        q = {"datastoreName": cfg["log_store"], "prefix": "h", "limit": 100}
        if cursor:
            q["cursor"] = cursor
        body, _ = cloud_get(base + "?" + urllib.parse.urlencode(q), api_key)
        j = json.loads(body)
        keys += [k["key"] for k in j.get("keys", []) if k["key"][1:11] >= since]
        cursor = j.get("nextPageCursor")
        if not cursor:
            break
    best, unread = {}, 0
    for k in keys:
        try:
            body, _ = cloud_get(base + "/entry?" + urllib.parse.urlencode({"datastoreName": cfg["log_store"], "entryKey": k}), api_key)
            v = json.loads(body)
        except urllib.error.HTTPError:
            unread += 1
            continue
        for key, e in (v.items() if isinstance(v, dict) else []):
            if not (isinstance(e, dict) and isinstance(e.get("data"), dict)):
                continue
            if key in best and (e.get("u") or 0) <= (best[key].get("u") or 0):
                continue
            save = e["data"]
            led = save.get(cfg["ledger_path"]) or {}
            best[key] = {"k": key, "c": e.get("c"), "u": e.get("u"),
                         "s": save["sessions"] if isinstance(save.get("sessions"), (int, float)) else None,
                         "d": save["days"] if isinstance(save.get("days"), (int, float)) else None,
                         "st": led.get("steps") or {}, "lg": led.get("legacy") is True,
                         "f": [field(save, spec) for spec in cfg["fields"]]}
    if unread:
        print(f"[saves] WARNING: {unread} of {len(keys)} log keys could not be read", file=sys.stderr)
    notes = []
    if cfg["feedback_store"]:
        for _, v, _ in cloud_entries(cfg["universe"], cfg["feedback_store"], api_key):
            if isinstance(v, dict):
                notes.append(v)
    print(f"[saves] log over Open Cloud: {len(keys)} keys since {since}", file=sys.stderr)
    return list(best.values()), notes

# ---------------------------------------------------------------- analysis

def wilson(k, n, z=1.96):
    if n <= 0:
        return 0.0, 1.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def pct(k, n):
    return f"{100 * k / n:.0f}%" if n else "-"


def reached(rows, ledger, nsteps):
    return [sum(1 for r in rows if (r["st"].get(ledger) or 0) >= i) for i in range(1, nsteps + 1)]


def quart(vals):
    v = sorted(x for x in vals if x is not None)
    if not v:
        return None
    q = lambda p: v[min(len(v) - 1, int(p * (len(v) - 1) + 0.5))]  # noqa: E731
    return {"n": len(v), "median": q(0.5), "p25": q(0.25), "p75": q(0.75), "p90": q(0.9), "max": v[-1],
            "zero": sum(1 for x in v if x == 0)}


def num(x):
    return f"{x:,.0f}" if isinstance(x, (int, float)) and abs(x) >= 10 else (f"{x:g}" if x is not None else "-")


def parse_changes(game):
    p = os.path.join(game, "liveops", "changes.md")
    if not os.path.exists(p):
        return []
    out, cur = [], None
    for line in open(p, encoding="utf-8"):
        m = re.match(r"##\s+(C\d+)\s+(\d{4}-\d{2}-\d{2})", line)
        if m:
            cur = {"id": m[1], "date": m[2]}
            out.append(cur)
        elif cur and line.startswith("- step:"):
            cur["step"] = line.split(":", 1)[1].strip()
        elif cur and line.startswith("- predict:"):
            cur["predict"] = line.split(":", 1)[1].strip()
        elif cur and line.startswith("- result:"):
            cur["result"] = line.split(":", 1)[1].strip()
    return out


def cohort_bounds(cfg, now):
    pts = sorted(((iso_s(c["from"]), c["label"]) for c in cfg["cohorts"]), key=lambda x: x[0])
    out, start, label = [], 0, "before " + (pts[0][1] if pts else "")
    for t, lab in pts:
        out.append((label.strip() or "all", start, t))
        start, label = t, lab
    out.append((label if pts else "all", start, now + 1))
    return out


def report(game, cfg, rows, notes, source):
    now = int(dt.datetime.now(dt.timezone.utc).timestamp())
    stamp = dt.datetime.now(dt.timezone.utc)
    rows = [r for r in rows if not r["lg"]]  # legacy saves (pre-funnel) log no funnel steps
    onb = cfg["funnels"][0]
    L = [f"# Funnel and economy check, {stamp:%Y-%m-%d %H:%M} UTC",
         "", f"{len(rows)} live saves (read-only, {source}); legacy saves left out. Conversion = % of the step before, "
         "with its 95% range. A funnel step counts once reached (a skipped step counts as passed)."]

    # onboarding per cohort
    L += ["", "## Onboarding funnel by cohort (split by when the save was created)", ""]
    cohorts = cohort_bounds(cfg, now)
    header = "| Step | " + " | ".join(f"{lab} (n={sum(1 for r in rows if a <= (r['c'] or 0) < b)})"
                                       for lab, a, b in cohorts) + " |"
    L += [header, "|---" * (len(cohorts) + 1) + "|"]
    worst = {}
    per = {lab: reached([r for r in rows if a <= (r["c"] or 0) < b], onb["ledger"], len(onb["steps"]))
           for lab, a, b in cohorts}
    for i, step in enumerate(onb["steps"]):
        cells = []
        for lab, _, _ in cohorts:
            got = per[lab]
            if i == 0:
                cells.append(f"{got[0]}")
                continue
            k, n = got[i], got[i - 1]
            lo, hi = wilson(k, n)
            cells.append(f"{k} ({pct(k, n)}, {100 * lo:.0f}-{100 * hi:.0f}%)" if n else "-")
            if n >= 8 and (lab not in worst or k / n < worst[lab][1]):
                worst[lab] = (step, k / n, k, n)
        L.append(f"| {step} | " + " | ".join(cells) + " |")
    L.append("")
    for lab, (step, r, k, n) in worst.items():
        L.append(f"- **Biggest drop, {lab}:** into {step}: {k}/{n} ({100 * r:.0f}%)")

    # open liveops changes, before vs after
    ch = [c for c in parse_changes(game) if c.get("step") and "open" in (c.get("result") or "")]
    if ch:
        L += ["", "## Open liveops changes (liveops/changes.md), measured on the saves", ""]
        for c in ch:
            fun, _, step = c["step"].partition(".")
            f = next((x for x in cfg["funnels"] if x["name"] == fun), None)
            if not f or step not in f["steps"]:
                continue
            i = f["steps"].index(step)
            lab = next((x for x in cfg["cohorts"] if x["label"].startswith(c["id"])), None)
            t = iso_s(lab["from"]) if lab else iso_s(c["date"] + "T00:00:00Z")
            # "before" = the cohort just before this change, so an older change does not blur it
            t0 = max([iso_s(x["from"]) for x in cfg["cohorts"] if iso_s(x["from"]) < t] + [0])
            line = f"- **{c['id']}** {c['step']} (from {dt.datetime.fromtimestamp(t, dt.timezone.utc):%d %b %H:%M} UTC): "
            parts = []
            for name, sel in (("before", lambda r: t0 <= (r["c"] or 0) < t), ("after", lambda r: (r["c"] or 0) >= t)):
                g = reached([r for r in rows if sel(r)], f["ledger"], len(f["steps"]))
                k, n = (g[i], g[i - 1]) if i else (g[0], len(rows))
                lo, hi = wilson(k, n)
                parts.append(f"{name} {k}/{n} = {pct(k, n)} ({100 * lo:.0f}-{100 * hi:.0f}%)")
            L.append(line + "; ".join(parts) + f". Predicted: {c.get('predict', '?')}")

    # other funnels, pooled
    L += ["", "## Other funnels (all non-legacy saves)", ""]
    for f in cfg["funnels"][1:]:
        nmax = max([len(f["steps"])] + [r["st"].get(f["ledger"]) or 0 for r in rows])
        names = f["steps"] + [f"#{i}" for i in range(len(f["steps"]) + 1, nmax + 1)]
        got = reached(rows, f["ledger"], nmax)
        if not any(got):
            L.append(f"- **{f['name']}:** nobody yet")
            continue
        last = max(i for i, g in enumerate(got) if g)
        L.append(f"- **{f['name']}:** " + " -> ".join(f"{names[i]} {got[i]}" for i in range(last + 1)))

    # economy, purchases, progress
    idx = {spec["name"]: i for i, spec in enumerate(cfg["fields"])}
    started = [r for r in rows if (r["st"].get("_onboarding") or 0) >= 2] or rows
    L += ["", f"## Economy (saves past the first onboarding step, n={len(started)})", "",
          "| Field | median | 25-75% | 90% | max | at zero |", "|---|---|---|---|---|---|"]
    econ = {}
    for spec in cfg["economy"] + cfg["progress"]:
        q = quart([r["f"][idx[spec["name"]]] for r in started])
        econ[spec["name"]] = q
        if q:
            L.append(f"| {spec['name']} | {num(q['median'])} | {num(q['p25'])}-{num(q['p75'])} | {num(q['p90'])} | "
                     f"{num(q['max'])} | {pct(q['zero'], q['n'])} |")
        if spec in cfg["economy"] and spec is cfg["economy"][-1] and cfg["progress"]:
            L += ["", "**Progress**", "", "| Field | median | 25-75% | 90% | max | at zero |", "|---|---|---|---|---|---|"]
    if cfg["purchases"]:
        pv = [r["f"][idx["_purchases"]] or 0 for r in rows]
        payers = sum(1 for x in pv if x > 0)
        lo, hi = wilson(payers, len(rows))
        L += ["", f"- **Purchases:** {payers}/{len(rows)} players have bought anything ({pct(payers, len(rows))}, "
                  f"95% {100 * lo:.1f}-{100 * hi:.1f}%), {sum(pv)} purchases in all"]
    counted = [r for r in rows if r.get("s") is not None]
    if not counted:
        L.append(f"- **Came back for a 2nd session:** not counted: none of the {len(rows)} saves carries a session count")
    else:
        back = [r for r in counted if r["s"] > 1]
        later = [r for r in counted if (r.get("d") or 1) > 1]
        of = f"of the {len(counted)} saves that count sessions" + (f" ({len(rows) - len(counted)} older saves don't)" if len(counted) < len(rows) else "")
        L.append(f"- **Came back for a 2nd session:** {len(back)}/{len(counted)} ({pct(len(back), len(counted))}), {of}")
        if any(r.get("d") is not None for r in counted):
            L.append(f"- **Came back on another day:** {len(later)}/{len(counted)} ({pct(len(later), len(counted))})")

    # mailbox
    snapdir = os.path.join(game, "work", "stats", "funnels")
    # only this script's own snapshots (saves_<date>_<HHMM>.json); hand-made files in the same folder
    # (saves_<date>_before.json ...) sort after them and have no onboarding_pooled
    prev = sorted(p for p in glob.glob(os.path.join(snapdir, "saves_*.json"))
                  if re.search(r"saves_\d{4}-\d{2}-\d{2}_\d{4}\.json$", p))
    last_t = 0
    for p in reversed(prev):
        try:
            last_t = json.load(open(p, encoding="utf-8")).get("notes_upto", 0) or 0
            if last_t:
                break
        except (ValueError, OSError):
            pass
    notes = sorted(notes, key=lambda n: n.get("time", 0))
    new = [n for n in notes if (n.get("time") or 0) > last_t]
    L += ["", f"## Mailbox ({len(notes)} notes, {len(new)} new since the last check)", ""]
    for n in (new or notes[-5:]):
        when = dt.datetime.fromtimestamp(n.get("time", 0), dt.timezone.utc)
        ctx = ", ".join(f"{k} {v}" for k, v in n.items() if k not in ("text", "time", "placeVersion", "minute", "legacy"))
        L.append(f"- {when:%d %b %H:%M} v{n.get('placeVersion')} min {n.get('minute')} ({ctx}): \"{n.get('text', '')}\"")
    if not new and notes:
        L.append("- (nothing new: the last 5 are shown)")

    # previous snapshot comparison
    if prev:
        try:
            pj = json.load(open(prev[-1], encoding="utf-8"))
            po = pj.get("onboarding_pooled")
            if po:
                cur = reached(rows, onb["ledger"], len(onb["steps"]))
                L += ["", f"## Since the last check ({os.path.basename(prev[-1])})", "",
                      f"- saves {pj.get('n')} -> {len(rows)}; onboarding reached: "
                      + ", ".join(f"{s} {po[i]}->{cur[i]}" for i, s in enumerate(onb["steps"]))]
        except (ValueError, OSError):
            pass

    snap = {"taken_utc": stamp.isoformat(), "source": source, "n": len(rows),
            "onboarding_pooled": reached(rows, onb["ledger"], len(onb["steps"])),
            "cohorts": {lab: per[lab] for lab, _, _ in cohorts}, "economy": econ,
            "notes_upto": max([n.get("time", 0) for n in notes] + [last_t]), "rows": rows,
            "fields": [f["name"] for f in cfg["fields"]]}  # each row's f[] in this order: --log lines old rows up by name
    os.makedirs(snapdir, exist_ok=True)
    sp = os.path.join(snapdir, f"saves_{stamp:%Y-%m-%d_%H%M}.json")
    json.dump(snap, open(sp, "w", encoding="utf-8"), ensure_ascii=False)
    text = "\n".join(L) + "\n"
    rp = os.path.join(game, "work", "stats", "reports", f"funnel_{stamp:%Y-%m-%d}.md")
    os.makedirs(os.path.dirname(rp), exist_ok=True)
    open(rp, "w", encoding="utf-8", newline="\n").write(text)
    return text, sp, rp


def base_snapshot(game):
    """The newest snapshot with rows: the read a --log run lays the log over."""
    for path in sorted(glob.glob(os.path.join(game, "work", "stats", "funnels", "saves_*.json")), reverse=True):
        snap = json.load(open(path, encoding="utf-8"))
        if snap.get("rows"):
            return path, snap
    return None, None


def from_log(a, cfg):
    if not cfg["log_store"]:
        sys.exit("--log: no log store (health.json log_store or liveops.json stores.Health)")
    path, snap = base_snapshot(a.game)
    if not snap:
        sys.exit("--log needs one full read first (run without --log)")
    taken = dt.datetime.fromisoformat(snap["taken_utc"])
    since = (taken - dt.timedelta(hours=1)).strftime("%Y%m%d%H")  # an hour early: a key is per hour, and clocks drift
    log_from = iso_s(cfg["log_from"]) if cfg["log_from"] else None
    if not log_from:
        sys.exit("--log: health.json log_from is not set (the publish that started HealthLog); run a full read")
    if taken.timestamp() < log_from:
        print(f"[saves] WARNING: the base read ({snap['taken_utc'][:16]}) is older than the log ({cfg['log_from']}): "
              "players who only played in between are stale. Run a full read.", file=sys.stderr)
    rows = None
    if a.source in ("auto", "cloud"):  # no Studio needed when the key reads data stores
        k = cloud_key()
        try:
            if not k:
                raise PermissionError("no key")
            rows, notes = cloud_log(cfg, k, since)
            via = "Open Cloud"
        except (urllib.error.HTTPError, PermissionError) as e:
            if a.source == "cloud":
                sys.exit(f"--log over Open Cloud failed ({e}); use --source studio")
            print(f"[saves] --log over Open Cloud failed ({e}); reading through Studio", file=sys.stderr)
    if rows is None:
        rows, notes = from_studio(cfg, a.studio or cfg["studio"], "Server" if a.dm == "auto" else a.dm, since=since)
        via = "Studio"
    # a row's f[] follows the field list of the read that made it. Line the base's rows up with today's list by name: a field
    # added since (health.json "since") reads as unknown. A base from before snapshots kept their names had today's list
    # without the fields added after it was taken.
    names = [f["name"] for f in cfg["fields"]]
    old_names = snap.get("fields") or [f["name"] for f in cfg["fields"]
                                       if not (f.get("since") and iso_s(f["since"]) > taken.timestamp())]
    pos = {n: i for i, n in enumerate(old_names)}
    for r in snap["rows"]:
        f = r.get("f") or []
        r["f"] = [f[pos[n]] if n in pos and pos[n] < len(f) else None for n in names]
    merged = {str(r["k"]): r for r in snap["rows"]}
    fresh = 0
    for r in rows:
        k = str(r["k"])
        old = merged.get(k)
        if old and not r.get("c"):
            r["c"] = old.get("c")  # a save from before firstSeen keeps the read's creation time
        if not old or (r.get("u") or 0) >= (old.get("u") or 0):
            merged[k] = r
            fresh += 1
    base = os.path.basename(path)
    print(f"[saves] log: {len(rows)} saves from the keys since {since}, {fresh} newer than {base}", file=sys.stderr)
    return list(merged.values()), notes, f"health log ({via}) since {since} over {base}"


def main():
    ap = argparse.ArgumentParser(description="Funnel, economy, progress and mailbox check from a game's live saves "
                                 "(read-only). Settings: <game>/design/liveops.json and/or <game>/design/health.json.")
    ap.add_argument("game", help="the game's project folder (holds design/)")
    ap.add_argument("--source", default="auto", choices=["auto", "studio", "cloud"])
    ap.add_argument("--studio")
    ap.add_argument("--dm", default="auto", choices=["auto", "Edit", "Server"])
    ap.add_argument("--log", action="store_true",
                    help="read the game's HealthLog keys since the last full read and lay them over it (minutes, not an hour)")
    ap.add_argument("--attach", action="store_true",
                    help="collect a Studio read already running (an earlier run timed out while it went on)")
    a = ap.parse_args()
    from_studio.attach = a.attach
    cfg = load_cfg(a.game)
    rows = notes = None
    source = None
    if a.log:
        rows, notes, source = from_log(a, cfg)
    if rows is None and a.source in ("auto", "cloud"):
        k = cloud_key()
        try:
            if not k:
                raise PermissionError("no ROBLOX_ANALYTICS_KEY")
            rows, notes = from_cloud(cfg, k)
            source = "Open Cloud"
        except (urllib.error.HTTPError, PermissionError) as e:
            why = f"HTTP {e.code}" if isinstance(e, urllib.error.HTTPError) else str(e)
            if a.source == "cloud":
                sys.exit(f"Open Cloud data stores unavailable ({why}): add universe-datastores.objects:list "
                         "and :read to the key, or use --source studio")
            print(f"[saves] Open Cloud data stores unavailable ({why}); reading through Studio", file=sys.stderr)
    if rows is None:
        dms = ["Edit", "Server"] if a.dm == "auto" else [a.dm]
        err = None
        for dm in dms:  # Edit is gone while a playtest runs: its Server reads the same live store
            try:
                rows, notes = from_studio(cfg, a.studio or cfg["studio"], dm)
                source = f"Studio {dm}"
                bad, total = getattr(from_studio, "unread", (0, 0))
                if bad:
                    source += f"; **{bad} of {total} saves unreadable and left out**"
                break
            except (RuntimeError, SystemExit) as e:
                err = e
        if rows is None:
            sys.exit(f"could not read the saves through Studio: {err}. Open the place in Studio with the MCP on.")
    # The developer's own saves (health.json "exclude_users": user ids) never count as players
    skip = {str(u) for u in cfg["exclude_users"]}
    rows = [r for r in rows if str(r["k"]) not in skip]
    notes = [n for n in notes or [] if str(n.get("userId") or n.get("user") or "") not in skip]
    text, sp, rp = report(a.game, cfg, rows, notes, source)
    sys.stdout.reconfigure(encoding="utf-8")
    print(text)
    print(f"WROTE {rp}\nWROTE {sp}")


if __name__ == "__main__":
    main()
