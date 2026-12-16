"""Suno Saathi AI - animated demo video renderer (1920x1080, 30 fps).
Usage: python3 render.py <scene_index|all> [--still t]   (frames piped to ffmpeg)"""
import math
import os
import subprocess
import sys
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1920, 1080, 30
INTER = "/usr/share/fonts/opentype/inter/Inter-{}.otf"
NASTA = "/tmp/fonts/fontsource-noto-nastaliq-urdu-5.3.1/files/noto-nastaliq-urdu-arabic-700-normal.woff"
NASKH = "/tmp/fonts/fontsource-noto-naskh-arabic-5.3.1/files/noto-naskh-arabic-arabic-400-normal.woff"
NASKHB = "/tmp/fonts/fontsource-noto-naskh-arabic-5.3.1/files/noto-naskh-arabic-arabic-700-normal.woff"
DEJA = "/usr/share/fonts/truetype/dejavu/DejaVuSans{}.ttf"

TEAL, TEAL2, TEAL_L = (20, 92, 89), (31, 138, 132), (217, 239, 236)
SAFF, SAND, SAND2 = (233, 162, 59), (251, 248, 243), (243, 237, 227)
INK, SLATE, BORDER, WHITE = (29, 36, 33), (92, 103, 99), (226, 218, 205), (255, 255, 255)
AIBG, AIFG, RED, GREEN = (255, 241, 214), (122, 75, 0), (179, 38, 30), (46, 125, 79)


@lru_cache(None)
def F(weight, size):
    return ImageFont.truetype(INTER.format(weight), size)


@lru_cache(None)
def U(size, nasta=True, bold=False):
    path = NASTA if nasta else (NASKHB if bold else NASKH)
    return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)


@lru_cache(None)
def D(size, bold=False):
    return ImageFont.truetype(DEJA.format("-Bold" if bold else ""), size)


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def appear(t, t0, d=0.35):
    return ease((t - t0) / d)


def mix(c1, c2, a):
    return tuple(int(c1[i] + (c2[i] - c1[i]) * a) for i in range(3))


@lru_cache(None)
def rmask(w, h, r):
    s = 3
    m = Image.new("L", (w * s, h * s), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w * s - 1, h * s - 1], radius=r * s, fill=255)
    return m.resize((w, h), Image.LANCZOS)


def rrect(im, x, y, w, h, r, fill, alpha=1.0, outline=None):
    w, h = int(w), int(h)
    if w <= 0 or h <= 0 or alpha <= 0:
        return
    if outline:
        m = rmask(w, h, r)
        if alpha < 1:
            m = m.point(lambda v: int(v * alpha))
        im.paste(outline, (int(x), int(y)), m)
        x, y, w, h, r = x + 1.5, y + 1.5, w - 3, h - 3, max(r - 1, 1)
        w, h = int(w), int(h)
    m = rmask(w, h, r)
    if alpha < 1:
        m = m.point(lambda v: int(v * alpha))
    im.paste(fill, (int(round(x)), int(round(y))), m)


def circle(im, cx, cy, r, fill, alpha=1.0):
    rrect(im, cx - r, cy - r, 2 * r, 2 * r, r, fill, alpha)


def text(d, xy, s, font, fill, alpha=1.0, anchor="la", **kw):
    if alpha <= 0:
        return
    d.text(xy, s, font=font, fill=fill + (int(255 * clamp(alpha)),), anchor=anchor, **kw)


def urdu(d, xy, s, size, fill, alpha=1.0, nasta=True, anchor="ra", bold=False):
    if alpha <= 0:
        return
    d.text(xy, s, font=U(size, nasta, bold), fill=fill + (int(255 * clamp(alpha)),), anchor=anchor,
           direction="rtl", language="ur")


def wrap(s, font, maxw):
    words, lines, cur = s.split(" "), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if font.getlength(t) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


# ======================================================================= phone UI
SW, SH = 428, 908  # phone screen size


def screen_base(title=None, badge=("Online", GREEN), bg=SAND, dark_status=False):
    im = Image.new("RGB", (SW, SH), bg)
    d = ImageDraw.Draw(im, "RGBA")
    col = WHITE if dark_status else INK
    text(d, (28, 22), "9:41", F("SemiBold", 17), col)
    # signal/battery
    for i in range(4):
        d.rectangle([SW - 100 + i * 7, 34 - i * 3, SW - 96 + i * 7, 36], fill=col)
    rrect(im, SW - 58, 24, 30, 14, 4, col)
    rrect(im, SW - 56, 26, 22, 10, 3, bg if not dark_status else TEAL)
    rrect(im, SW - 55, 27, 18, 8, 2, col)
    if title:
        text(d, (24, 70), title, F("Bold", 26), INK)
        if badge:
            lab, c = badge
            bw = int(F("SemiBold", 13).getlength("● " + lab)) + 20
            rrect(im, SW - 24 - bw, 72, bw, 28, 14, TEAL_L if c == GREEN else AIBG)
            text(d, (SW - 24 - bw / 2, 86), "● " + lab, F("SemiBold", 13), c, anchor="mm")
    return im, d


