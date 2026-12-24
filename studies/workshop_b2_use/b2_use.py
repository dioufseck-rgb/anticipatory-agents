#!/usr/bin/env python3
"""B2 use experiment: does an explicit model help an LLM run the workshop?

Python 3.9+, standard library only. The API key is read from the environment
variable OPENAI_API_KEY, or a hidden terminal prompt, and is never written to disk.

  python b2_use.py run --out runs/smoke --cases 1 --arms direct_low      # small paid check
  python b2_use.py run --out runs/use-001                                # 20 cases, 3 LLM arms
  python b2_use.py report --out runs/use-001                             # no API calls
  python b2_use.py run --out runs/mock --mock                            # offline test

Re-running the same command resumes: stored decisions are reused, not re-bought.
"""
import argparse, concurrent.futures as cf, getpass, hashlib, json, math, os, random, sys, threading, time, warnings
import urllib.error, urllib.request
from pathlib import Path

# ---------------------------------------------------------------- world (times in half minutes)
# state = (t, done_mask, (m0, m1)); machine = (job, phase, remaining, failed_inspections)
IDLE, SETUP, PROC, AWAIT, INSP, REWORK = range(6)
PHASE = ["idle", "setup", "process", "await_inspection", "inspect", "rework"]
EMPTY = (-1, IDLE, 0, 0)
START = (0, 0, (EMPTY, EMPTY))
INF = 1 << 29


def gen_case(seed, n):
    """Standard due dates, balanced load: the B2 hidden-case generator scaled to n jobs."""
    g = random.Random(seed); f = n / 4
    jobs = []
    for _ in range(n):
        jobs.append(dict(r=2*g.randint(0, round(3*f)), s=2*g.randint(1, 3), p=2*g.randint(1, 5),
                         q=2*g.randint(1, 2), w2=2*g.randint(1, 4),
                         d=2*g.randint(round(8*f), round(18*f)), w=g.choice([1, 2, 5])))
    return jobs


def taken(s):
    a = s[1]
    for m in s[2]:
        if m[0] >= 0: a |= 1 << m[0]
    return a


def next_event(s, J):
    b = INF; a = taken(s)
    for m in s[2]:
        if m[2]: b = min(b, m[2])
    for j, q in enumerate(J):
        if not a >> j & 1 and q["r"] > s[0]: b = min(b, q["r"] - s[0])
    return b


def actions(s, J):
    v = []
    if not any(m[1] in (SETUP, INSP) for m in s[2]):
        a = taken(s); idle = False
        for i, m in enumerate(s[2]):
            if m[1] == AWAIT: v.append(("inspect", i, m[0]))
            if m[0] < 0 and not idle:       # the machines are identical: offer one idle machine
                idle = True
                v += [("start", i, j) for j, q in enumerate(J) if not a >> j & 1 and q["r"] <= s[0]]
    if next_event(s, J) < INF: v.append(("wait", 0, 0))
    return v


def apply(s, a, J):
    if a[0] == "wait": return s
    m = list(s[2])
    if a[0] == "start": m[a[1]] = (a[2], SETUP, J[a[2]]["s"], 0)
    else: m[a[1]] = (m[a[1]][0], INSP, J[a[2]]["q"], m[a[1]][3])
    return (s[0], s[1], tuple(m))


