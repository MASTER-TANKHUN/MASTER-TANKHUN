"""Shared drawing helpers for the profile's terminal sheets. Standard library
only, so the telemetry workflow can import it without installing anything.

The sheets have no background: text sits on GitHub's own page and the palette
follows prefers-color-scheme, which in Chromium tracks GitHub's theme."""
import html

PALETTE = (
    ":root{--fg:#1B2A1E;--dim:#5D6B5E;--g:#0B7A3B;--a:#9A5B00;--r:#C0352B;--c:#0B6FA8;--sh:#C9D6CB;--on:#FFFFFF}"
    "@media (prefers-color-scheme:dark){:root{--fg:#D7E2D3;--dim:#8A978A;--g:#4AF08A;--a:#FFB547;"
    "--r:#FF6B6B;--c:#6CD4FF;--sh:#1F3A2A;--on:#0D1117}}"
)

BASE = (
    "text{font-weight:400;font-style:normal;white-space:pre}"
    ".fg{fill:var(--fg)}.dim{fill:var(--dim)}.g{fill:var(--g)}.a{fill:var(--a)}.r{fill:var(--r)}"
    ".c{fill:var(--c)}.sh{fill:var(--sh)}.on{fill:var(--on)}"
    ".m{font-family:m,Consolas,monospace}.mb{font-family:mb,Consolas,monospace}"
    ".p4{font-family:p4,'Segoe UI',sans-serif}"
    # appear at a delay, type a line, blink the cursor; content is visible when motion is off
    "@keyframes ap{from{opacity:0}to{opacity:1}}.ap{animation:ap .01s linear both}"
    "@keyframes ty{from{transform:scaleX(0)}to{transform:scaleX(1)}}"
    "@keyframes bl{50%{opacity:0}}.cur{animation:bl 1.06s steps(1) infinite}"
    "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
)


def esc(s):
    return html.escape(s, quote=True)


class Svg:
    """A transparent sheet. Collects text per font so each sheet embeds only the
    glyphs it uses."""

    def __init__(self, w, h, label, faces, adv):
        # adv: mono advance width in em, so the grid holds at any size
        self.w, self.h, self.label, self.faces, self.adv = w, h, label, faces, adv
        self.body, self.css, self.used, self.clips = [], [], {}, 0

    def add(self, s):
        self.body.append(s)

    def use(self, k, s):
        self.used.setdefault(k, set()).update(s)

    def run(self, x, y, parts, size, delay=None):
        """One line made of (text, colour, font) parts, laid out on the mono grid
        (Thai parts are measured by the caller and passed as (text, colour, font, width))."""
        out, cx = [], x
        for p in parts:
            s, col, k = p[0], p[1], p[2]
            self.use(k, s)
            out.append(f'<text x="{cx:.1f}" y="{y:.1f}" class="{k} {col}" font-size="{size:g}">{esc(s)}</text>')
            cx += p[3] if len(p) > 3 else len(s) * self.adv * size
        g = "".join(out)
        if delay is not None:
            g = f'<g class="ap" style="animation-delay:{delay:.2f}s">{g}</g>'
        self.add(g)
        return cx

    def typed(self, x, y, parts, size, start, cps=38):
        """A command line that types itself out (clip grows in character steps)."""
        n = sum(len(p[0]) for p in parts)
        w = n * self.adv * size + 2
        self.clips += 1
        cid = f"t{self.clips}"
        dur = max(n / cps, 0.25)
        self.add(f'<clipPath id="{cid}"><rect x="{x}" y="{y - size}" width="{w:.1f}" height="{size * 1.5:g}" '
                 f'style="transform-origin:{x}px 0;animation:ty {dur:.2f}s steps({n}) {start:.2f}s both"/></clipPath>')
        self.add(f'<g clip-path="url(#{cid})">')
        end = self.run(x, y, parts, size)
        self.add("</g>")
        return start + dur, end

    def cursor(self, x, y, size, delay):
        self.add(f'<g class="ap" style="animation-delay:{delay:.2f}s"><rect x="{x + 2:.1f}" y="{y - size * 0.8:.1f}" '
                 f'width="{self.adv * size - 2:.1f}" height="{size:g}" class="g cur"/></g>')

    def render(self):
        css = PALETTE + BASE + self.faces(self.used) + "".join(self.css)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h:g}" '
                f'width="{self.w}" height="{self.h:g}" role="img" aria-label="{esc(self.label)}">'
                f"<title>{esc(self.label)}</title><style>{css}</style>" + "".join(self.body) + "</svg>")


PROMPT = [("master@th", "g", "mb"), (":", "dim", "m"), ("~", "c", "m"), ("$ ", "dim", "m")]


def prompt(s, x, y, cmd, size, start):
    """Prompt appears, then the command types. Returns (time typing ends, x after it)."""
    px = s.run(x, y, PROMPT, size, delay=start)
    return s.typed(px, y, [(cmd, "fg", "m")], size, start + 0.15)