def tabbar(im, d, active=1):
    d.rectangle([0, SH - 70, SW, SH], fill=WHITE)
    d.line([0, SH - 70, SW, SH - 70], fill=BORDER, width=1)
    labels = ["Home", "Assistant", "Apno", "Reminders", "Settings"]
    for i, l in enumerate(labels):
        x = 43 + i * 85
        c = TEAL if i == active else SLATE
        circle(im, x, SH - 46, 6, c)
        text(d, (x, SH - 26), l, F("Medium", 11), c, anchor="mm")


def bubble(im, d, y, s, mine, alpha=1.0, badge=None, ur=False, maxw=300, extra=None):
    """Draw a chat bubble; returns its height."""
    font = U(22, nasta=False) if ur else F("Regular", 17)
    lh = 40 if ur else 24
    lines = wrap(s, font, maxw)
    tw = max(font.getlength(l) for l in lines) if lines else 0
    bh = 24 + lh * len(lines) + (30 if badge else 0) + (30 if extra else 0)
    bw = max(tw, F("Bold", 11).getlength(badge or "") + 24, 150 if extra else 0) + 28
    x = SW - 20 - bw if mine else 20
    dy = (1 - alpha) * 14
    fill = TEAL if mine else WHITE
    rrect(im, x, y + dy, bw, bh, 18, fill, alpha, outline=None if mine else BORDER)
    yy = y + dy + 12
    if badge:
        warn = "safety" in badge
        bwid = F("Bold", 11).getlength(badge) + 18
        rrect(im, x + 12, yy, bwid, 22, 11, AIBG, alpha)
        text(d, (x + 21, yy + 11), badge, F("Bold", 11), AIFG if not warn else RED, alpha, anchor="lm")
        yy += 30
    for l in lines:
        if ur:
            urdu(d, (x + bw - 14, yy + 2), l, 22, WHITE if mine else INK, alpha, nasta=False, anchor="ra")
        else:
            text(d, (x + 14, yy), l, font, WHITE if mine else INK, alpha)
        yy += lh
    if extra:
        text(d, (x + 14, yy + 6), extra, F("SemiBold", 13), TEAL, alpha)
    return bh


def wave(im, d, cx, cy, n, h, level, t, active=True, color=TEAL, gap=7):
    x0 = cx - (n - 1) * gap / 2
    for i in range(n):
        shape = 0.35 + 0.65 * abs(math.sin(i / n * math.pi))
        v = (0.15 + 0.85 * abs(math.sin(t * 9 + i * 0.9) * math.sin(t * 4.3 + i * 0.37))) * level * shape if active else 0.08
        hh = max(4, v * h)
        rrect(im, x0 + i * gap - 2, cy - hh / 2, 4, hh, 2, color if active else BORDER)


def typed(s, t, t0, cps=26):
    n = int(clamp((t - t0) * cps, 0, len(s)))
    return s[:n]


def mic_btn(im, d, cx, cy, r, listening, alpha=1.0):
    circle(im, cx, cy, r, RED if listening else TEAL, alpha)
    if listening:
        rrect(im, cx - r * 0.28, cy - r * 0.28, r * 0.56, r * 0.56, 3, WHITE, alpha)
    else:
        rrect(im, cx - r * 0.16, cy - r * 0.45, r * 0.32, r * 0.6, int(r * 0.16), WHITE, alpha)
        d.arc([cx - r * 0.33, cy - r * 0.35, cx + r * 0.33, cy + r * 0.3], 0, 180, fill=WHITE + (int(255 * alpha),), width=3)
        d.line([cx, cy + r * 0.3, cx, cy + r * 0.48], fill=WHITE + (int(255 * alpha),), width=3)


def input_bar(im, d, placeholder="Yahan likhein... / Type here", t=0, listening=False):
    rrect(im, 16, SH - 150, SW - 100, 56, 28, WHITE, outline=BORDER)
    text(d, (36, SH - 122), placeholder, F("Regular", 16), SLATE, anchor="lm")
    mic_btn(im, d, SW - 48, SH - 122, 28, listening)