def advance(s, J, pf):
    """To the next event. Returns [(probability, state, added cost, {job: failed first inspection})]."""
    d = next_event(s, J)
    out = [(1.0, s[0] + d, s[1], list(s[2]), 0.0, {})]
    for i in range(2):
        new = []
        for p, t, done, ms, c, res in out:
            j, ph, rem, k = ms[i]
            if not rem: new.append((p, t, done, ms, c, res)); continue
            if rem > d: ms = ms[:]; ms[i] = (j, ph, rem - d, k); new.append((p, t, done, ms, c, res)); continue
            q = J[j]; ms = ms[:]
            if ph == SETUP: ms[i] = (j, PROC, q["p"], k); new.append((p, t, done, ms, c, res))
            elif ph in (PROC, REWORK): ms[i] = (j, AWAIT, 0, k); new.append((p, t, done, ms, c, res))
            else:
                fail = pf if k == 0 else 0.0
                if fail > 0:
                    b = ms[:]; b[i] = (j, REWORK, q["w2"], 1)
                    new.append((p * fail, t, done, b, c, {**res, j: True}))
                if fail < 1:
                    b = ms[:]; b[i] = EMPTY
                    new.append((p * (1 - fail), t, done | 1 << j, b, c + q["w"] * max(0, t - q["d"]) / 2,
                                {**res, j: False} if k == 0 else res))
        out = new
    return [(p, (t, done, tuple(ms)), c, res) for p, t, done, ms, c, res in out]


class Solver:
    """Exact expected remaining cost, by dynamic programming over the event tree."""
    def __init__(self, J, pf): self.J, self.pf, self.full, self.memo = J, pf, (1 << len(J)) - 1, {}

    def q(self, s, a):
        return sum(p * (c + self.v(x)) for p, x, c, _ in advance(apply(s, a, self.J), self.J, self.pf))

    def v(self, s):
        if s[1] == self.full: return 0.0
        k = (s[0], s[1], tuple(sorted(s[2])))
        r = self.memo.get(k)
        if r is None: r = self.memo[k] = min(self.q(s, a) for a in actions(s, self.J))
        return r


RULE = (0.75, 2.0, 16.0)  # tuned on separate cases (headroom_fine_rule.csv, 5 jobs)


def rule(s, J, pf, par=RULE):
    k, g, h = par; v = actions(s, J)
    if len(v) == 1: return v[0]
    pb = sum(j["s"] + j["p"] + j["q"] for j in J) / len(J)
    pr = lambda w, work, d, wait: w / (work + h * wait) * math.exp(-max(0.0, d - work - s[0] - wait) / (k * pb))
    b, best, idle = -1.0, ("wait", 0, 0), False
    for a in v:
        x = -1.0
        if a[0] == "inspect":
            j = J[a[2]]; x = pr(j["w"], j["q"] + (0 if s[2][a[1]][3] else pf * (j["w2"] + j["q"])), j["d"], 0)
        elif a[0] == "start":
            idle = True; j = J[a[2]]; x = g * pr(j["w"], j["s"] + j["p"] + j["q"] + pf * (j["w2"] + j["q"]), j["d"], 0)
        if x > b: b, best = x, a
    if h > 0 and idle:
        a0 = taken(s)
        for i, j in enumerate(J):
            if not a0 >> i & 1 and j["r"] > s[0]:
                x = g * pr(j["w"], j["s"] + j["p"] + j["q"] + pf * (j["w2"] + j["q"]), j["d"], j["r"] - s[0])
                if x > b: b, best = x, ("wait", 0, 0)
    return best


def policy_value(s, J, pf, f):
    if s[1] == (1 << len(J)) - 1: return 0.0
    return sum(p * (c + policy_value(x, J, pf, f)) for p, x, c, _ in advance(apply(s, f(s), J), J, pf))

# ---------------------------------------------------------------- what the LLM sees
CONTRACT = """You run a small workshop and choose one action at a time. Minimise the expected total weighted tardiness: the sum over jobs of weight * max(0, completion time - due time). Times are in minutes.

Rules
- Two identical machines and one technician. A job stays on its machine from the start of setup until it passes inspection.
- Phases: setup, then process, then await_inspection, then inspect. Setup and inspect also occupy the technician for their whole duration. Process and rework do not.
- Inspection never starts by itself; you must choose it. A job's first inspection fails with probability {pf}, independently of other jobs. After a failure, rework starts immediately on the same machine, and the job then awaits a second inspection, which always passes.
- A job is complete, and its machine free, when it passes inspection.
- Nothing can be interrupted. A job cannot start before its release time.
- "wait" means doing nothing until the next event: the end of a phase, or the release of a job.
- You are asked only when the technician is free and there is a real choice. You will be asked again after each action, with the updated state.

Answer with one JSON object with exactly two keys:
"action": one string copied exactly from legal_actions
"worksheet": your notes for your own later decisions in this episode, at most 4000 characters. They are returned to you next time."""
MODEL_NOTE = """

You also receive expected_remaining_cost: for each legal action, the expected additional weighted tardiness if you take it now and continue with the best decisions afterwards, calculated by an executable model of this workshop. Use it as evidence."""


