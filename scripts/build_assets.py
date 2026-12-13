#!/usr/bin/env python3
"""
Builds the static sheets of the profile README into assets/.

The profile is a terminal session on Master T's machine: every sheet is a real
command whose output is real data. No backgrounds, no window chrome: text sits
on GitHub's own page and the palette follows the page theme. Commands type out
when the image loads; with reduced motion everything is simply shown.

Fonts, both SIL OFL 1.1, subset per sheet and embedded as WOFF:
  Cascadia Mono (Microsoft) and IBM Plex Sans Thai (IBM, for Thai text).
AI logos: lobe-icons (MIT), vendored in scripts/vendor/lobe.

    python scripts/build_assets.py        # needs fonttools
Set EXPO_FONTS / MONO_FONT if the font files live somewhere else.
"""
import base64
import io
import json
import os
import re
import sys

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from sheet import Svg, prompt  # noqa: E402

ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "assets")
LOBE = os.path.join(HERE, "vendor", "lobe")
EXPO = os.environ.get("EXPO_FONTS", "C:/Users/OS/Downloads/devport/yantra/node_modules/@expo-google-fonts")
MONO = os.environ.get("MONO_FONT", "C:/Windows/Fonts/CascadiaMono.ttf")
SRC = {"m": (MONO, 400), "mb": (MONO, 700),
       "p4": (f"{EXPO}/ibm-plex-sans-thai/400Regular/IBMPlexSansThai_400Regular.ttf", None)}

W, X, S, LH = 1000, 24, 19, 30  # sheet width, left margin, body size, line height

# ---------------------------------------------------------------- fonts

FONTS = {}
for _k, (_p, _wght) in SRC.items():
    _f = TTFont(_p)
    if "fvar" in _f:  # Cascadia ships as a variable font: pin the weight
        _f = instancer.instantiateVariableFont(_f, {"wght": _wght})
    _b = io.BytesIO()
    _f.save(_b)
    _f = TTFont(io.BytesIO(_b.getvalue()))
    FONTS[_k] = {"data": _b.getvalue(), "cmap": _f.getBestCmap(), "hmtx": _f["hmtx"].metrics,
                 "upm": _f["head"].unitsPerEm}
ADV = FONTS["m"]["hmtx"][FONTS["m"]["cmap"][ord("M")]][0] / FONTS["m"]["upm"]  # mono advance, em


def width(k, s, size):
    F, w = FONTS[k], 0
    for ch in s:
        g = F["cmap"].get(ord(ch))
        w += F["hmtx"][g][0] if g in F["hmtx"] else F["upm"] * 0.55
    return w / F["upm"] * size


def woff(k, chars):
    f = TTFont(io.BytesIO(FONTS[k]["data"]))
    o = subset.Options()
    o.layout_features = ["*"]  # keep Thai mark positioning
    o.hinting = False
    o.notdef_outline = True
    o.drop_tables += ["meta"]
    sub = subset.Subsetter(o)
    sub.populate(text=chars)
    sub.subset(f)
    f.flavor = "woff"
    b = io.BytesIO()
    f.save(b)
    return b.getvalue()


def faces(used):
    css = ""
    for k in sorted(used):
        data = base64.b64encode(woff(k, "".join(sorted(used[k])) + " ")).decode()
        css += f'@font-face{{font-family:{k};src:url(data:font/woff;base64,{data}) format("woff")}}'
    return css


def new(h, label):
    return Svg(W, h, label, faces, ADV)


def save(name, s):
    path = os.path.join(OUT, name)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(s.render())
    print(f"{name:24} {os.path.getsize(path) / 1024:6.1f} KB")


def cols(size=S):
    return int((W - 2 * X) / (ADV * size))


def wrap(text, n):
    lines, cur = [], ""
    for word in text.split(" "):
        t = f"{cur} {word}" if cur else word
        if cur and len(t) > n:
            lines.append(cur)
            cur = word
        else:
            cur = t
    return lines + [cur] if cur else lines


def thai(s, col, size=S):
    return (s, col, "p4", width("p4", s, size))


def tag(s, x, y, label, colour, delay):
    """An inverse block label, the way test runners print PASS."""
    cw = ADV * S
    s.add(f'<g class="ap" style="animation-delay:{delay:.2f}s">'
          f'<rect x="{x:.1f}" y="{y - S * 0.82:.1f}" width="{len(label) * cw:.1f}" height="{S * 1.12:.1f}" class="{colour}"/>')
    s.use("mb", label)
    s.add(f'<text x="{x:.1f}" y="{y:.1f}" class="mb on" font-size="{S}">{label}</text></g>')
    return x + (len(label) + 1) * cw