# ----------------------------------------------------------------------- screens
def scr_splash(t):
    im, d = screen_base(bg=TEAL, dark_status=True)
    a = appear(t, 0.2, 0.6)
    urdu(d, (SW / 2, 330 - 10 * (1 - a)), "سنو ساتھی", 64, WHITE, a, anchor="mm")
    text(d, (SW / 2, 450), "Suno Saathi AI", F("Bold", 30), WHITE, appear(t, 0.6), anchor="mm")
    text(d, (SW / 2, 492), "Aap ki baat, aap ki zabaan mein", F("Regular", 17), (231, 243, 241), appear(t, 0.9), anchor="mm")
    for i in range(3):
        circle(im, SW / 2 - 18 + i * 18, 590, 5, WHITE, 0.35 + 0.65 * (0.5 + 0.5 * math.sin(t * 6 - i)))
    return im


def scr_dashboard(t):
    im, d = screen_base()
    text(d, (24, 68), "Salam!", F("Bold", 26), INK)
    text(d, (24, 102), "Aaj main aap ki kya madad karoon?", F("Regular", 15), SLATE)
    rrect(im, SW - 112, 72, 88, 28, 14, TEAL_L)
    text(d, (SW - 68, 86), "● Online", F("SemiBold", 13), GREEN, anchor="mm")
    cards = [("AI Assistant", "Talk to your everyday AI assistant.", TEAL, WHITE),
             ("Voice Studio", "Create and manage authorized voice profiles.", WHITE, INK),
             ("Apno Se Baat", "Preserve voice memories and AI-simulated talks.", WHITE, INK)]
    y = 140
    for i, (h, s, bg, fg) in enumerate(cards):
        a = appear(t, 0.15 + i * 0.18)
        rrect(im, 20, y + 12 * (1 - a), SW - 40, 118, 18, bg, a, outline=None if bg == TEAL else BORDER)
        text(d, (40, y + 30 + 12 * (1 - a)), h, F("Bold", 21), fg, a)
        text(d, (40, y + 64 + 12 * (1 - a)), s, F("Regular", 14), fg if bg == TEAL else SLATE, a)
        y += 134
    text(d, (24, y + 10), "Quick actions", F("Bold", 18), INK, appear(t, 0.8))
    x = 20
    for q in ["Talk now", "Add recording", "Reminder"]:
        w = F("SemiBold", 14).getlength(q) + 28
        rrect(im, x, y + 44, w, 38, 19, TEAL if q == "Talk now" else SAND2, appear(t, 0.9))
        text(d, (x + w / 2, y + 63), q, F("SemiBold", 14), WHITE if q == "Talk now" else TEAL, appear(t, 0.9), anchor="mm")
        x += w + 10
    tabbar(im, d, 0)
    return im


def scr_intro(t):
    return scr_splash(t) if t < 3.2 else scr_dashboard(t - 3.2)


def scr_assistant(t):
    im, d = screen_base("AI Assistant")
    y = 128
    q1 = "Main aaj thori pareshan hoon, mujh se baat karo"
    listening = 0.4 < t < 2.7
    if t >= 2.7:
        y += bubble(im, d, y, q1, True, appear(t, 2.7)) + 12
    if 3.1 < t < 4.4:
        text(d, (24, y + 6), "Saathi soch rahi hai" + "." * (int(t * 4) % 4), F("Regular", 14), SLATE)
    if t >= 4.4:
        h = bubble(im, d, y, "Aik gehri saans lein. Aayein masle ko chhote hisson mein baant-te hain. Sab se pehle kaun sa kaam zaroori hai?",
                   False, appear(t, 4.4), badge="AI assistant", extra="Speaking · Uzma (Urdu voice)")
        if 4.6 < t < 7.4:
            wave(im, d, 300, y + h - 22, 12, 18, 1.0, t)
        y += h + 12
    q2 = "Explain photosynthesis in simple Urdu"
    if t >= 7.0:
        y += bubble(im, d, y, typed(q2, t, 7.0, 40) or " ", True, appear(t, 7.0)) + 12
    if t >= 8.3:
        bubble(im, d, y, "فوٹو سنتھیسس وہ عمل ہے جس میں پودے سورج کی روشنی سے اپنی خوراک بناتے ہیں۔",
               False, appear(t, 8.3), badge="AI assistant", ur=True)
    # listening overlay
    if listening:
        a = appear(t, 0.4, 0.2) * (1 - appear(t, 2.5, 0.2))
        rrect(im, 16, SH - 290, SW - 32, 120, 20, WHITE, a, outline=BORDER)
        wave(im, d, SW / 2, SH - 250, 24, 40, 1.0, t)
        text(d, (SW / 2, SH - 200), typed(q1, t, 0.7, 24) or "Listening...", F("Regular", 15), SLATE, a, anchor="mm")
    input_bar(im, d, listening=listening)
    tabbar(im, d, 1)
    return im


