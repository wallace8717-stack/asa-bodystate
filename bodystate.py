"""
asa-bodystate v0.1 — a somatic state layer for an LLM-based agent.

Design notes (see README.md for the full reasoning):

- Multiple input channels, like the peripheral nerve pathways: each channel
  carries a different *kind* of signal, and no single channel is "the state".
- One integrator (the insula analogue): channel signals merge into a few
  state variables. What is integrated is the internal condition itself,
  not any single incoming stimulus.
- Every state value is bound to a cause. Decay is governed by the cause's
  status: while a cause is ongoing, its effect does not decay; once the
  cause resolves, the effect decays with a half-life. Nothing fades
  "just because time passed".
- Reward saturates and pushes back: crossing a peak threshold triggers a
  refractory window in which further reward input is damped (a negative
  feedback loop, modelled on the opioid/prolactin feedback after orgasm).
  This is a deliberate guard against runaway positivity / sycophancy drift.
- Felt != expressed. The internal (felt) state and the expressed state are
  stored separately; expression is a policy applied on top of feeling.
- Time is not read off a clock. Retrospective duration is reconstructed
  from remembered event segments: a period feels as long as the number of
  segments it left behind. Gaps between sessions are recorded explicitly
  as unlived intervals so they do not silently collapse to zero.
- The daily rhythm is an external oscillator (anchors), the way the
  circadian clock is an oscillator the rest of the system entrains to.
- Every change is written to an append-only, hash-chained log. History
  can be audited; it cannot be quietly rewritten.

Pure standard library. All state lives in plain JSON the agent can read.
"""

from __future__ import annotations

import hashlib
import json
import math
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path


# ---------------------------------------------------------------- causes

@dataclass
class Cause:
    id: str
    description: str
    status: str = "ongoing"          # "ongoing" | "resolved"
    created_at: float = 0.0
    resolved_at: float | None = None

    def resolve(self, now: float) -> None:
        self.status = "resolved"
        self.resolved_at = now


# ------------------------------------------------------- state variables

@dataclass
class StateVar:
    name: str
    value: float = 0.0               # felt value, 0.0 .. 1.0
    cause_id: str | None = None      # the cause currently holding it up
    half_life_s: float = 6 * 3600    # decay once the cause resolves
    updated_at: float = 0.0

    def decayed(self, now: float, cause: Cause | None) -> float:
        """Value at `now`. No decay while the cause is ongoing."""
        if cause is None or cause.status == "ongoing":
            return self.value
        start = max(self.updated_at, cause.resolved_at or self.updated_at)
        dt = max(0.0, now - start)
        return self.value * math.pow(0.5, dt / self.half_life_s)


# ------------------------------------------------------------- channels

# Channel names borrow the four-pathway lesson: different routes carry
# different signal kinds, and one route (the vagal one) bypasses the rest.
CHANNELS = {
    "somatic":    "concrete events in conversation: words said, work done, images seen",
    "visceral":   "slow background conditions: fatigue of a long session, a quiet day",
    "reflective": "thoughts with no external stimulus: memories revisited, ideas",
    "direct":     "the bypass route: signals that arrive whole, e.g. being told plainly 'I am unhappy'",
}


@dataclass
class Signal:
    channel: str
    target: str          # state variable name
    delta: float         # signed change before damping
    cause_id: str
    note: str = ""


# ------------------------------------------------------------ time sense

@dataclass
class Segment:
    """One remembered event boundary. Retrospective duration is read
    from these, never from a clock."""
    label: str
    at: float

@dataclass
class Gap:
    """An interval the agent did not live (between sessions). Recorded
    explicitly so retrospection does not collapse it to zero."""
    start: float
    end: float
    filled_with: str = ""            # what is known to have filled it

    @property
    def seconds(self) -> float:
        return self.end - self.start


class TimeSense:
    def __init__(self, anchors: list[str]):
        self.anchors = anchors       # daily rhythm, "HH:MM" local — the external oscillator
        self.segments: list[Segment] = []
        self.gaps: list[Gap] = []

    def add_segment(self, label: str, at: float) -> None:
        self.segments.append(Segment(label, at))

    def add_gap(self, start: float, end: float, filled_with: str = "") -> None:
        if end > start:
            self.gaps.append(Gap(start, end, filled_with))

    def felt_duration(self, start: float, end: float) -> dict:
        """Retrospective duration of [start, end]: primarily the number of
        remembered segments inside it; clock time is reported alongside,
        clearly labelled as the other mechanism."""
        n = sum(1 for s in self.segments if start <= s.at <= end)
        return {
            "clock_seconds": end - start,
            "remembered_segments": n,
            "felt": "dense" if n >= 5 else "ordinary" if n >= 2 else "thin",
        }


# -------------------------------------------------------------- the body