# ---------------------------------------------------------------- hero

# 5x7 pixel letters for the whoami banner
GLYPHS = {
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    " ": ["000"] * 7,
}

LATELY = [
    ("├ ", "676M-param language model, pretrained from scratch (Thai · English · code)"),
    ("├ ", "flight software for a one-wheel CubeSat · 3rd at the national final"),
    ("└ ", "route planner for concrete trucks · won the high-school division"),
]
# (seconds after the log starts, target, state): settle times 6.3 / 2.0 / 2.7 s are the board's;
# the 2 s holds between targets are the replay's.
LOG = [(0.0, "+30°", "slewing"), (6.3, "+30°", "HELD"), (8.3, "-30°", "slewing"), (10.3, "-30°", "HELD"),
       (12.3, "  0°", "slewing"), (15.0, "  0°", "HELD")]
HERO_ALT = ("Terminal session. echo $GREETING: sawasdee krub. whoami: MASTER T, builder in Thailand, UTC+07:00. "
            "I build things that think, move and render. Lately: " + "; ".join(t for _, t in LATELY) +
            ". jobs: Kibo-RPC 7th (JAXA) running, SIIT Hackathon 2026 done: finalist, full marks on the live camera test. "
            "tail -f of the SunSeek turntable run: +30, -30 and 0 degrees, each held within 1 degree, "
            "settling in 6.3, 2.0 and 2.7 seconds.")


def banner(s, y, start):
    text = "MASTER T"
    grid = [""] * 7
    for i, ch in enumerate(text):
        for r in range(7):
            grid[r] += GLYPHS[ch][r] + ("0" if i < len(text) - 1 else "")
    n = len(grid[0])
    px = (W - 2 * X) / (n + 0.4)  # leave room for the shadow
    sh = px * 0.32
    for c in range(n):
        cells = [r for r in range(7) if grid[r][c] == "1"]
        if not cells:
            continue
        x = X + c * px
        shadow = "".join(f'<rect x="{x + sh:.1f}" y="{y + r * px + sh:.1f}" width="{px - 1.5:.1f}" '
                         f'height="{px - 1.5:.1f}" class="sh"/>' for r in cells)
        ink = "".join(f'<rect x="{x:.1f}" y="{y + r * px:.1f}" width="{px - 1.5:.1f}" height="{px - 1.5:.1f}" '
                      f'class="g"/>' for r in cells)
        s.add(f'<g class="ap" style="animation-delay:{start + c * 0.018:.2f}s">{shadow}{ink}</g>')
    return y + 7 * px + sh, start + n * 0.018


def hero():
    s = new(980, HERO_ALT)
    t, y = 0.3, 34
    t, _ = prompt(s, X, y, "echo $GREETING", S, t)
    y += LH + 4
    s.run(X, y, [thai("สวัสดีครับ", "g", 24)], 24, delay=t + 0.1)
    t += 0.5
    y += LH + 8
    t, _ = prompt(s, X, y, "whoami", S, t)
    y, t = banner(s, y + 24, t + 0.15)
    y += 46
    s.run(X, y, [("builder", "fg", "m"), ("  ·  ", "dim", "m"), ("thailand", "fg", "m"), ("  ·  ", "dim", "m"),
                 ("utc+07:00", "c", "m")], S, delay=t)
    y += 50
    s.run(X, y, [("I build things that think, move and ", "fg", "mb"), ("render.", "g", "mb")], 28, delay=t + 0.15)
    y += 46
    s.run(X, y, [("lately:", "dim", "m")], S, delay=t + 0.3)
    for i, (branch, line) in enumerate(LATELY):
        y += LH
        s.run(X, y, [("  " + branch, "dim", "m"), (line, "fg", "m")], S, delay=t + 0.4 + i * 0.12)
    t += 1.0
    y += LH + 22
    t, _ = prompt(s, X, y, "jobs", S, t)
    y += LH
    s.run(X, y, [("[1]+  ", "dim", "m"), ("Running ", "g", "mb"), ("  kibo-rpc-7th          ", "fg", "m"),
                 ("# JAXA, in progress", "dim", "m")], S, delay=t + 0.1)
    y += LH
    s.run(X, y, [("[2]-  ", "dim", "m"), ("Done    ", "a", "mb"), ("  siit-hackathon-2026   ", "fg", "m"),
                 ("# finalist · live camera test 40/40", "dim", "m")], S, delay=t + 0.2)
    t += 0.6
    y += LH + 22
    t, _ = prompt(s, X, y, "tail -f sunseek/board-run.log", S, t)
    y += LH
    s.run(X, y, [("# replay of the 8 Oct 2026 turntable run · settle times are the real ones", "dim", "m")],
          S, delay=t + 0.1)
    t0 = t + 0.6
    for sec, target, state in LOG:
        y += LH
        held = state == "HELD"
        s.run(X, y, [(f"[{sec:4.1f}s] ", "dim", "m"), ("target ", "dim", "m"), (target, "c", "m"),
                     ("  " + state.ljust(8), "g" if held else "a", "mb" if held else "m"),
                     ("  |err| < 1°" if held else "", "dim", "m")], S, delay=t0 + sec)
    s.cursor(X, y + LH, S, t0 + LOG[-1][0] + 0.3)
    s.h = y + LH + 14
    save("hero.svg", s)