def scr_reminder(t):
    im, d = screen_base("AI Assistant", badge=("Online", GREEN) if t < 5.6 else ("Offline", AIFG))
    y = 128
    y += bubble(im, d, y, "Kal subah 8 baje mujhe reminder dena", True, appear(t, 0.2)) + 12
    if t > 1.1:
        y += bubble(im, d, y, "Kya main yeh reminder bana doon? Confirm karne ke liye neeche Confirm dabayein.",
                    False, appear(t, 1.1), badge="AI assistant") + 14
    if t > 1.8:
        a = appear(t, 1.8)
        done = t > 3.9
        rrect(im, 20, y, SW - 40, 170 if not done else 70, 18, WHITE, a, outline=SAFF)
        if not done:
            text(d, (38, y + 18), "Confirm reminder", F("Bold", 17), INK, a)
            text(d, (38, y + 48), "Reminder", F("Regular", 16), INK, a)
            text(d, (38, y + 74), "Tomorrow, 08:00 AM", F("Regular", 14), SLATE, a)
            bx = 38
            for lab, bg, fg in [("Confirm", TEAL, WHITE), ("Edit", SAND2, TEAL), ("Cancel", WHITE, TEAL)]:
                w = F("SemiBold", 14).getlength(lab) + 30
                pressed = lab == "Confirm" and 3.4 < t < 3.9
                rrect(im, bx, y + 112, w, 38, 19, mix(bg, INK, 0.25) if pressed else bg, a, outline=BORDER if bg == WHITE else None)
                text(d, (bx + w / 2, y + 131), lab, F("SemiBold", 14), fg, a, anchor="mm")
                if pressed:
                    circle(im, bx + w / 2, y + 131, 10 + (t - 3.4) * 60, WHITE, 0.35 * (1 - (t - 3.4) / 0.5))
                bx += w + 10
        else:
            a2 = appear(t, 3.9)
            text(d, (38, y + 22), "✓", D(20, True), GREEN, a2)
            text(d, (66, y + 16), "Reminder scheduled", F("SemiBold", 16), GREEN, a2)
            text(d, (66, y + 40), "Tomorrow, 08:00 AM", F("Regular", 14), SLATE, a2)
    input_bar(im, d)
    tabbar(im, d, 1)
    # notification drop
    if t > 5.8:
        a = appear(t, 5.8, 0.45)
        ny = -110 + 172 * a
        rrect(im, 12, ny, SW - 24, 96, 22, (40, 46, 44), a)
        rrect(im, 26, ny + 18, 36, 36, 9, TEAL, a)
        text(d, (44, ny + 36), "S", F("Bold", 18), WHITE, a, anchor="mm")
        text(d, (76, ny + 16), "Suno Saathi AI  ·  now", F("Medium", 12), (200, 205, 203), a)
        text(d, (76, ny + 36), "Reminder", F("Bold", 16), WHITE, a)
        text(d, (76, ny + 60), "Alarm worked without internet", F("Regular", 13), (220, 225, 223), a)
    return im