def name(a): return "wait" if a[0] == "wait" else f"{a[0]}:{'ABCDEFGH'[a[2]]}"


def packet(s, J, legal, notes, table):
    L = "ABCDEFGH"; t = s[0]
    where = {m[0]: "on a machine" for m in s[2] if m[0] >= 0}
    d = {"now": t / 2,
         "jobs": {L[i]: {"release": j["r"]/2, "setup": j["s"]/2, "process": j["p"]/2, "inspect": j["q"]/2,
                         "rework": j["w2"]/2, "due": j["d"]/2, "weight": j["w"],
                         "status": "complete" if s[1] >> i & 1 else where.get(i, "not started")}
                  for i, j in enumerate(J)},
         "machines": [{"job": None if m[0] < 0 else L[m[0]], "phase": PHASE[m[1]],
                       "phase_ends_at": (t + m[2]) / 2 if m[2] else None,
                       "first_inspection_failed": bool(m[3])} for m in s[2]],
         "legal_actions": legal, "worksheet": notes}
    if table is not None: d["expected_remaining_cost"] = table
    return json.dumps(d)

# ---------------------------------------------------------------- provider
class Stop(RuntimeError): pass


# Standard text-token prices checked against OpenAI's GPT-5.4 model page,
# 24 December 2026: https://developers.openai.com/api/docs/models/gpt-5.4
# Charge all input at the uncached rate: a conservative estimate when caching applies.
PRICES = {"gpt-5.4-2026-03-05": (2.5, 15.0), "gpt-5.4": (2.5, 15.0)}
DEFAULT_MODEL = "gpt-5.4-2026-03-05"


class OpenAIClient:
    """Responses API in background mode: short polls, so no long-lived connection can time out."""
    def __init__(self, a):
        self.key = os.environ.get("OPENAI_API_KEY", "").strip()
        if not self.key:
            with warnings.catch_warnings():
                warnings.simplefilter("error", getpass.GetPassWarning)
                self.key = getpass.getpass("OpenAI API key (hidden; this process only): ").strip()
        if not self.key: raise SystemExit("An OpenAI API key is required for a live run.")
        self.a = a; self.base = "https://api.openai.com/v1/responses"

    def http(self, method, url, body=None):
        # Retrying a POST after an ambiguous timeout can buy a second generation.
        # Only read-only status polls retry automatically.
        attempts = 1 if method == "POST" else 5
        for k in range(attempts):
            try:
                r = urllib.request.Request(url, method=method, data=None if body is None else json.dumps(body).encode(),
                                           headers={"Authorization": "Bearer " + self.key, "Content-Type": "application/json"})
                with urllib.request.urlopen(r, timeout=60) as f: return json.load(f)
            except urllib.error.HTTPError as e:
                text = e.read().decode("utf8", "replace")[:500].replace(self.key, "[key]")
                try: code = json.loads(text)["error"].get("code")
                except Exception: code = None
                if e.code in (400, 401, 403, 404) or code == "insufficient_quota":
                    raise Stop(f"HTTP {e.code}: {text}")
                err = f"HTTP {e.code}"
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e: err = type(e).__name__
            if k + 1 < attempts: time.sleep(2 ** k * 2)
        raise Stop(f"provider unavailable after {attempts} attempt(s): {err}")

    def ask(self, system, user, effort, _):
        cap = self.a.cap_high if effort == "high" else self.a.cap_low
        r = self.http("POST", self.base, dict(model=self.a.model, background=True, store=True,
            input=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            reasoning={"effort": effort}, text={"format": {"type": "json_object"}}, max_output_tokens=cap, service_tier="default"))
        t0 = time.time()
        while r["status"] in ("queued", "in_progress"):
            if time.time() - t0 > 1500: raise Stop("a response took more than 25 minutes")
            time.sleep(2); r = self.http("GET", self.base + "/" + r["id"])
        if r["status"] in ("failed", "cancelled"): raise Stop(f"response {r['status']}: {r.get('error')}")
        text = "".join(c.get("text", "") for o in r.get("output", []) if o.get("type") == "message" for c in o["content"])
        u = r.get("usage") or {}
        return text, r["status"], dict(input=u.get("input_tokens", 0), output=u.get("output_tokens", 0))