# ---------------------------------------------------------------- stack

STACK = [
    ("languages", "ภาษา", ["Python", "TypeScript", "JavaScript", "C++", "C", "Rust", "Java", "Kotlin", "C#",
                           "Luau", "PHP", "SQL", "Bash", "PowerShell", "HTML/CSS"]),
    ("web_and_motion", "เว็บและโมชัน", ["React", "Next.js", "Astro", "Vite", "Tailwind", "Bootstrap", "Three.js", "GSAP",
                                       "Framer Motion", "Lenis", "Remotion", "Expo / React Native"]),
    ("backend_and_data", "หลังบ้านและข้อมูล", ["Node.js", "Express", "FastAPI", "Django", "Supabase",
                                               "PostgreSQL", "SQLite", "Redis", "BullMQ", "Firebase", "Stripe", "Zod"]),
    ("ai_and_ml", "ปัญญาประดิษฐ์", ["PyTorch", "Transformers", "Tokenizers", "CUDA", "Triton",
                                   "ONNX", "OpenCV", "YOLO", "MediaPipe", "scikit-learn", "NumPy", "pandas", "Ollama"]),
    ("ai_platforms", "แพลตฟอร์ม AI", ["Hugging Face", "Kaggle", "Google Colab", "LM Studio", "arXiv", "Roboflow"]),
    ("robots_and_hardware", "หุ่นยนต์และฮาร์ดแวร์", ["ESP32-S3", "ESP32-CAM", "Arduino", "ROS", "BLE",
                                                     "reaction-wheel attitude control", "Int-Ball2 (Kibo-RPC)"]),
    ("3d_games_video", "สามมิติ เกม วิดีโอ", ["Blender", "Unity", "Unreal Engine", "Roblox Studio", "SketchUp",
                                             "OpenGL", "FFmpeg"]),
    ("ship_and_test", "ส่งงานและทดสอบ", ["Docker", "GitHub Actions", "Vercel", "Cloudflare", "AWS",
                                         "Google Cloud", "Playwright", "Vitest", "Jest", "Puppeteer"]),
    ("os", "ระบบปฏิบัติการ", ["Windows", "Linux", "Ubuntu", "WSL", "Arch Linux", "Debian", "Kali Linux",
                               "Parrot OS", "Raspberry Pi OS"]),
    ("tools", "เครื่องมือ", ["VS Code", "Visual Studio", "PyCharm", "Android Studio", "Git", "GitHub", "Gmail",
                             "Canva"]),
    ("security", "ความปลอดภัย", ["CTF: web, crypto, forensics, rev/pwn", "Argon2id", "TOTP MFA", "CSRF",
                                 "rate limiting", "Row Level Security"]),
]
AI = [("claude-color", "claude"), ("openai", "chatgpt"), ("gemini-color", "gemini"), ("qwen-color", "qwen"),
      ("deepseek-color", "deepseek"), ("kimi-color", "kimi"), ("zai", "glm"), ("grok", "grok"),
      ("codex-color", "codex"), ("antigravity-color", "antigravity"), ("manus", "manus"),
      ("perplexity-color", "perplexity"), ("meta-color", "llama"), ("mistral-color", "mistral"),
      ("gemma-color", "gemma"), ("huggingface-color", "smollm"), ("ollama", "ollama"), ("groq", "groq"),
      (None, "ornith-1.5")]  # no public logo: eza's default file glyph
PER_ROW = 5