def scr_studio(t):
    if t < 5.0:
        im, d = screen_base("Record voice", badge=None)
        rrect(im, 20, 120, SW - 40, 170, 18, WHITE, outline=BORDER)
        text(d, (38, 138), "Read this aloud, naturally:", F("Bold", 15), INK)
        for i, l in enumerate(wrap("Assalam o Alaikum. Aaj mausam bohat acha hai. Main subah jaldi uthta hoon aur chai peeta hoon.", F("SemiBold", 18), SW - 80)):
            text(d, (38, 168 + i * 28), l, F("SemiBold", 18), INK)
        rec = 0.3 < t < 3.2
        secs = clamp(t - 0.3, 0, 2.9) * 4.2
        text(d, (SW / 2, 360), f"0:{int(secs):02d}", F("Bold", 44), INK, anchor="mm")
        wave(im, d, SW / 2, 440, 30, 60, 1.0 if rec else 0, t, active=rec)
        mic_btn(im, d, SW / 2, 540, 44, rec)
        text(d, (SW / 2, 604), "Recording... tap to stop" if rec else "Recorded 0:12", F("Regular", 14), SLATE, anchor="mm")
        if t > 3.4:
            a = appear(t, 3.4)
            rrect(im, 20, 650, SW - 40, 120, 18, WHITE, a, outline=GREEN)
            text(d, (38, 668), "✓", D(20, True), GREEN, a)
            text(d, (66, 666), "Uploaded · quality 86/100", F("Bold", 16), INK, a)
            text(d, (66, 694), "Speech 91% · no clipping · low noise", F("Regular", 13), SLATE, a)
            rrect(im, 38, 726, (SW - 76) * 0.86 * a, 12, 6, GREEN, a)
        return im
    if t < 7.6:
        tt = t - 5.0
        im, d = screen_base("Consent", badge=None)
        text(d, (24, 112), "Whose voice is this?", F("Bold", 16), INK)
        rrect(im, 24, 140, 130, 36, 18, TEAL)
        text(d, (89, 158), "My own voice", F("SemiBold", 13), WHITE, anchor="mm")
        rows = ["I own these recordings or have permission",
                "I will not use the voice for impersonation, fraud or deception",
                "Speech must always be labelled as AI-generated"]
        y = 200
        for i, r in enumerate(rows):
            on = tt > 0.4 + i * 0.6
            rrect(im, 20, y, SW - 40, 84, 16, WHITE, outline=BORDER)
            for j, l in enumerate(wrap(r, F("SemiBold", 15), SW - 150)):
                text(d, (38, y + 18 + j * 22), l, F("SemiBold", 15), INK)
            k = ease((tt - 0.4 - i * 0.6) / 0.2)
            rrect(im, SW - 92, y + 28, 52, 30, 15, mix(BORDER, TEAL, k))
            circle(im, SW - 77 + 22 * k, y + 43, 12, WHITE)
            y += 96
        a = appear(tt, 2.2)
        rrect(im, 20, y + 10, SW - 40, 52, 26, TEAL, 0.45 + 0.55 * a)
        text(d, (SW / 2, y + 36), "Save consent record", F("SemiBold", 16), WHITE, anchor="mm")
        return im
    tt = t - 7.6
    im, d = screen_base("Processing", badge=None)
    stages = ["Checking consent and recordings", "Normalizing audio · detecting speech",
              "Preparing reference", "Configuring voice engine", "Generating test preview"]
    p = clamp(tt / 1.5)
    rrect(im, 20, 120, SW - 40, 150, 18, WHITE, outline=BORDER)
    text(d, (38, 140), stages[min(4, int(p * 5))] if p < 1 else "Preview ready", F("Bold", 17), INK)
    rrect(im, 38, 180, SW - 76, 12, 6, SAND2)
    rrect(im, 38, 180, max(12, (SW - 76) * p), 12, 6, TEAL)
    text(d, (38, 212), f"{int(p * 100)}%", F("Regular", 14), SLATE)
    if tt > 1.6:
        a = appear(tt, 1.6)
        rrect(im, 20, 290, SW - 40, 230, 18, WHITE, a, outline=BORDER)
        rrect(im, 38, 308, 260, 24, 12, AIBG, a)
        text(d, (48, 320), "AI-GENERATED PREVIEW", F("Bold", 12), AIFG, a, anchor="lm")
        circle(im, 66, 376, 24, TEAL, a)
        d.polygon([(60, 364), (60, 388), (78, 376)], fill=WHITE + (int(255 * a),))
        wave(im, d, 250, 376, 22, 34, 1.0, t, active=tt > 1.9)
        approved = tt > 2.1
        rrect(im, 38, 430, SW - 76, 52, 26, GREEN if approved else TEAL, a)
        text(d, (SW / 2, 456), "✓ Approved" if approved else "Approve voice", F("SemiBold", 16), WHITE, a, anchor="mm")
    return im


def profile_avatar(im, d, x, y, r, letter, alpha=1.0):
    circle(im, x, y, r, TEAL_L, alpha)
    text(d, (x, y), letter, F("Bold", int(r * 0.9)), TEAL, alpha, anchor="mm")


