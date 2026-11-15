"""Voiceover (neural TTS) + captions + final cut for the Axyl failure test -> axyl_zombie_test.mp4"""
import asyncio, difflib, json, pathlib, subprocess
import edge_tts

HERE = pathlib.Path(__file__).parent
VOICE, RATE = "en-US-AvaMultilingualNeural", "-4%"
LINES = [  # one line per recorded scene (frames_z/01_* .. 09_*)
    "Last week I crashed Rayls validators. This week I froze them instead. A frozen validator is still alive and holds its connections, but answers nothing. That is closer to a hung machine or a network split than a clean crash.",
    "I built mainnet version 1.4.2, the release Rayls mainnet ran until this week, with four validators on my laptop. Mainnet now reports 1.4.3, which only adds a dependency backport. Quorum is three.",
    "First, I freeze one validator. Its tile stops responding. Payments through a healthy validator still settle in about a second, just like with a crash.",
    "Now the dangerous part. I send a payment straight to the frozen validator. There is no error, only a timeout after five seconds, so the wallet can't tell whether it went through. I bring the validator back. Ninety seconds later there is still no receipt, and the account nonce never moved. The payment was simply lost. It happened in five of five trials on the main branch, and again in this run on the mainnet release.",
    "Freeze two, and quorum is gone. The chain stops, the same as when they crashed. A payment through a healthy node waits, and settles once both are back, 56 seconds after it was sent.",
    "Longer freezes are where the builds differ. On the main branch, a validator frozen for ten minutes never caught up. Twenty six minutes later it was more than three thousand blocks behind, although every block it had matched the network. On the mainnet release, a smaller backlog caught up in thirty seconds.",
    "Side by side, for the chain a frozen validator behaves like a crashed one. For a wallet talking to it, it is worse.",
    "As before, one script recomputes every number from the raw data, and another checks that tampered data is rejected.",
    "So a frozen validator is worse than a dead one. Wallets should use short timeouts, retry through another node, and check the nonce before showing a payment as sent. The limits: one laptop, small samples, no mainnet payments. A restart related issue I found is reported privately to Rayls.",
]
LEAD, TAIL, MAX_SPEED, MIN_SPEED = 0.3, 0.7, 2.0, 0.6
ff = lambda *a: subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *a], cwd=HERE, check=True)
dur = lambda f: float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)], cwd=HERE))


async def _tts_once(text):
    words, audio = [], bytearray()
    async for c in edge_tts.Communicate(text, VOICE, rate=RATE, boundary="WordBoundary").stream():
        if c["type"] == "audio":
            audio += c["data"]
        elif c["type"] == "WordBoundary":
            words.append({"w": c["text"], "s": c["offset"] / 1e7, "e": (c["offset"] + c["duration"]) / 1e7})
    return words, audio


async def tts(i, text):
    for attempt in range(4):  # the TTS websocket sometimes stalls; time out and retry
        try:
            words, audio = await asyncio.wait_for(_tts_once(text), timeout=60)
            break
        except Exception as e:
            print(f"  tts retry {attempt + 1}: {type(e).__name__}")
    else:
        raise RuntimeError(f"TTS failed for line {i}")
    (HERE / "vo_z" / f"{i:02}.mp3").write_bytes(audio)
    return words


def align(text, bounds):
    """Time each script token by its first letter, matching letter streams (TTS splits/expands tokens)."""
    norm = lambda x: "".join(ch for ch in x.lower() if ch.isalnum())
    bchars = [i for i, b in enumerate(bounds) for _ in norm(b["w"])]
    toks = text.split()
    starts = [sum(len(norm(x)) for x in toks[:i]) for i in range(len(toks))]
    tmap = {}
    for a, b, n in difflib.SequenceMatcher(None, "".join(map(norm, toks)), "".join(norm(b["w"]) for b in bounds), autojunk=False).get_matching_blocks():
        tmap.update({a + j: bchars[b + j] for j in range(n)})
    out = []
    for tok, p in zip(toks, starts):
        hit = next((tmap[q] for q in range(p, p + max(len(norm(tok)), 1)) if q in tmap), None)
        if hit is None and out:
            out[-1]["w"] += " " + tok
            continue
        out.append({"w": tok, "s": bounds[hit or 0]["s"], "e": bounds[hit or 0]["e"]})
    return out