class Mock:
    """Offline stand-in. direct_low errs often, direct_high rarely, model arms read their table."""
    def ask(self, system, user, effort, ctx):
        d = json.loads(user); g = random.Random(user)
        t = d.get("expected_remaining_cost") or ctx["true"]
        a = min(t, key=t.get)
        if "expected_remaining_cost" not in d and g.random() < (.15 if effort == "low" else .03): a = g.choice(d["legal_actions"])
        return json.dumps({"action": a, "worksheet": "mock"}), "completed", dict(input=0, output=0)


ARMS = {"direct_low": ("low", None), "direct_high": ("high", None),
        "model_low": ("low", "correct"), "model_nofail_low": ("low", "omits failure")}

# ---------------------------------------------------------------- running
def outcomes(seed, n, pf):
    g = random.Random(f"outcome-{seed}"); return [g.random() < pf for _ in range(n)]


def episode(a, client, store, arm, case):
    seed = a.seed + case; J = gen_case(seed, a.jobs); fails = outcomes(seed, a.jobs, a.pfail)
    true = Solver(J, a.pfail); wrong = Solver(J, 0.0) if arm == "model_nofail_low" else None
    s, notes, cost, regret, n = START, "", 0.0, 0.0, 0
    while s[1] != true.full:
        acts = actions(s, J)
        if len(acts) == 1: act = acts[0]
        else:
            Q = {name(x): true.q(s, x) for x in acts}; by = {name(x): x for x in acts}
            row = store.get(arm, case, n)
            if row is None:
                store.reserve()
                effort, kind = ARMS[arm]
                table = None if kind is None else {k: round(v, 3) for k, v in
                        (Q if kind == "correct" else {name(x): wrong.q(s, x) for x in acts}).items()}
                sysmsg = CONTRACT.replace("{pf}", str(a.pfail)) + (MODEL_NOTE if table else "")
                user = packet(s, J, list(Q), notes, table); t0 = time.time()
                text, status, tok = client.ask(sysmsg, user, effort, {"true": Q})
                try: val = json.loads(text)
                except ValueError: val = None
                ok = (status == "completed" and isinstance(val, dict) and val.get("action") in by
                      and isinstance(val.get("worksheet"), str))
                row = dict(arm=arm, case=case, step=n, ok=ok, status=status,
                           action=val["action"] if ok else name(rule(s, J, a.pfail)),
                           worksheet=val["worksheet"][:4000] if ok else notes, tokens=tok,
                           seconds=round(time.time() - t0, 2), q=Q, packet=json.loads(user), raw=text)
                store.put(row)
            act, notes = by[row["action"]], row["worksheet"]
            regret += Q[row["action"]] - min(Q.values()); n += 1
        s = apply(s, act, J)
        for p, x, c, res in advance(s, J, a.pfail):       # follow the pre-drawn inspection results
            if all(fails[j] == f for j, f in res.items()): s = x; cost += c; break
    return dict(arm=arm, case=case, cost=cost, regret=regret, decisions=n)