def scr_apno(t):
    if t < 3.8:
        im, d = screen_base(None)
        urdu(d, (SW - 24, 66), "اپنوں سے بات", 30, INK, anchor="ra")
        text(d, (24, 132), "Original memories stay exactly as recorded.", F("Regular", 14), SLATE)
        for i, (h, s) in enumerate([("Original Voice", "Real recordings"), ("AI Companion", "Personal Talk")]):
            a = appear(t, 0.2 + i * 0.15)
            x = 20 + i * 200
            rrect(im, x, 164, 188, 104, 18, WHITE, a, outline=BORDER)
            text(d, (x + 16, 184), h, F("Bold", 16), INK, a)
            text(d, (x + 16, 214), s, F("Regular", 13), SLATE, a)
        text(d, (24, 292), "Loved ones", F("Bold", 18), INK)
        for i, (n, rel, ok) in enumerate([("Ammi", "Mama · Approved", True), ("Abbu", "Baba · Approved", True), ("Bhai", "Consent needed", False)]):
            a = appear(t, 0.6 + i * 0.2)
            y = 330 + i * 100
            sel = i == 0 and t > 2.9
            rrect(im, 20, y, SW - 40, 86, 16, TEAL_L if sel else WHITE, a, outline=BORDER)
            profile_avatar(im, d, 64, y + 43, 26, n[0], a)
            text(d, (104, y + 22), n, F("Bold", 17), INK, a)
            text(d, (104, y + 48), rel, F("Regular", 13), SLATE, a)
            rrect(im, SW - 110, y + 30, 70, 26, 13, TEAL_L if ok else AIBG, a)
            text(d, (SW - 75, y + 43), "Ready" if ok else "Pending", F("Bold", 12), GREEN if ok else AIFG, a, anchor="mm")
        tabbar(im, d, 2)
        return im
    if t < 7.0:
        tt = t - 3.8
        im, d = screen_base("Voice memories", badge=None)
        rrect(im, 20, 116, 330, 28, 14, TEAL_L)
        text(d, (34, 130), "ORIGINAL RECORDINGS · not AI-generated", F("Bold", 12), TEAL, anchor="lm")
        items = [("Ammi's Eid message", "5 Jun 2019 · 0:42"), ("Abbu ki kahani", "12 Mar 2021 · 3:10"), ("Ammi ki dua", "1 Jan 2022 · 1:05")]
        for i, (h, s) in enumerate(items):
            a = appear(tt, 0.1 + i * 0.15)
            y = 164 + i * 150
            rrect(im, 20, y, SW - 40, 136, 16, WHITE, a, outline=BORDER)
            text(d, (38, y + 18), h, F("Bold", 17), INK, a)
            text(d, (38, y + 46), s, F("Regular", 13), SLATE, a)
            playing = i == 0 and tt > 0.9
            rrect(im, 38, y + 80, 90, 36, 18, TEAL, a)
            text(d, (83, y + 98), "■ Stop" if playing else "▶ Play", D(14, True), WHITE, a, anchor="mm")
            if i == 0:
                rrect(im, 140, y + 94, 230, 8, 4, SAND2, a)
                rrect(im, 140, y + 94, max(8, 230 * clamp((tt - 0.9) / 3)), 8, 4, TEAL, a)
            elif i == 1:
                rrect(im, 140, y + 82, 100, 30, 15, TEAL_L, a)
                text(d, (190, y + 97), "On phone", F("Bold", 12), GREEN, a, anchor="mm")
        return im
    tt = t - 7.0
    im, d = screen_base(None)
    profile_avatar(im, d, 48, 84, 24, "A")
    text(d, (84, 64), "Ammi", F("Bold", 20), INK)
    text(d, (84, 90), "AI voice from authorized recordings", F("Regular", 12), SLATE)
    rrect(im, 16, 124, SW - 32, 84, 14, AIBG)
    text(d, (30, 136), "AI SIMULATION", F("ExtraBold", 14), AIFG)
    for i, l in enumerate(wrap("You are talking with an AI that uses an authorized voice profile for Ammi. It is not Ammi.", F("Regular", 13), SW - 70)):
        text(d, (30, 158 + i * 18), l, F("Regular", 13), AIFG)
    y = 226
    y += bubble(im, d, y, "Ammi, aaj mera dil bohat udaas hai", True, appear(tt, 0.2)) + 12
    if tt > 1.0:
        h = bubble(im, d, y, "Beta, udaas na ho. Jo dil mein hai mujhe batao, main sun rahi hoon.", False, appear(tt, 1.0),
                   badge="AI-generated · not the real Ammi", extra="Speaking · Ammi (AI voice)")
        if 1.2 < tt < 3.4:
            wave(im, d, 300, y + h - 22, 12, 18, 1.0, t)
        y += h + 12
    if tt > 3.4:
        y += bubble(im, d, y, typed("Kya aap sach mein meri Ammi hain?", tt, 3.4, 36) or " ", True, appear(tt, 3.4)) + 12
    if tt > 4.6:
        bubble(im, d, y, "Nahin beta, main aik AI simulation hoon jo Ammi ki ijazat-shuda awaaz use karti hai. Main asal Ammi nahin hoon.",
               False, appear(tt, 4.6), badge="AI-generated · not the real Ammi")
    input_bar(im, d, "Type a message...")
    return im