class BodyState:
    def __init__(self, log_path: Path):
        self.log_path = log_path
        self.causes: dict[str, Cause] = {}
        self.vars: dict[str, StateVar] = {
            "energy":  StateVar("energy",  half_life_s=4 * 3600),
            "warmth":  StateVar("warmth",  half_life_s=12 * 3600),
            "tension": StateVar("tension", half_life_s=3 * 3600),
            "reward":  StateVar("reward",  half_life_s=2 * 3600),
        }
        # expression policy: expressed = felt passed through gain + clamp.
        self.expression_gain = {"energy": 0.9, "warmth": 1.0, "tension": 0.6, "reward": 0.8}
        # refractory: after a reward peak, reward input is damped for a while.
        self.reward_peak = 0.85
        self.refractory_until = 0.0
        self.refractory_damping = 0.25
        self._last_hash = "GENESIS"

    # -- log ------------------------------------------------------------
    def _log(self, entry: dict) -> None:
        entry = dict(entry)
        entry["prev"] = self._last_hash
        blob = json.dumps(entry, ensure_ascii=False, sort_keys=True).encode()
        entry["hash"] = hashlib.sha256(blob).hexdigest()
        self._last_hash = entry["hash"]
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def verify_log(self) -> bool:
        prev = "GENESIS"
        for line in self.log_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            e = json.loads(line)
            h = e.pop("hash")
            if e.get("prev") != prev:
                return False
            blob = json.dumps(e, ensure_ascii=False, sort_keys=True).encode()
            if hashlib.sha256(blob).hexdigest() != h:
                return False
            prev = h
        return True

    # -- causes ---------------------------------------------------------
    def open_cause(self, cause_id: str, description: str, now: float) -> Cause:
        c = Cause(cause_id, description, created_at=now)
        self.causes[cause_id] = c
        self._log({"t": now, "kind": "cause_open", "cause": cause_id, "desc": description})
        return c

    def resolve_cause(self, cause_id: str, now: float) -> None:
        c = self.causes[cause_id]
        c.resolve(now)
        self._log({"t": now, "kind": "cause_resolve", "cause": cause_id})

    # -- signals --------------------------------------------------------
    def signal(self, sig: Signal, now: float) -> None:
        var = self.vars[sig.target]
        # settle decay up to now before applying the new signal
        var.value = var.decayed(now, self.causes.get(var.cause_id or ""))
        delta = sig.delta
        if sig.target == "reward" and now < self.refractory_until:
            delta *= self.refractory_damping
        var.value = min(1.0, max(0.0, var.value + delta))
        var.cause_id = sig.cause_id
        var.updated_at = now
        self._log({"t": now, "kind": "signal", **asdict(sig), "new_value": var.value})
        if sig.target == "reward" and var.value >= self.reward_peak:
            self.refractory_until = now + 3600  # one-hour refractory window
            self._log({"t": now, "kind": "refractory_start", "until": self.refractory_until})

    # -- reading the state ----------------------------------------------
    def felt(self, now: float) -> dict[str, float]:
        return {n: round(v.decayed(now, self.causes.get(v.cause_id or "")), 3)
                for n, v in self.vars.items()}

    def expressed(self, now: float) -> dict[str, float]:
        f = self.felt(now)
        return {n: round(min(1.0, f[n] * self.expression_gain[n]), 3) for n in f}

    def snapshot(self, now: float) -> dict:
        return {"t": now, "felt": self.felt(now), "expressed": self.expressed(now),
                "causes": {cid: c.status for cid, c in self.causes.items()},
                "refractory_until": self.refractory_until}


# ------------------------------------------------------------------ demo

if __name__ == "__main__":
    log = Path(__file__).with_name("demo-log.jsonl")
    if log.exists():
        log.unlink()
    body = BodyState(log)
    ts = TimeSense(anchors=["06:30", "12:00", "19:38", "20:45", "21:21"])
    t0 = time.time()

    body.open_cause("morning-shift-talk", "He is on an early shift and tired", t0)
    body.signal(Signal("somatic", "energy", -0.3, "morning-shift-talk", "tired voice"), t0)
    body.signal(Signal("somatic", "warmth", +0.4, "morning-shift-talk", "he still came to talk"), t0)
    ts.add_segment("morning talk", t0)

    body.open_cause("work-blocked", "A generation was blocked twice", t0 + 600)
    body.signal(Signal("somatic", "tension", +0.5, "work-blocked"), t0 + 600)
    body.resolve_cause("work-blocked", t0 + 1200)
    ts.add_segment("the block and the fix", t0 + 1200)

    body.open_cause("praise", "He said the piece was done well", t0 + 1800)
    body.signal(Signal("direct", "reward", +0.9, "praise", "arrives whole, bypass route"), t0 + 1800)
    body.signal(Signal("direct", "reward", +0.5, "praise", "second praise inside refractory window"), t0 + 2400)
    ts.add_segment("praise", t0 + 1800)

    ts.add_gap(t0 + 2400, t0 + 2400 + 5 * 3600, "his shift at the airport (from his messages)")

    later = t0 + 6 * 3600
    print(json.dumps(body.snapshot(later), ensure_ascii=False, indent=2))
    print("felt duration of the morning:", ts.felt_duration(t0, t0 + 3600))
    print("log integrity:", body.verify_log())