class Store:
    def dollars(self, r): return sum(r["tokens"][k] * p for k, p in zip(("input", "output"), self.price)) / 1e6
    def __init__(self, out, limit, max_usd, price):
        self.price, self.max_usd, self.usd = price, max_usd, 0.0
        self.path = out / "decisions.jsonl"; self.lock = threading.Lock(); self.rows = {}; self.limit = limit; self.new = 0
        self.halt = False
        if self.path.exists():
            for l in self.path.read_text(encoding="utf8").splitlines():
                try: r = json.loads(l)
                except ValueError: continue               # a line cut off by an interrupted run
                self.rows[r["arm"], r["case"], r["step"]] = r
            self.usd = sum(map(self.dollars, self.rows.values()))
            self.path.write_text("".join(json.dumps(r) + "\n" for r in self.rows.values()), encoding="utf8")
    def get(self, *k): return self.rows.get(k)
    def reserve(self):
        with self.lock:
            if self.halt: raise Stop("stopped after another worker failed")
            if self.new >= self.limit: raise Stop(f"call limit of {self.limit} reached")
            if self.usd >= self.max_usd: raise Stop(f"spending cap of ${self.max_usd:.2f} reached (--max-usd)")
            self.new += 1
    def put(self, r):
        with self.lock:
            self.rows[r["arm"], r["case"], r["step"]] = r; self.usd += self.dollars(r)
            with self.path.open("a", encoding="utf8") as f: f.write(json.dumps(r) + "\n")


def run(a):
    if not a.mock and a.model not in PRICES:
        raise SystemExit("No verified OpenAI price configured for this model; use gpt-5.4-2026-03-05 or gpt-5.4.")
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    cfg = {k: getattr(a, k) for k in ("model", "jobs", "pfail", "seed", "cap_low", "cap_high", "mock")}
    cfg["provider"] = "openai"
    cfg["price_per_million"] = list(PRICES[a.model]) if a.model in PRICES else None
    cfg["script_sha256"] = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    f = out / "config.json"
    if f.exists() and json.loads(f.read_text()) != cfg:
        raise SystemExit("This folder was started with different settings or a changed script. Use a new --out folder.")
    f.write_text(json.dumps(cfg, indent=1))
    client = Mock() if a.mock else OpenAIClient(a)
    store = Store(out, a.max_calls, a.max_usd, PRICES.get(a.model, (0, 0)))
    work = [(arm, c) for c in range(a.cases) for arm in a.arms]; print(f"{len(work)} episodes, up to {a.max_calls} new calls; spent in this folder so far: ${store.usd:.2f} of ${a.max_usd:.2f}")
    done, err = 0, None
    with cf.ThreadPoolExecutor(a.workers) as ex:
        fut = {ex.submit(episode, a, client, store, *w): w for w in work}
        for x in cf.as_completed(fut):
            try: r = x.result()
            except Exception as e:
                store.halt = True
                if err is None or str(err).startswith("stopped"): err = e
                continue
            with (out / "episodes.jsonl").open("a") as g: g.write(json.dumps(r) + "\n")
            done += 1; print(f"[{done}/{len(work)}] case {r['case']:2d} {r['arm']:17s} sampled action-regret sum {r['regret']:.2f}   ${store.usd:.2f}", flush=True)
    if err: print(f"\nSTOPPED: {err}\nFinished work is saved. Fix the problem and run the same command to resume."); sys.exit(1)
    report(a)


