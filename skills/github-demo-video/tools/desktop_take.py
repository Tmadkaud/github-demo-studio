"""Automatic takes outside the browser: one desktop window is recorded while a scene runs (window_rec, or Clipchamp before).

Two kinds of apps (environment "observe" field, references/hors-navigateur.md):
  blind  GitHub Copilot app (Computer Use refuses it: built-in safety policy). A *stage* chat of the app
         receives a natural prompt (create_session + kickoff) and drives the app with its own tools
         (navigate_to_my_work, navigate_to_github_item, navigate_to, open_canvas...). The producing session
         never observes the app: no Computer Use on it, and no look at the recording (no contact sheet,
         still, frame or OCR). The edit comes from the logs: the scene's events.jsonl + the marks below.
  open   apps that Computer Use may drive and observe: the recording can be reviewed like any clip.

  python desktop_take.py mark    <project> <take> <event> [--t EPOCH_MS] [--value V]
  python desktop_take.py recwait <project> <take> [--timeout 40]
  python desktop_take.py stop    <project> <take> [--timeout 240]
  python desktop_take.py collect <project> <take> [--file RECORDING] [--copy]
  python desktop_take.py cut     <project> <take> [--events PATH] [--max-step 14] [--dry-run]
  python desktop_take.py status  <project>

Recorder (default since 01/12/2026, no human in the loop): capture/window_rec.mjs, run in the background
  node %LOCALAPPDATA%\\github-demo-studio\\capture\\window_rec.mjs --window "GitHub Copilot" --out <project>\\takes --name <take>
  then recwait (waits for "recording" and checks that the captured window handle is the one of that exact title:
  stops the recording and exits 3 otherwise), the scene, then stop (creates <take>.stop, waits for the file) and
  collect (reads <take>.rec.json: file, rec_start/rec_stop marks, stop_latency 0).

Take plan: <project>/takes/<take>.json (templates/take.example.json): lang, langs (languages whose edits come from
this take; default [lang]), clip, storyboard, observe, stage {name, prompt, model, reasoning_effort, mode, session_id},
steps [{scene, label, match: {tool, args}} or {scene, label, mark}; scene null = boundary only; a step may set its own
"storyboard" (one recording for several videos), "lead" and "tail", "at": "start" (anchor on the start of the call,
e.g. a long create_session), "max" (seconds kept, default --max-step) and "speed" (1 to 2.5: playback rate of the
segment, kept as such in the versions without voice-over); match {"tool": "@prompt"} = the next prompt typed by
a person in the scene, e.g. the first message of a Project created by Thierry during the take], lead, tail,
stop_latency. Stage "session_id": "self" (or the producing session id) = takes driven by the producing conversation.
Marks for takes without window_rec (epoch ms from JavaScript Date.now() inside the Computer Use evaluation when possible):
  rec_start  just after the click on Clipchamp's "Share" (recording started)
  stage      the stage session id (--value), right after create_session
  shown      just after navigate_to(stage): the stage conversation is on screen
  back       just after the final navigate_to(stage) (closing shot)
  rec_stop   Date.now() just BEFORE the click on "Stop and review"
collect: <take>.rec.json of window_rec when present; otherwise the newest "* - Screen - *.webm" of Downloads written
  after rec_start (Clipchamp's local copy after "Save and edit") or --file -> takes/<take>.<ext> (moved; --copy keeps
  it), duration/size/fps from ffprobe only.
cut: recording t0 = rec_stop + stop_latency - duration (window_rec: stoppedAt - duration, exact to 0.1 s); each step's
  anchor (end of the matching tool call in the scene's events.jsonl, or a mark) becomes a segment
  [anchor - lead, next anchor - tail] (at most max s); consecutive steps of one scene are merged.
  --sync check (default) reports whether each anchor is followed by a picture change within 1.5 s (ffmpeg scene
  score >= 0.02 or end of a still period: timing only); 30/11/2026 take: 5/5, 0.06 to 0.69 s; navigation views on
  01/12/2026: 4/4, 0.22 to 0.28 s; text streaming in a conversation changes the picture too little (1/4).
  Writes clips/<clip> (30 fps, H.264, no sound), clips/<clip>.blind.json (blind takes: sheets.py, ocr.py and
  render.py --stills refuse the clip), edits/<SID>.<lang>.json (segments + "blind"; scenes of other takes are kept)
  and takes/<take>.report.json. Exit code 2 when a step is missing or shorter than 3 s (retake).
"""
import argparse
import datetime as dt
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import FPS, Project, count_frames, ffmpeg_exe, ffprobe_exe, load_json, now_iso, save_json  # noqa: E402