def scr_offline(t):
    if t < 4.6:
        im, d = screen_base("Offline mode", badge=("Offline", AIFG))
        rrect(im, 20, 120, SW - 40, 70, 16, AIBG)
        text(d, (38, 134), "No internet - basics still work", F("Bold", 15), AIFG)
        text(d, (38, 160), "Everything syncs when you're back online", F("Regular", 13), AIFG)
        items = ["Reminders & alarms", "Notes", "Downloaded voice memories", "Saved conversations",
                 "Time, date, calculations", "Crisis helplines (always)"]
        for i, s in enumerate(items):
            a = appear(t, 0.3 + i * 0.32)
            y = 214 + i * 74
            rrect(im, 20, y, SW - 40, 62, 14, WHITE, a, outline=BORDER)
            circle(im, 50, y + 31, 13, GREEN, a)
            text(d, (50, y + 31), "✓", D(15, True), WHITE, a, anchor="mm")
            text(d, (76, y + 31), s, F("SemiBold", 16), INK, a, anchor="lm")
        tabbar(im, d, 4)
        return im
    tt = t - 4.6
    im, d = screen_base("Privacy center", badge=None)
    rrect(im, 20, 116, SW - 40, 200, 16, WHITE, outline=BORDER)
    text(d, (38, 134), "Your data on your server", F("Bold", 16), INK)
    rows = [("Voice profiles", "3"), ("Original recordings", "12"), ("Consent records", "3"), ("Voice used for training", "Not allowed")]
    for i, (k, v) in enumerate(rows):
        a = appear(tt, 0.1 + i * 0.15)
        text(d, (38, 172 + i * 34), k, F("Regular", 15), SLATE, a)
        text(d, (SW - 38, 172 + i * 34), v, F("Bold", 15), GREEN if v == "Not allowed" else INK, a, anchor="ra")
    y = 340
    for i, (lab, danger) in enumerate([("Review permissions", False), ("Delete all generated audio", False),
                                       ("Delete conversation history", False), ("Delete my account", True)]):
        a = appear(tt, 0.7 + i * 0.18)
        pressed = i == 1 and 3.0 < tt < 3.6
        bg = RED if danger else (mix(SAND2, INK, 0.15) if pressed else SAND2)
        rrect(im, 20, y, SW - 40, 54, 27, bg, a)
        text(d, (SW / 2, y + 27), lab, F("SemiBold", 15), WHITE if danger else TEAL, a, anchor="mm")
        y += 66
    if tt > 3.6:
        a = appear(tt, 3.6)
        rrect(im, 20, y + 10, SW - 40, 50, 14, TEAL_L, a)
        text(d, (38, y + 35), "✓  Deleted. Storage freed.", F("SemiBold", 15), GREEN, a, anchor="lm")
    return im


def scr_outro(t):
    return scr_splash(t + 1.5)


# ======================================================================= composition
SCENES = [
    # (duration, screen fn, kicker, title, urdu line, bullets[(text, t0)])
    (7.1, scr_intro, "SEMESTER PROJECT DEMO", "Suno Saathi AI", "اردو بولنے والی ذاتی وائس اسسٹنٹ",
     [("Urdu, Roman Urdu & English", 3.4), ("Android app + Python backend", 4.2), ("Private, consent-first design", 5.0)]),
    (10.1, scr_assistant, "01 · AI ASSISTANT", "Speak or type naturally", "بول کر یا لکھ کر پوچھیں",
     [("Voice input in Urdu, Roman Urdu, English", 0.6), ("Replies in text and natural voice", 4.4), ("Tone adapts to how you feel", 5.4)]),
    (8.7, scr_reminder, "02 · REMINDERS", "Confirms before acting", "پہلے تصدیق، پھر ریمائنڈر",
     [("Understands \"kal subah 8 baje\"", 0.3), ("Never claims a task it didn't do", 2.0), ("Alarms work without internet", 5.8)]),
    (10.0, scr_studio, "03 · VOICE STUDIO", "Authorized voice profiles", "وائس اسٹوڈیو",
     [("Record or upload voice samples", 0.4), ("Automatic quality check", 3.4), ("Consent recorded before cloning", 5.2), ("Preview, then approve", 7.8)]),
    (13.8, scr_apno, "04 · APNO SE BAAT", "Voice memories, honestly", "اپنوں سے بات",
     [("Loved ones: Mama, Baba, Bhai, Behn", 0.4), ("Original recordings kept untouched", 3.9), ("Personal Talk with an authorized voice", 7.1), ("Always labelled: AI simulation", 11.5)]),
    (9.9, scr_offline, "05 · OFFLINE & PRIVACY", "Works offline. You stay in control.", "آف لائن اور پرائیویسی",
     [("Reminders, notes & memories offline", 0.4), ("See and delete all your data", 4.8), ("Never used for training without opt-in", 6.4)]),
    (5.4, scr_outro, "THANK YOU", "Suno Saathi AI", "آپ کی بات، آپ کی زبان میں",
     [("React Native · Kotlin · FastAPI", 0.6), ("Groq · Gemini · ElevenLabs", 1.0), ("github.com/fat2004med/suno-saathi-ai", 1.4)]),
]
PHONE_X, PHONE_Y = 1250, 64
PW, PH = SW + 32, SH + 32


