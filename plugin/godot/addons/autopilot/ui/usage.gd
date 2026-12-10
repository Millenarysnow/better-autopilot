## The Settings page's usage data without UI: a run's token counts (the brain's `usage` message, docs/protocol.md "Usage"),
## their sum over runs, the numbers as shown, and the runs' usage kept between editor sessions (a JSON file per
## project, .godot/editor/autopilot_usage.json: more runs than the run history keeps, ui/history.gd).
@tool
extends RefCounted

const Prefs = preload("../lib/prefs.gd")

const FILE_NAME := "autopilot_usage.json"
const KEEP_RUNS := 1000  # the most runs the file keeps (the oldest go first)
const FIELDS := ["calls", "input", "output", "cache_read", "cache_write"]


static func _int(v) -> int:
	return maxi(0, int(v)) if typeof(v) in [TYPE_INT, TYPE_FLOAT] else 0


## The models of a usage message, cleaned: [{"kind": "llm"|"decision", "model", "calls", "input", "output",
## "cache_read", "cache_write"}], the counts whole numbers >= 0; entries that aren't objects are left out.
static func parse(models) -> Array:
	var out := []
	if typeof(models) != TYPE_ARRAY:
		return out
	for m in models:
		if typeof(m) != TYPE_DICTIONARY:
			continue
		var kind := str(m.get("kind", "llm"))
		var row := {"kind": "decision" if kind == "decision" else "llm", "model": str(m.get("model", ""))}
		for f in FIELDS:
			row[f] = _int(m.get(f))
		out.append(row)
	return out


## The rows of usage lists summed per kind and model: LLM rows first, then decision rows, each in order of first
## appearance.
static func total(usages: Array) -> Array:
	var by := {}
	var order := []
	for usage in usages:
		if typeof(usage) != TYPE_ARRAY:
			continue
		for m in parse(usage):
			var key := "%s\n%s" % [m.kind, m.model]
			if not by.has(key):
				by[key] = {"kind": m.kind, "model": m.model, "calls": 0, "input": 0, "output": 0, "cache_read": 0, "cache_write": 0}
				order.append(key)
			for f in FIELDS:
				by[key][f] += m[f]
	var out := []
	for kind in ["llm", "decision"]:
		for key in order:
			if by[key].kind == kind:
				out.append(by[key])
	return out


## The tokens in and out of one kind ("llm" or "decision") in a usage list: [input, output].
static func tokens(usage: Array, kind: String) -> Array:
	var i := 0
	var o := 0
	for m in parse(usage):
		if m.kind == kind:
			i += m.input
			o += m.output
	return [i, o]


## A row's label, as the Settings page shows it: the model's id (a decision row tells itself apart by having no cache
## cells).
static func label(row: Dictionary) -> String:
	return str(row.get("model", ""))


## A whole number with thousands separators: 1234567 -> "1,234,567".
static func thousands(n: int) -> String:
	var neg := n < 0
	var digits := str(absi(n))
	var out := ""
	while digits.length() > 3:
		out = "," + digits.substr(digits.length() - 3) + out
		digits = digits.substr(0, digits.length() - 3)
	return ("-" if neg else "") + digits + out


## A count shortened: 950 -> "950", 1234 -> "1.2k", 3400000 -> "3.4M", 2100000000 -> "2.1B".
static func compact(n: int) -> String:
	var a := absi(n)
	if a < 1000:
		return str(n)
	for unit in [[1000000000, "B"], [1000000, "M"], [1000, "k"]]:
		if a >= unit[0]:
			var v := float(n) / float(unit[0])
			return ("%.0f%s" if absf(v) >= 100.0 else "%.1f%s") % [v, unit[1]]
	return str(n)


# --- kept between editor sessions ---------------------------------------------------------------------

## The runs saved in path: [{"id", "started_unix", "kind", "prompt", "verdict", "usage": [...], "final"}],
## oldest first. A missing or unreadable file is no runs; a saved run without usage (or with one that doesn't parse)
## loads with "usage": [].
static func load_runs(path: String) -> Array:
	if path == "" or not FileAccess.file_exists(path):
		return []
	var data = Prefs.parse_json(FileAccess.get_file_as_string(path))
	var list = data.get("runs") if typeof(data) == TYPE_DICTIONARY else data
	var out := []
	if typeof(list) != TYPE_ARRAY:
		return out
	for r in list:
		if typeof(r) != TYPE_DICTIONARY or str(r.get("id", "")) == "":
			continue
		var started = r.get("started_unix", 0.0)
		out.append({"id": str(r.id), "started_unix": float(started) if typeof(started) in [TYPE_INT, TYPE_FLOAT] else 0.0,
			"kind": str(r.get("kind", "")), "prompt": str(r.get("prompt", "")), "verdict": str(r.get("verdict", "")),
			"usage": parse(r.get("usage", [])), "final": r.get("final", false) == true})
	return out


## The runs with record put in (replacing the one of the same id), oldest first, at most KEEP_RUNS.
static func upsert(runs: Array, record: Dictionary) -> Array:
	var out := []
	for r in runs:
		if str(r.get("id", "")) != str(record.get("id", "")):
			out.append(r)
	out.append(record)
	out.sort_custom(func(a, b): return float(a.get("started_unix", 0.0)) < float(b.get("started_unix", 0.0)))
	if out.size() > KEEP_RUNS:
		out = out.slice(out.size() - KEEP_RUNS)
	return out


## Write the runs to path (atomically). OK or an error.
static func save_runs(path: String, runs: Array) -> Error:
	return Prefs.write_atomic(path, JSON.stringify({"version": 1, "runs": runs}, "  ") + "\n")