def report(a):
    out = Path(a.out); cfg = json.loads((out / "config.json").read_text()); N, pf = cfg["jobs"], cfg["pfail"]
    ep = {}
    for l in (out / "episodes.jsonl").read_text().splitlines(): r = json.loads(l); ep[r["arm"], r["case"]] = r
    dec = [json.loads(l) for l in (out / "decisions.jsonl").read_text(encoding="utf8").splitlines()]
    arms = [x for x in ARMS if any(k[0] == x for k in ep)]
    cases = sorted(c for c in {k[1] for k in ep} if all((x, c) in ep for x in arms))
    if not cases: raise SystemExit("No case is finished in every arm yet.")
    opt, gap = [], {x: [ep[x, c]["regret"] for c in cases] for x in arms}; gap["simple rule"] = []
    for c in cases:
        J = gen_case(cfg["seed"] + c, N); v = Solver(J, pf).v(START); opt.append(v)
        gap["simple rule"].append(policy_value(START, J, pf, lambda s: rule(s, J, pf)) - v)
    g = random.Random(1); idx = [[g.randrange(len(cases)) for _ in cases] for _ in range(4000)]
    ci = lambda f: (lambda z: (z[100], z[3899]))(sorted(map(f, idx)))
    pct = lambda x, I: 100 * sum(gap[x][i] for i in I) / max(1e-9, sum(opt[i] for i in I))
    full = range(len(cases)); L = [f"# B2 use experiment\n", f"Model `{cfg['model']}`{' (MOCK, not evidence)' if cfg['mock'] else ''}. {len(cases)} paired cases, {N} jobs, failure probability {pf}. Mean optimum {sum(opt)/len(opt):.2f}." +
        (f" API cost, estimated from list prices: ${sum(d['tokens']['input']*PRICES[cfg['model']][0] + d['tokens']['output']*PRICES[cfg['model']][1] for d in dec)/1e6:.2f}." if cfg["model"] in PRICES and not cfg["mock"] else "") + "\n",
        "| Arm | Extra cost over optimum | 95% interval | Best action chosen | Invalid | Output tokens per decision | Median seconds |", "|---|---:|---|---:|---:|---:|---:|"]
    for x in ["simple rule"] + arms:
        lo, hi = ci(lambda I: pct(x, I)); r = [d for d in dec if d["arm"] == x and d["case"] in cases]
        L.append(f"| {x} | {pct(x, full):.1f}% | {lo:.1f} to {hi:.1f} | " + ("- | - | - | - |" if not r else
            f"{100*sum(d['q'][d['action']] < min(d['q'].values()) + 1e-6 for d in r)/len(r):.0f}% | {sum(not d['ok'] for d in r)}/{len(r)} | {sum(d['tokens']['output'] for d in r)/len(r):.0f} | {sorted(d['seconds'] for d in r)[len(r)//2]:.1f} |"))
    L.append("\nLLM extra cost is estimated by summing exact optimal-continuation action regrets along one sampled path per case; it is not an exact per-case policy expectation. For the simple rule the expectation is evaluated exactly.\n")
    for x, y in (("direct_high", "model_low"), ("direct_low", "model_low"), ("model_nofail_low", "model_low")):
        if x in arms and y in arms:
            lo, hi = ci(lambda I: pct(x, I) - pct(y, I)); L.append(f"- {x} minus {y}: {pct(x, full)-pct(y, full):.1f} points (95% interval {lo:.1f} to {hi:.1f})")
    if "direct_high" in arms:
        v = pct("direct_high", full)
        L.append(f"\n**Stopping rule:** direct_high is {v:.1f}% above the optimum; the threshold is 5%. " +
                 ("Stop: this case leaves too little room. Try 6 jobs." if v <= 5 else "Continue to model construction.") +
                 " Read this with the interval: 20 cases is a pilot.")
    (out / "report.md").write_text("\n".join(L) + "\n", encoding="utf8"); print("\n" + "\n".join(L))


if __name__ == "__main__":
    P = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    P.add_argument("command", choices=["run", "report"]); P.add_argument("--out", required=True)
    P.add_argument("--cases", type=int, default=20); P.add_argument("--jobs", type=int, default=5)
    P.add_argument("--pfail", type=float, default=0.3); P.add_argument("--seed", type=int, default=5_000_000)
    P.add_argument("--arms", nargs="+", choices=list(ARMS), default=["direct_low", "direct_high", "model_low"])
    P.add_argument("--model", default=DEFAULT_MODEL); P.add_argument("--workers", type=int, default=4)
    P.add_argument("--cap-low", type=int, default=16000); P.add_argument("--cap-high", type=int, default=64000)
    P.add_argument("--max-calls", type=int, default=1000); P.add_argument("--max-usd", type=float, default=15.0); P.add_argument("--mock", action="store_true")
    A = P.parse_args(); run(A) if A.command == "run" else report(A)