(HERE / "vo_z").mkdir(exist_ok=True); (HERE / "clips_z").mkdir(exist_ok=True); (HERE / "seg_z").mkdir(exist_ok=True)
scenes = sorted(p for p in (HERE / "frames_z").iterdir() if p.is_dir())
assert len(scenes) == len(LINES), (len(scenes), len(LINES))
t, cues, segs = 0.0, [], []
for i, (d, text) in enumerate(zip(scenes, LINES), 1):
    words = align(text, asyncio.run(tts(i, text)))
    ff("-f", "concat", "-safe", "0", "-i", str(d / "list.txt"), "-vf",
       "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=#101418,fps=30,format=yuv420p",
       "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", f"clips_z/{d.name}.mp4")
    vo, c = dur(HERE / "vo_z" / f"{i:02}.mp3"), dur(HERE / "clips_z" / f"{d.name}.mp4")
    seg_d = max(vo + LEAD + TAIL, c / MAX_SPEED)
    speed = max(c / seg_d, MIN_SPEED)  # short clips play slower so the screen stays in step with the voice
    ff("-i", f"clips_z/{d.name}.mp4", "-i", f"vo_z/{i:02}.mp3", "-filter_complex",
       f"[0:v]setpts=PTS/{speed:.4f},tpad=stop_mode=clone:stop_duration={seg_d:.3f},trim=duration={seg_d:.3f},fps=30[v];"
       f"[1:a]adelay={int(LEAD * 1000)}:all=1,apad,atrim=duration={seg_d:.3f},aresample=48000[a]",
       "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "20", "-preset", "veryfast", "-pix_fmt", "yuv420p",
       "-c:a", "aac", "-b:a", "160k", f"seg_z/{i:02}.mp4")
    segs.append(f"{i:02}.mp4")
    chunk = []
    for j, w in enumerate(words):  # short caption chunks, broken at punctuation
        chunk.append(w)
        ends = lambda x: x["w"][-1:] in ".?:,"
        soon = any(ends(x) for x in words[j + 1:j + 3])
        if ends(w) and len(chunk) >= 2 or len(chunk) >= 6 and not soon or len(chunk) >= 8 or j == len(words) - 1:
            s = t + LEAD + chunk[0]["s"]
            e = t + LEAD + (words[j + 1]["s"] if j + 1 < len(words) else chunk[-1]["e"] + 0.4)
            cues.append((s, e, " ".join(x["w"] for x in chunk)))
            chunk = []
    print(f"scene {i}: clip {c:.1f}s vo {vo:.1f}s -> {seg_d:.1f}s at {speed:.2f}x")
    t += seg_d

stamp = lambda x: f"{int(x // 3600):02}:{int(x % 3600 // 60):02}:{int(x % 60):02},{int(x * 1000 % 1000):03}"
(HERE / "captions_z.srt").write_text("\n".join(f"{k}\n{stamp(s)} --> {stamp(e)}\n{c}\n" for k, (s, e, c) in enumerate(cues, 1)), encoding="utf-8")
(HERE / "seg_z" / "list.txt").write_text("".join(f"file '{s}'\n" for s in segs))
ff("-f", "concat", "-safe", "0", "-i", "seg_z/list.txt", "-c", "copy", "raw_z.mp4")
style = "FontName=Arial,Bold=1,FontSize=15,PrimaryColour=&H00FFFFFF,OutlineColour=&H00202020,BorderStyle=1,Outline=2.2,Shadow=1,MarginV=46"
ff("-i", "raw_z.mp4", "-vf", f"subtitles=captions_z.srt:force_style='{style}'", "-map_metadata", "-1",
   "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-c:a", "copy", "-movflags", "+faststart", "axyl_zombie_test.mp4")
print(f"total {t:.1f}s -> axyl_zombie_test.mp4")