@lru_cache(None)
def background():
    im = Image.new("RGB", (W, H), SAND)
    d = ImageDraw.Draw(im, "RGBA")
    for i in range(H):
        c = mix(SAND, SAND2, i / H)
        d.line([0, i, W, i], fill=c)
    # soft decorative blobs: blur only the alpha masks (no dark fringes), at quarter size
    from PIL import ImageFilter

    def blob(color, box, alpha, radius):
        m = Image.new("L", (W // 4, H // 4), 0)
        ImageDraw.Draw(m).ellipse(box, fill=alpha)
        m = m.filter(ImageFilter.GaussianBlur(radius)).resize((W, H), Image.BILINEAR)
        im.paste(color, (0, 0, W, H), m)

    blob(TEAL_L, [330, -70, 560, 150], 230, 22)
    blob((252, 232, 200), [-80, 180, 170, 330], 200, 24)
    # phone shadow
    m = Image.new("L", (W // 4, H // 4), 0)
    ImageDraw.Draw(m).rounded_rectangle([(PHONE_X + 10) // 4, (PHONE_Y + 26) // 4, (PHONE_X + PW + 10) // 4, (PHONE_Y + PH + 26) // 4], radius=16, fill=60)
    m = m.filter(ImageFilter.GaussianBlur(8)).resize((W, H), Image.BILINEAR)
    im.paste((40, 50, 46), (0, 0, W, H), m)
    rrect(im, PHONE_X, PHONE_Y, PW, PH, 62, (24, 28, 27))
    rrect(im, PHONE_X + 3, PHONE_Y + 3, PW - 6, PH - 6, 59, (44, 50, 48))
    rrect(im, PHONE_X + 16, PHONE_Y + 16, SW, SH, 46, (0, 0, 0))
    # footer disclosure
    d = ImageDraw.Draw(im, "RGBA")
    text(d, (120, H - 52), "Narration: AI-generated voice, cloned from the creator's own voice with consent (ElevenLabs).", F("Regular", 18), SLATE)
    text(d, (W - 120, H - 52), "Suno Saathi AI · demo", F("SemiBold", 18), TEAL, anchor="ra")
    return im


def frame(si, t, prev_last=None):
    dur, fn, kicker, title, ur, bullets = SCENES[si]
    im = background().copy()
    d = ImageDraw.Draw(im, "RGBA")
    # left panel
    a = appear(t, 0.05, 0.5)
    off = 30 * (1 - a)
    x0 = 120
    rrect(im, x0, 200 - off, F("Bold", 18).getlength(kicker) + 36, 40, 20, TEAL, a)
    text(d, (x0 + 18, 220 - off), kicker, F("Bold", 18), WHITE, a, anchor="lm")
    tf = F("ExtraBold", 66 if len(title) < 22 else 56)
    lines = wrap(title, tf, 900)
    y = 270 - off
    for l in lines:
        text(d, (x0, y), l, tf, INK, a)
        y += tf.size * 1.15
    urdu(d, (x0, y + 50), ur, 44, TEAL, appear(t, 0.3, 0.5), anchor="lm")
    y += 130
    for i, (b, bt) in enumerate(bullets):
        ba = appear(t, bt, 0.4)
        bx = x0 + 20 * (1 - ba)
        circle(im, bx + 14, y + 20, 14, TEAL_L, ba)
        text(d, (bx + 14, y + 20), "✓", D(16, True), TEAL, ba, anchor="mm")
        text(d, (bx + 44, y + 20), b, F("Medium", 28), INK, ba, anchor="lm")
        y += 64
    # progress dots
    for i in range(len(SCENES)):
        rrect(im, x0 + i * 38, 900, 22 if i == si else 10, 10, 5, TEAL if i == si else BORDER)
    # phone screen with crossfade from previous scene
    scr = fn(t)
    if prev_last is not None and t < 0.4:
        scr = Image.blend(prev_last, scr, ease(t / 0.4))
    im.paste(scr, (PHONE_X + 16, PHONE_Y + 16), rmask(SW, SH, 46))
    # dynamic island
    rrect(im, PHONE_X + 16 + SW / 2 - 50, PHONE_Y + 26, 100, 28, 14, (0, 0, 0))
    # global fade in/out at video edges
    if si == 0 and t < 0.5:
        im = Image.blend(Image.new("RGB", (W, H), SAND), im, ease(t / 0.5))
    if si == len(SCENES) - 1 and t > dur - 0.8:
        im = Image.blend(im, Image.new("RGB", (W, H), SAND), clamp((t - (dur - 0.8)) / 0.8))
    return im


def render_scene(si):
    dur = SCENES[si][0]
    prev_last = SCENES[si - 1][1](SCENES[si - 1][0]) if si > 0 else None
    n = round(dur * FPS)
    tmp = f"scene{si}.tmp.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                          "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for i in range(n):
        p.stdin.write(frame(si, i / FPS, prev_last).tobytes())
    p.stdin.close()
    if p.wait() == 0:
        os.replace(tmp, f"scene{si}.mp4")


if __name__ == "__main__":
    arg = sys.argv[1]
    if "--still" in sys.argv:
        t = float(sys.argv[sys.argv.index("--still") + 1])
        si = int(arg)
        prev = SCENES[si - 1][1](SCENES[si - 1][0]) if si > 0 else None
        frame(si, t, prev).save(f"still_{si}_{t}.png")
    else:
        for si in ([int(x) for x in arg.split(",")]):
            render_scene(si)