SESSION_STATE = os.path.join(os.environ.get("COPILOT_HOME") or os.path.join(os.path.expanduser("~"), ".copilot"), "session-state")
DOWNLOADS = os.path.join(os.path.expanduser("~"), "Downloads")
MIN_STEP = 3.0
APP_TOOLS = ("navigate_to", "navigate_to_my_work", "navigate_to_github_item", "open_canvas", "invoke_canvas_action",
             "create_session", "open_pr_session", "open_issue_session", "publish_chat_update", "send_session_message")


def take_path(p, take):
    return p.path("takes", take + ".json")


def load_take(p, take):
    path = take_path(p, take)
    if not os.path.exists(path):
        raise SystemExit(f"no take plan {path} (copy templates/take.example.json)")
    t = load_json(path)
    t.setdefault("take", take)
    t.setdefault("marks", {})
    return t


def iso_local(sec):
    return dt.datetime.fromtimestamp(sec).astimezone().isoformat(timespec="milliseconds")


def parse_ts(s):
    """events.jsonl timestamp (UTC ISO, Z) -> epoch seconds."""
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def probe(path):
    out = subprocess.run([ffprobe_exe(), "-v", "error", "-show_entries", "format=duration,size:stream=codec_name,width,height,avg_frame_rate",
                          "-select_streams", "v:0", "-of", "json", path], capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    s = (j.get("streams") or [{}])[0]
    dur = j.get("format", {}).get("duration")
    if dur in (None, "N/A"):  # WebM from a screen capture may lack a container duration: decode to measure
        err = subprocess.run([ffmpeg_exe(), "-hide_banner", "-nostats", "-i", path, "-map", "0:v:0", "-f", "null", "-"],
                             capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
        times = re.findall(r"time=(\d+):(\d+):([\d.]+)", err)
        dur = (int(times[-1][0]) * 3600 + int(times[-1][1]) * 60 + float(times[-1][2])) if times else None
    num, _, den = str(s.get("avg_frame_rate", "0/1")).partition("/")
    fps = float(num) / float(den or 1) if float(den or 1) else 0.0
    return {"duration": round(float(dur), 3) if dur else None, "width": s.get("width"), "height": s.get("height"),
            "codec": s.get("codec_name"), "avg_fps": round(fps, 2), "size_mb": round(int(j.get("format", {}).get("size", 0)) / 1e6, 1)}


# ---------- mark ----------

def cmd_mark(p, a):
    t = load_take(p, a.take)
    sec = (a.t / 1000.0) if a.t else dt.datetime.now().timestamp()
    entry = {"t": round(sec, 3), "iso": iso_local(sec)}
    if a.value:
        entry["value"] = a.value
    t["marks"][a.event] = entry
    if a.event == "stage" and a.value:
        t.setdefault("stage", {})["session_id"] = a.value
    save_json(take_path(p, a.take), t)
    print(f"{a.take}: {a.event} = {entry['iso']}{' ' + a.value if a.value else ''}")


# ---------- recorder (window_rec.mjs) ----------

def rec_state(p, take):
    path = p.path("takes", take + ".rec.json")
    return load_json(path) if os.path.exists(path) else {}


def window_handle(title):
    """Handle of the top-level window with exactly this title (0 when none), the window Edge auto-selects."""
    if os.name != "nt":
        return 0
    import ctypes
    return int(ctypes.windll.user32.FindWindowW(None, title) or 0)


def cmd_recwait(p, a):
    """Waits until window_rec.mjs records, then checks that it captures the window of that exact title."""
    t0 = time.time()
    st = {}
    while time.time() - t0 < a.timeout:
        st = rec_state(p, a.take)
        if st.get("state") in ("recording", "error", "stopped", "ended"):
            break
        time.sleep(0.5)
    if st.get("state") != "recording":
        print(f"{a.take}: recorder state {st.get('state') or 'absent'} {st.get('error', '')}")
        return 2
    label = str(st.get("label", ""))
    hwnd = window_handle(st.get("window", ""))
    m = re.match(r"window:(\d+):", label)
    if not m or not hwnd or int(m.group(1)) != hwnd:
        open(p.path("takes", a.take + ".stop"), "w").close()
        print(f"{a.take}: WRONG SOURCE {label!r} (window « {st.get('window')} » handle {hwnd}): recording stopped")
        return 3
    s = st.get("settings") or {}
    print(f"{a.take}: recording « {st.get('window')} » (handle {hwnd}, {s.get('width')}x{s.get('height')}, {st.get('mime')}) "
          f"since {iso_local(st['startedAt'] / 1000.0)}")
    return 0


def cmd_stop(p, a):
    """Asks window_rec.mjs to stop, waits for the file, then collects it."""
    open(p.path("takes", a.take + ".stop"), "w").close()
    t0 = time.time()
    st = {}
    while time.time() - t0 < a.timeout:
        st = rec_state(p, a.take)
        if st.get("state") in ("stopped", "error"):
            break
        time.sleep(0.5)
    if st.get("state") != "stopped":
        print(f"{a.take}: recorder state {st.get('state')} {st.get('error', '')}")
        return 2
    a.file, a.copy = None, False
    return cmd_collect(p, a)


# ---------- collect ----------

def cmd_collect(p, a):
    t = load_take(p, a.take)
    rec = rec_state(p, a.take)
    if not a.file and rec.get("state") == "stopped" and rec.get("file") and os.path.exists(rec["file"]):
        src = rec["file"]
        t["marks"]["rec_start"] = {"t": round(rec["startedAt"] / 1000.0, 3), "iso": iso_local(rec["startedAt"] / 1000.0), "value": "window_rec onstart"}
        t["marks"]["rec_stop"] = {"t": round(rec["stoppedAt"] / 1000.0, 3), "iso": iso_local(rec["stoppedAt"] / 1000.0), "value": "window_rec stop"}
        t["stop_latency"] = 0.0
        t["recorder"] = {"tool": "window_rec", "label": rec.get("label"), "mime": rec.get("mime"), "settings": rec.get("settings")}
    elif a.file:
        src = os.path.abspath(a.file)
    else:
        since = (t["marks"].get("rec_start") or t["marks"].get("rec_stop") or {}).get("t", 0) - 5
        cands = [f for f in glob.glob(os.path.join(DOWNLOADS, "* - Screen - *.webm")) if os.path.getmtime(f) >= since]
        if not cands:
            raise SystemExit("no new Clipchamp recording (* - Screen - *.webm) in Downloads since the take started: "
                             "click « Save and edit » in Clipchamp and wait for the local copy, or pass --file")
        src = max(cands, key=os.path.getmtime)
    if not os.path.exists(src):
        raise SystemExit("recording not found: " + src)
    dst = p.path("takes", a.take + os.path.splitext(src)[1].lower())
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.abspath(src) != os.path.abspath(dst):
        (shutil.copy2 if a.copy else shutil.move)(src, dst)
    info = probe(dst)
    t["recording"] = dict(info, file=os.path.basename(dst), source=src, collected=now_iso())
    save_json(take_path(p, a.take), t)
    print(f"{a.take}: {dst}  {info['width']}x{info['height']} {info['codec']} {info['duration']} s  ~{info['avg_fps']} fps  {info['size_mb']} MB"
          f"  ({'copied' if a.copy else 'moved'} from {src})")


# ---------- cut ----------

def scene_events(path, since=None):
    """Tool calls (end time, name, args), user prompts and assistant messages of an events.jsonl.
    since: epoch seconds; earlier events are skipped (long logs, e.g. the producing session itself)."""
    calls, starts, msgs, prompts = [], {}, [], []
    keep = ('"tool.execution_start"', '"tool.execution_complete"', '"user.message"', '"assistant.message"')
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not any(k in line for k in keep):
                continue
            try:
                e = json.loads(line)
            except ValueError:
                continue
            typ, d = e.get("type"), e.get("data") or {}
            if since is not None and parse_ts(e["timestamp"]) < since:
                continue
            if typ == "user.message":
                src = str(d.get("source") or "")
                prompts.append({"t": parse_ts(e["timestamp"]), "text": d.get("content") or "", "from_agent": src.startswith("agent")})
            elif typ == "tool.execution_start":
                args = d.get("arguments")
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except ValueError:
                        args = {"raw": args}
                starts[d.get("toolCallId")] = (parse_ts(e["timestamp"]), d.get("toolName"), args or {})
            elif typ == "tool.execution_complete" and d.get("toolCallId") in starts:
                t0, name, args = starts.pop(d["toolCallId"])
                calls.append({"t": parse_ts(e["timestamp"]), "t_start": t0, "tool": name, "args": args, "ok": d.get("success", True)})
            elif typ == "assistant.message" and (d.get("content") or "").strip():
                msgs.append({"t": parse_ts(e["timestamp"]), "text": d["content"].strip()})
    for t0, name, args in starts.values():  # started, never completed (should not happen)
        calls.append({"t": t0, "t_start": t0, "tool": name, "args": args, "ok": None})
    calls.sort(key=lambda c: c["t"])
    return calls, msgs, prompts


def args_match(want, got):
    for k, v in (want or {}).items():
        g = got.get(k)
        if isinstance(v, str):
            if g is None or v.lower() not in str(g).lower():
                return False
        elif g != v:
            return False
    return True


def events_file(t, override):
    if override:
        return override
    sid = (t.get("stage") or {}).get("session_id") or (t["marks"].get("stage") or {}).get("value")
    if not sid or sid == "self":
        sid = os.environ.get("COPILOT_AGENT_SESSION_ID")
    if not sid:
        raise SystemExit("unknown scene session: mark 'stage' --value <id> or pass --events")
    path = os.path.join(SESSION_STATE, sid, "events.jsonl")
    if not os.path.exists(path):
        raise SystemExit("scene log not found: " + path)
    return path


def scene_changes(path, threshold=0.02):
    """Times (s) where the picture changes: ffmpeg scene score above `threshold`, plus the ends of still
    periods (freezedetect). Timing signals only, no image content. A dark desktop UI changes little: a panel
    or a page opening scores 0.02 to 0.1, and two detail pages with the same layout less than 0.02."""
    err = subprocess.run([ffmpeg_exe(), "-hide_banner", "-nostats", "-i", path, "-an", "-vf", f"select='gt(scene,{threshold})',showinfo",
                          "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    out = [float(m) for m in re.findall(r"pts_time:([\d.]+)", err)]
    err = subprocess.run([ffmpeg_exe(), "-hide_banner", "-nostats", "-i", path, "-an", "-vf", "fps=10,freezedetect=n=0.0005:d=1",
                          "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    out += [float(m) for m in re.findall(r"freeze_end: ([\d.]+)", err)]
    return sorted(set(round(x, 2) for x in out))


def change_delays(changes, rel, window=1.5):
    """For each anchor (recording s), delay of the first picture change in [anchor - 0.2, anchor + window]."""
    out = []
    for r in rel:
        nxt = [c for c in changes if r - 0.2 <= c <= r + window]
        out.append(round(nxt[0] - r, 2) if nxt else None)
    return out


def sync_offset(changes, rel, span=1.5, latency=0.5):
    """Small correction (s, within +-span) of the anchors' recording times: a navigation tool changes the view
    about `latency` s after it returns. Only a fine adjustment: the start computed from rec_stop - duration is
    the reference (streaming text in the conversation also changes the picture, just before each tool call)."""
    if not changes or not rel:
        return 0.0, None
    best = None
    for k in range(int(-span * 10), int(span * 10) + 1):
        o = k / 10.0
        delays = change_delays(changes, [r + o for r in rel])
        score = sum(2.0 if d is None else abs(d - latency) for d in delays)
        if best is None or score < best[0] - 1e-9 or (abs(score - best[0]) < 1e-9 and abs(o) < abs(best[1])):
            best = (score, o, delays)
    return best[1], {"score": round(best[0], 2), "delays": best[2]}


def cmd_cut(p, a):
    t = load_take(p, a.take)
    rec = t.get("recording") or {}
    if not rec.get("file"):
        raise SystemExit("run collect first")
    src = p.path("takes", rec["file"])
    dur = rec.get("duration") or probe(src)["duration"]
    marks = t["marks"]
    warnings = []
    lat = float(t.get("stop_latency", 0.3))
    window_rec = (t.get("recorder") or {}).get("tool") == "window_rec"
    if "rec_stop" in marks:
        t0 = marks["rec_stop"]["t"] + lat - dur
        if "rec_start" in marks:
            delta = t0 - marks["rec_start"]["t"]
            lo, hi = (-3.0, 0.5) if window_rec else (-1.0, 8.0)
            if not lo <= delta <= hi:
                warnings.append(f"recording start from rec_stop - duration is {delta:+.1f} s after rec_start (expected {lo:+g} to "
                                f"{hi:+g} s: {'MediaRecorder start fires after the first frame' if window_rec else 'Clipchamp starts a few seconds after « Share »'}): check the marks")
    elif "rec_start" in marks:
        t0 = marks["rec_start"]["t"]
        warnings.append("no rec_stop mark: recording start taken from rec_start (less precise)")
    else:
        raise SystemExit("mark rec_stop (or rec_start) first")
    ev_path = events_file(t, a.events)
    calls, msgs, prompts = scene_events(ev_path, since=t0 - 600)
    prompt = next((m for m in prompts if not m["from_agent"]), prompts[0] if prompts else None)
    lead, tail = float(t.get("lead", 0.4)), float(t.get("tail", 0.2))
    blocking = []
    used = set()
    anchors, cursor = [], t0 - 1
    for k, st in enumerate(t["steps"]):
        if st.get("mark"):
            m = marks.get(st["mark"])
            if not m:
                warnings.append(f"step {k} ({st.get('label')}): mark '{st['mark']}' missing")
                blocking.append(k)
                anchors.append(None)
                continue
            anchors.append({"t": m["t"], "what": "mark " + st["mark"]})
            cursor = max(cursor, m["t"])
            continue
        want = st.get("match") or {}
        if want.get("tool") == "@prompt":  # a prompt typed by a person (not a message from another session)
            pm = next((m for m in prompts if m["t"] > cursor and not m["from_agent"]), None)
            if not pm:
                warnings.append(f"step {k} ({st.get('label')}): no prompt typed in the scene after the previous step")
                blocking.append(k)
                anchors.append(None)
                continue
            anchors.append({"t": pm["t"], "what": "prompt " + json.dumps(pm["text"][:80], ensure_ascii=False)})
            cursor = pm["t"]
            continue
        hit = next((c for c in calls if c["t"] > cursor and id(c) not in used and c["tool"] == want.get("tool") and args_match(want.get("args"), c["args"])), None)
        if hit:
            used.add(id(hit))
        if hit and st.get("at") == "start":  # anchor on the start of the call (e.g. a long create_session), not its end
            hit = dict(hit, t=hit["t_start"])
        if not hit:
            warnings.append(f"step {k} ({st.get('label')}): no {want.get('tool')} {json.dumps(want.get('args', {}), ensure_ascii=False)} in the scene log")
            blocking.append(k)
            anchors.append(None)
            continue
        anchors.append({"t": hit["t"], "what": f"{hit['tool']} {json.dumps(hit['args'], ensure_ascii=False)[:120]}"})
        cursor = hit["t"]
    end_t = (marks.get("rec_stop") or {}).get("t", t0 + dur) - 0.8
    sync = None
    if a.sync != "off":
        rel = [an["t"] - t0 for k, an in enumerate(anchors) if an and t["steps"][k].get("match")]
        changes = scene_changes(src)
        delays = change_delays(changes, rel)
        good = sum(1 for d in delays if d is not None)
        sync = {"mode": a.sync, "changes": len(changes), "delays": delays, "followed_by_change": f"{good}/{len(rel)}", "offset_s": 0.0}
        if a.sync == "scene":
            o, info = sync_offset(changes, rel)
            if info and sum(1 for d in info["delays"] if d is not None) >= good:
                t0 -= o
                sync.update(offset_s=o, delays=info["delays"])
        if rel and good < (len(rel) + 1) // 2:
            warnings.append(f"only {good}/{len(rel)} anchors are followed by a picture change within 1.5 s: check the marks "
                            "(rec_stop = Date.now() just before « Stop and review »)")
    steps_out, by_scene = [], {}
    default_sid = t.get("storyboard") or "S1"
    found = [(k, an) for k, an in enumerate(anchors) if an]
    for j, (k, an) in enumerate(found):
        st = t["steps"][k]
        if st.get("scene") is None:  # boundary only (e.g. the return to the conversation): ends the previous step
            continue
        sid_k = st.get("storyboard") or default_sid
        nxt = found[j + 1][1]["t"] if j + 1 < len(found) else end_t
        a0 = max(0.0, an["t"] - t0 - float(st.get("lead", lead)))
        b0 = min(dur - 0.05, nxt - t0 - float(st.get("tail", tail)))
        mx = float(st.get("max", a.max_step) or 0)  # per-step override, e.g. a session followed until it opens its PR
        if mx and b0 - a0 > mx:
            b0 = a0 + mx
        spd = float(st.get("speed", 1.0))
        length = b0 - a0
        if length < MIN_STEP:
            warnings.append(f"step {k} ({st.get('label')}): only {length:.1f} s on screen before the next view (min {MIN_STEP:g} s): retake with a slower scene")
            blocking.append(k)
        steps_out.append({"step": k, "storyboard": sid_k, "scene": st["scene"], "label": st.get("label"), "anchor": an["what"],
                          "anchor_local": iso_local(an["t"]), "rec_from": round(a0, 2), "rec_to": round(b0, 2), "seconds": round(length, 2)})
        segs = by_scene.setdefault((sid_k, str(st["scene"])), [])
        if segs and abs(segs[-1][1] - a0) < 0.6 and length > 0 and segs[-1][2] == spd:
            segs[-1][1] = round(b0, 2)
        elif length > 0:
            segs.append([round(a0, 2), round(b0, 2), spd])
    others = [c for c in calls if c["t"] >= t0 and c["t"] <= t0 + dur and c["tool"] not in APP_TOOLS]
    if others:
        names = sorted({c["tool"] for c in others})
        warnings.append("other tool calls of the scene during the take (visible in its conversation): " + ", ".join(names))
    report = {"take": a.take, "lang": t.get("lang"), "observe": t.get("observe", "blind"), "events": ev_path,
              "recording": rec, "rec_t0_local": iso_local(t0), "sync": sync, "prompt": prompt and {"local": iso_local(prompt["t"]), "rec_s": round(prompt["t"] - t0, 2),
                                                                                   "text": prompt["text"][:400]},
              "messages": [{"rec_s": round(m["t"] - t0, 2), "text": m["text"][:300]} for m in msgs if t0 <= m["t"] <= t0 + dur],
              "steps": steps_out, "edits": {f"{s}:{sc}": v for (s, sc), v in by_scene.items()}, "warnings": warnings, "created": now_iso()}
    print(f"take {a.take} ({t.get('lang')}): recording {dur:.2f} s from {iso_local(t0)}; scene log {ev_path}")
    if sync:
        print(f"   picture changes ({sync['mode']}): {sync['changes']} detected; anchors followed by a change within 1.5 s: "
              f"{sync['followed_by_change']}, delays {sync['delays']}, offset applied {sync['offset_s']:+.1f} s")
    for s in steps_out:
        print(f"   {s['storyboard']} scene {s['scene']}  {s['rec_from']:7.2f} -> {s['rec_to']:7.2f} s ({s['seconds']:5.2f} s)  {s['label']}  [{s['anchor']}]")
    for w in warnings:
        print("   ! " + w)
    if a.dry_run:
        return 2 if blocking else 0
    clip = t.get("clip") or f"{a.take}.mp4"
    out = os.path.join(p.clips_dir, clip)
    os.makedirs(p.clips_dir, exist_ok=True)
    w, h = rec.get("width") or 1920, rec.get("height") or 1080
    max_w = int(t.get("max_width", 2560))
    if w > max_w:
        h, w = int(round(h * max_w / w)), max_w
    w, h = w // 2 * 2, h // 2 * 2
    vf = f"scale={w}:{h}:flags=lanczos:out_range=tv,fps={FPS},format=yuv420p"
    if t.get("crop"):
        x, y, cw, ch = [int(v) for v in str(t["crop"]).split(",")]
        vf = f"crop={cw}:{ch}:{x}:{y}," + vf.replace(f"scale={w}:{h}", f"scale={cw // 2 * 2}:{ch // 2 * 2}")
    tmp = out + ".part.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-i", src, "-vf", vf, "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                    "-pix_fmt", "yuv420p", "-color_range", "tv", "-r", str(FPS), "-movflags", "+faststart", tmp], check=True)
    os.replace(tmp, out)
    marker = out + ".blind.json"
    if t.get("observe", "blind") == "blind":
        save_json(marker, {"take": a.take, "observe": "blind", "created": now_iso(),
                           "rule": "Recording of an app that Computer Use refuses: the agent does not look at it (no sheet, frame, still or OCR)."})
    elif os.path.exists(marker):
        os.remove(marker)
    langs = t.get("langs") or [t.get("lang") or "fr"]
    ed_paths = []
    for sid in sorted({s for s, _ in by_scene}):
        for lang in langs:
            ed_path = p.path("edits", f"{sid}.{lang}.json")
            edits = load_json(ed_path, {}) if os.path.exists(ed_path) else {}
            for (s_id, scene), segs in by_scene.items():
                if s_id != sid:
                    continue
                labels = ", ".join(s["label"] or "" for s in steps_out if s["storyboard"] == sid and str(s["scene"]) == scene)
                e = {"segments": segs,
                     "_note": f"prise automatique {a.take} ({labels}), montée depuis {os.path.basename(os.path.dirname(ev_path))}/events.jsonl"}
                if t.get("observe", "blind") == "blind":
                    e["blind"] = True
                keep = {k: v for k, v in (edits.get(scene) or {}).items() if k in ("view", "highlights", "masks") and t.get("observe") == "open"}
                edits[scene] = dict(e, **keep)
            save_json(ed_path, edits)
            ed_paths.append(ed_path)
            sb_path = p.path("storyboards", lang, sid + ".json")
            if os.path.exists(sb_path):
                sb = load_json(sb_path)
                for (s_id, scene) in by_scene:
                    if s_id != sid:
                        continue
                    i = int(scene)
                    sc = sb["scenes"][i] if i < len(sb["scenes"]) else None
                    if not sc or sc.get("type") != "clip" or sc.get("clip") != clip:
                        warnings.append(f"storyboard {lang}/{sid} scene {scene} should be a clip scene with \"clip\": \"{clip}\"")
    report["clip"] = {"file": out, "frames": count_frames(out), "size": [w, h]}
    report["warnings"] = warnings
    save_json(p.path("takes", a.take + ".report.json"), report)
    t["cut"] = {"clip": clip, "edits": [os.path.relpath(x, p.root) for x in ed_paths], "at": now_iso(), "warnings": len(warnings)}
    save_json(take_path(p, a.take), t)
    print(f"clip {out} ({report['clip']['frames']} frames); edits {', '.join(ed_paths)}; report takes/{a.take}.report.json")
    return 2 if blocking else 0


def cmd_status(p, a):
    d = p.path("takes")
    if not os.path.isdir(d):
        print("no takes")
        return 0
    for f in sorted(os.listdir(d)):
        if not f.endswith(".json") or f.endswith(".report.json"):
            continue
        t = load_json(os.path.join(d, f))
        rec = t.get("recording") or {}
        print(f"{f[:-5]}: lang {t.get('lang')}  observe {t.get('observe', 'blind')}  marks {', '.join(t.get('marks', {}))}  "
              f"recording {rec.get('file', '-')} {rec.get('duration', '')}  cut {'yes' if t.get('cut') else 'no'}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["mark", "recwait", "stop", "collect", "cut", "status"])
    ap.add_argument("project")
    ap.add_argument("take", nargs="?")
    ap.add_argument("event", nargs="?")
    ap.add_argument("--t", type=float, help="epoch milliseconds (JavaScript Date.now())")
    ap.add_argument("--value")
    ap.add_argument("--file")
    ap.add_argument("--copy", action="store_true")
    ap.add_argument("--events", help="events.jsonl of the scene (default: stage session_id, or this session)")
    ap.add_argument("--max-step", type=float, default=14.0, help="longest kept span per step, seconds (0 = no limit)")
    ap.add_argument("--sync", choices=["check", "scene", "off"], default="check",
                    help="check (default): report whether each anchor is followed by a picture change (timing signal only); "
                         "scene: also shift the anchors by at most 1.5 s to fit a 0.5 s render delay; off")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--timeout", type=float, help="recwait (default 40 s) / stop (default 240 s)")
    a = ap.parse_args()
    p = Project(a.project)
    if a.cmd != "status" and not a.take:
        raise SystemExit("take name required")
    if a.cmd == "mark":
        if not a.event:
            raise SystemExit("event required: rec_start, stage, shown, back, rec_stop...")
        return cmd_mark(p, a)
    if a.timeout is None:
        a.timeout = 40.0 if a.cmd == "recwait" else 240.0
    return {"recwait": cmd_recwait, "stop": cmd_stop, "collect": cmd_collect, "cut": cmd_cut, "status": cmd_status}[a.cmd](p, a)


if __name__ == "__main__":
    sys.exit(main() or 0)