def logo(name, x, y, size):
    if name is None:  # generic file glyph, 24 grid, 1.6 stroke
        return (f'<svg x="{x:.1f}" y="{y:.1f}" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
                f'stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" class="logo">'
                '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4"/></svg>')
    src = open(os.path.join(LOBE, name + ".svg"), encoding="utf-8").read()
    root = re.search(r"<svg([^>]*)>", src).group(1)
    inner = re.sub(r"^.*?<svg[^>]*>|</svg>\s*$", "", src, flags=re.S)
    inner = re.sub(r"<title>.*?</title>", "", inner, flags=re.S)
    inner = re.sub(r'fill="(#000|#000000|black)"', 'fill="currentColor"', inner)
    rule = "evenodd" if 'fill-rule="evenodd"' in root else "nonzero"
    return (f'<svg x="{x:.1f}" y="{y:.1f}" width="{size}" height="{size}" viewBox="0 0 24 24" '
            f'fill="currentColor" fill-rule="{rule}" class="logo">{inner}</svg>')


def stack():
    n = sum(len(i) for _, _, i in STACK)
    alt = ("cat ~/.stack.toml. " + " ".join(f"{k.replace('_', ' ')}: {', '.join(i)}." for k, _, i in STACK) +
           " eza --icons ~/.copilots: " + ", ".join(nm for _, nm in AI) + ".")
    s = new(1400, alt)
    s.css.append(".logo{color:var(--fg)}")
    t, y = 0.2, 34
    t, _ = prompt(s, X, y, "cat ~/.stack.toml", S, t)
    y += LH
    s.run(X, y, [(f"# {n} tools, grouped by what they are for", "dim", "m")], S, delay=t + 0.05)
    for i, (key, th, items) in enumerate(STACK):
        d = t + 0.1 + i * 0.07
        y += LH + 14
        s.run(X, y, [(f"[{key}]", "a", "mb"), ("  # ", "dim", "m"), thai(th, "dim")], S, delay=d)
        for line in wrap("  ".join(x.replace(" ", "\u00a0") for x in items), cols() - 2):
            y += LH
            s.run(X, y, [("  " + line.replace("\u00a0", " "), "fg", "m")], S, delay=d)
    y += LH + 30
    t, _ = prompt(s, X, y, "eza --icons ~/.copilots", S, t + 0.9)
    step = (W - 2 * X) / PER_ROW  # eza lays names out in columns
    for i, (file, nm) in enumerate(AI):
        x, yy = X + (i % PER_ROW) * step, y + LH + 8 + (i // PER_ROW) * (LH + 6)
        s.add(f'<g class="ap" style="animation-delay:{t + 0.1 + i * 0.06:.2f}s">{logo(file, x, yy - 17, 22)}</g>')
        s.run(x + 32, yy, [(nm, "fg", "m")], S, delay=t + 0.1 + i * 0.06)
    y += -(-len(AI) // PER_ROW) * (LH + 6) + LH
    s.cursor(X, y, S, t + 0.8)
    s.h = y + 14
    save("stack.svg", s)


# ---------------------------------------------------------------- builds

BUILDS = [
    dict(file="build-sunseek.svg", name="sunseek-cubesat", note="TYSC 2026 · 3rd of ~90 at the national final",
         desc="firmware, simulator and ground station for a one-wheel CubeSat",
         lines=[("PASS", "g", "pointing held within 1° on the real board"),
                ("PASS", "g", "237 host tests · 308 web tests"),
                ("PASS", "g", "~360,000 randomized missions in the simulator")],
         repo="NasaNaPakSoi-TYSC", tags="ESP32-S3 · C++ · BLE · JavaScript"),
    dict(file="build-qode.svg", name="project-qode", note="research · ~500M-param code models",
         desc="recurrent-depth code language models, judged by running the code they write",
         lines=[("INFO", "c", "week-0 recipe: d1024 / L28 at 4,096 context"),
                ("INFO", "c", "~7,069 tokens/s in ~5.88 GiB of VRAM")],
         repo="Project-Qode", tags="PyTorch · Triton · Tokenizers"),
    dict(file="build-uiux.svg", name="ui-ux-award", note="agent skill",
         desc="teaches an AI agent to build award-level sites in plain HTML, CSS and JS",
         lines=[("INFO", "c", "11 art directions, distilled from 51 sites I built"),
                ("PASS", "g", "ends with a remove-only pass that strips AI habits")],
         repo="ui-ux-award", tags="Claude Code skill · HTML/CSS/JS · Playwright"),
    dict(file="build-secureauth.svg", name="secureauth", note="Node.js · 15 security features",
         desc="login system: Argon2id, TOTP 2FA with backup codes, CSRF, refresh-token rotation",
         lines=[("PASS", "g", "account lockout after 5 failed logins"),
                ("PASS", "g", "last 5 passwords can't be reused"),
                ("INFO", "c", "audit log on BullMQ + Redis")],
         repo="SecureAuth", tags="Express · SQLite · Redis · JWT"),
]


def builds_head():
    alt = "ls ~/builds: " + ", ".join(b["name"] for b in BUILDS) + ". Click a build to open its repo."
    s = new(130, alt)
    t, y = 0.2, 34
    t, _ = prompt(s, X, y, "ls ~/builds", S, t)
    y += LH
    x = X
    for b in BUILDS:
        x = s.run(x, y, [(b["name"] + "/", "g", "mb"), ("   ", "dim", "m")], S, delay=t + 0.1)
    y += LH
    s.run(X, y, [("# click a build below to open its repo", "dim", "m")], S, delay=t + 0.2)
    s.h = y + 20
    save("builds.svg", s)


def build(b):
    alt = (f"{b['name']}: {b['desc']}. {b['note']}. " + ". ".join(f"{k}: {v}" for k, _, v in b["lines"]) +
           f". Built with {b['tags']}. Repo: github.com/MASTER-TANKHUN/{b['repo']}.")
    s = new(400, alt)
    t, y = 0.2, 36
    end = s.run(X, y, [(b["name"], "g", "mb")], 26)
    s.run(end + 18, y, [(b["note"], "a", "m")], S)
    y += LH + 4
    s.run(X, y, [(b["desc"], "fg", "m")], S)
    for i, (k, col, v) in enumerate(b["lines"]):
        y += LH
        x = tag(s, X, y, f" {k} ", col, t + 0.3 + i * 0.35)
        s.run(x, y, [(v, "fg", "m")], S, delay=t + 0.3 + i * 0.35)
    y += LH
    s.run(X, y, [("→ ", "g", "m"), (f"github.com/MASTER-TANKHUN/{b['repo']}", "c", "m"),
                 ("   " + b["tags"], "dim", "m")], S)
    s.h = y + 22
    save(b["file"], s)


# ---------------------------------------------------------------- record

RECORD = [
    ("live", "running", "Kibo-RPC 7th", "Kibo Robot Programming Challenge · JAXA", "2026"),
    ("S", "winner", "AI Hackathon Route Optimization 2026",
     "“AI for Green Logistics”, high-school division · Bangkok University Engineering × SCG CPAC · "
     "our CVRP solver matched the best-known result on 3 of 3 online instances", "2026"),
    ("S", "2nd runner-up", "Thailand Young Satellite Challenge 2026",
     "national final, 3rd of ~90 teams from 5 regions · SunSeek firmware, simulator, ground station · "
     "team นาซ่าหน้าปากซอย", "2026"),
    ("S", "high distinction", "NCSS Challenge 2024, Advanced",
     "international Python contest · Grok Academy with the University of Sydney", "2024"),
    ("A", "finalist · 40/40", "SIIT Hackathon 2026",
     "SIITec × KMITL · PCB inspection with OWLv2 + OpenCV only · round 1: #1 on the hidden test of 213 teams · "
     "finals: full marks on the live camera test · factory-style AOI with golden boards and a lean set of tricks "
     "(paper-border white balance, per-region colour-cast fix): reliable, but not novel enough for the top 3 · "
     "team อะไรนะ", "2026"),
    ("A", "gold ×2", "73rd Student Arts and Crafts Festival",
     "intermediate robot, grades 10–12, regional round: gold · web applications, grades 10–12: gold, "
     "2nd runner-up", "2025"),
    ("A", "silver, #8/515", "CHANGE Innovation Awards 2026",
     "qualifying round · “ยาตีกัน?”, a drug-interaction check from a photo of the label, later rebuilt "
     "as the app กินยายัง", "2026"),
    ("A", "medal", "Thailand Cyber Top Talent 2026 (CTF)",
     "NCSA × Huawei · named on the medal list · team p0t4et0es · web, crypto, forensics, rev/pwn", "2026"),
    ("A", "top 10 of 60+", "AWS PartyRock challenge",
     "TURAC: Thammasat × AWS × Burapha University · team CryptoIntelligence Hub · honorable mention", "2025"),
    ("A", "finalist", "MUICT-AST Roblox competition",
     "Thailand Simulation Gen Z on Roblox · Mahidol ICT · built งานวัด Simulator, a Thai temple-fair game, "
     "and presented it at the final · honorable mention", "2026"),
]
THAI = re.compile(r"[\u0E00-\u0E7F]+")


def mixed(text, col):
    """Split a line into mono runs and Thai runs (Thai falls back to Plex, like a real terminal)."""
    parts, i = [], 0
    for m in THAI.finditer(text):
        if m.start() > i:
            parts.append((text[i:m.start()], col, "m"))
        parts.append(thai(m.group(), col))
        i = m.end()
    if i < len(text):
        parts.append((text[i:], col, "m"))
    return parts


def record():
    alt = "cat ~/record.log, announced results only. " + " ".join(
        f"{'Live' if k == 'live' else k + '-tier'}: {e}, {r}. {d} ({y})." for k, r, e, d, y in RECORD)
    s = new(1600, alt)
    cw = ADV * S
    c_res, c_evt, c_year = 6, 24, cols() - 4
    t, y = 0.2, 34
    t, _ = prompt(s, X, y, "cat ~/record.log", S, t)
    y += LH + 6
    s.run(X, y, [("TIER".ljust(c_res) + "RESULT".ljust(c_evt - c_res) + "EVENT", "dim", "m")], S, delay=t + 0.05)
    s.run(X + c_year * cw, y, [("YEAR", "dim", "m")], S, delay=t + 0.05)
    for i, (kind, result, event, detail, year) in enumerate(RECORD):
        d = t + 0.15 + i * 0.09
        y += LH + 12
        if kind == "live":
            s.add(f'<g class="ap" style="animation-delay:{d:.2f}s"><rect x="{X + 2}" y="{y - 13}" width="10" '
                  f'height="10" class="r cur"/></g>')
            s.run(X + 1.2 * cw, y, [("live", "r", "mb")], S, delay=d)
        else:
            tag(s, X, y, f" {kind} ", "g" if kind == "S" else "a", d)
        s.run(X + c_res * cw, y, [(result, "g" if kind == "S" else "fg", "mb")], S, delay=d)
        s.run(X + c_evt * cw, y, [(event, "fg", "mb")], S, delay=d)
        s.run(X + c_year * cw, y, [(year, "dim", "m")], S, delay=d)
        for j, line in enumerate(wrap(detail, c_year - c_evt - 3)):
            y += LH - 4
            s.run(X + c_evt * cw, y, [("└ " if j == 0 else "  ", "dim", "m")] + mixed(line, "dim"), S, delay=d)
    y += LH + 16
    s.run(X, y, [("# S/A = my own tiers: level × field × placing × relevance · announced results only",
                  "dim", "m")], S, delay=t + 1.2)
    s.cursor(X, y + LH, S, t + 1.3)
    s.h = y + LH + 14
    save("record.svg", s)


# ---------------------------------------------------------------- footer

def footer():
    s = new(170, "exit. logout. Thanks for reading. Connection to github.com closed.")
    t, y = 0.2, 34
    t, _ = prompt(s, X, y, "exit", S, t)
    y += LH
    s.run(X, y, [("logout", "dim", "m")], S, delay=t + 0.1)
    y += LH
    s.run(X, y, [("thanks for reading", "fg", "mb"), ("  ·  ", "dim", "m"), thai("ขอบคุณที่แวะมาอ่าน", "fg")],
          S, delay=t + 0.3)
    y += LH
    s.run(X, y, [("Connection to github.com closed.", "dim", "m")], S, delay=t + 0.6)
    s.h = y + 22
    save("footer.svg", s)


# ---------------------------------------------------------------- telemetry fonts

def telemetry_fonts():
    """Subsets the telemetry workflow embeds; it has no fonttools."""
    d = os.path.join(OUT, "fonts")
    os.makedirs(d, exist_ok=True)
    for old in os.listdir(d):
        os.remove(os.path.join(d, old))
    chars = "".join(chr(c) for c in range(32, 127)) + "·–—−°×~…█░├└→"
    for k in ("m", "mb"):
        with open(os.path.join(d, f"{k}.woff"), "wb") as fh:
            fh.write(woff(k, chars))
    with open(os.path.join(d, "grid.json"), "w", encoding="utf-8") as fh:
        json.dump({"adv": ADV}, fh)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for old in os.listdir(OUT):
        if old.endswith(".svg") and old != "telemetry.svg":
            os.remove(os.path.join(OUT, old))
    hero()
    stack()
    builds_head()
    for b in BUILDS:
        build(b)
    record()
    footer()
    telemetry_fonts()
