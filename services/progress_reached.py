"""How far a run got: each planned step's stroke reached, read from its result index.

A failed or cancelled run keeps the frames Abaqus saved before it stopped. This
says, per planned step, whether it finished, and for the step where the run
stopped, the share of the step and the stroke reached. Measured history is used
where the result has it; otherwise the stroke follows the step's linear ramp and
is labelled ``prescribed``. Nothing here changes the stored evidence.
"""

import math

# Step time within this share of the planned duration counts as finished.
FINISHED = 1e-6


def _number(value):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def _planned_mm(step, index):
    stroke = _number(step.get("stroke_mm"))
    if stroke is not None:
        return stroke
    clips = (index.get("clip") or {}).get("clips") or []
    travel = [math.sqrt(sum(float(v) ** 2 for v in c["displacement"]))
              for c in clips if c.get("displacement") and all(_number(v) is not None for v in c["displacement"])]
    return max(travel) if travel else None


def reached(index):
    """Per-step progress of a result index, and the step where the run stopped."""
    planned = [s for s in (index.get("steps") or []) if isinstance(s, dict)]
    frames = index.get("frames") or []
    history = index.get("history") or []
    ids = {}
    for position, step in enumerate(planned):
        for key in (step.get("id"), step.get("name")):
            if key:
                ids[str(key).lower()] = position

    def position_of(entry):
        for key in (entry.get("step_id"), entry.get("step")):
            if key and str(key).lower() in ids:
                return ids[str(key).lower()]
        return None

    starts, start = [], 0.0
    for step in planned:
        starts.append(start)
        start += _number(step.get("duration_s")) or 0.0
    field_time, curve_time, curve_mm, last = {}, {}, {}, -1
    for entry in frames:
        where = position_of(entry)
        local = _number(entry.get("local_time"))
        if where is None or local is None:
            continue
        field_time[where] = max(field_time.get(where, 0.0), local)
        last = max(last, where)
    for row in history:
        where = position_of(row)
        total = _number(row.get("time"))
        if where is None or total is None:
            continue
        local = total - starts[where]
        if local >= curve_time.get(where, -math.inf):
            curve_time[where] = local
            shift = _number(row.get("displacement"))
            if shift is not None:
                curve_mm[where] = abs(shift)
        last = max(last, where)
    steps = []
    for position, step in enumerate(planned):
        duration = _number(step.get("duration_s"))
        stroke = _planned_mm(step, index)
        local = max(field_time.get(position, -math.inf), curve_time.get(position, -math.inf))
        if position < last or (duration and local >= duration * (1 - FINISHED)):
            state, fraction = "complete", 1.0
        elif position == last:
            state = "stopped"
            fraction = min(1.0, max(0.0, local / duration)) if duration else None
        else:
            state, fraction = "not_started", 0.0
        entry = {"step": step.get("name"), "id": step.get("id"), "role": step.get("role"), "state": state,
                 "fraction": fraction, "planned_mm": stroke, "reached_mm": None, "basis": None,
                 "field_fraction": None, "field_mm": None}
        if state == "complete" and stroke is not None:
            entry.update(reached_mm=stroke, basis="planned")
        elif state == "stopped" and stroke is not None:
            if position in curve_mm:
                entry.update(reached_mm=curve_mm[position], basis="measured")
            elif fraction is not None:
                entry.update(reached_mm=fraction * stroke, basis="prescribed")
        if state != "not_started" and position in field_time and duration:
            entry["field_fraction"] = min(1.0, field_time[position] / duration)
            if stroke is not None:
                at = [abs(_number(r.get("displacement")) or 0.0) for r in history
                      if position_of(r) == position and _number(r.get("time")) is not None
                      and abs(_number(r["time"]) - starts[position] - field_time[position]) <= 1e-9]
                entry["field_mm"] = at[-1] if at else entry["field_fraction"] * stroke
        steps.append(entry)
    stopped = next((s for s in steps if s["state"] == "stopped"), None)
    if stopped is None and index.get("availability", "complete") != "complete" and last >= 0:
        upcoming = steps[last + 1] if last + 1 < len(steps) else None
        if upcoming is not None:
            # Every saved step finished: the run stopped as the next one began.
            stopped = upcoming
            stopped.update(state="stopped", fraction=0.0)
            if stopped["planned_mm"] is not None:
                stopped.update(reached_mm=0.0, basis="prescribed")
        else:
            # The motion finished but the run did not: report the last step as reached.
            stopped = steps[last]
    return {"steps": steps, "stopped": stopped,
            "complete": bool(steps) and all(s["state"] == "complete" for s in steps)}
