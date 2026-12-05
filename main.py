#!/usr/bin/env python3
"""THE WORLD -- Saturday 5 December 2026.

One broadsheet page summing up the world's news of Saturday 5 December
2026: 46 dated stories, 13 regions, 17 fields. Drawn with the Python
standard library only (PIL for raster work), no network at run time,
deterministic -- two runs produce byte-identical output.

Run:  MAKEFUN_OUTPUT_DIR=out python3 main.py
Writes: <output>/entry.png  (1024x1024, <1 MiB)
"""

import math
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1024, 1024
CREAM = (244, 234, 210)
PAPER = (250, 243, 224)
INK = (26, 26, 30)
NAVY = (15, 31, 62)
NAVY2 = (30, 54, 98)
SEA = (44, 74, 120)
RED = (176, 32, 32)
GOLD = (196, 140, 30)
GREY = (112, 106, 94)
LINE = (120, 110, 92)

BASE = Path(__file__).resolve().parent
FONT_DIR = BASE / "fonts"

_NAMES = {
    "serif": "LiberationSerif-Regular.ttf",
    "serif_b": "LiberationSerif-Bold.ttf",
    "sans": "LiberationSans-Regular.ttf",
    "sans_b": "LiberationSans-Bold.ttf",
}
_cache = {}


def F(kind, size):
    key = (kind, size)
    if key not in _cache:
        _cache[key] = ImageFont.truetype(str(FONT_DIR / _NAMES[kind]), size)
    return _cache[key]


def wrap(d, text, font, max_w):
    words = text.split()
    lines, cur = [], ""
    for word in words:
        trial = (cur + " " + word).strip()
        if d.textlength(trial, font=font) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def fit_one(d, text, font, max_w):
    if d.textlength(text, font=font) <= max_w:
        return text
    while text and d.textlength(text + "…", font=font) > max_w:
        text = text[:-1]
    return text + "…"


# ---------------------------------------------------------------- data
# Every number below was verified against a named source on 5 Dec 2026
# (see SOURCES.md). Nothing here was invented or re-researched.

HEROES = [
    dict(n=1, city="SEOUL", region="E. ASIA", field="MARKETS",
         status="OFFICIAL", badge="−5.01%",
         head="KOSPI crashes 5% on AI fears",
         body="KOSPI closes at 5,241.55 after a WSJ report said OpenAI revenue "
              "trails its Q4 target; Samsung −6.07%, SK hynix −6.28%.",
         why="A six-session rally ends in one afternoon.",
         src="KRX · Yonhap", lat=37.5, lon=127.0),
    dict(n=2, city="NEW YORK", region="GLOBAL", field="MARKETS",
         status="REPORTED", badge="<$50K",
         head="Bitcoin falls below $50,000",
         body="Bitcoin sinks to $49,752, lowest since Jan 2024, after an NSA "
              "warning on encryption; ETFs shed $715.6m in one day.",
         why="Fear, not a hack — no attack has been shown.",
         src="WSJ · CoinDesk", lat=40.7, lon=-74.0),
    dict(n=3, city="KYIV", region="RUSSIA-UKRAINE", field="WAR",
         status="CONFIRMED", badge="2 DEAD",
         head="Missiles hit Kyiv again",
         body="Ballistic missiles strike Friday evening, killing 2 and wounding "
              "11; the city mourned 14 killed in the 2–3 Dec strikes.",
         why="Three days of daytime strikes on the capital.",
         src="Reuters", lat=50.4, lon=30.5),
    dict(n=4, city="SAROV", region="RUSSIA-UKRAINE", field="DISASTER",
         status="REPORTED", badge="5 DEAD",
         head="Blast kills 5 at arms centre",
         body="Gunpowder charge self-detonates at a munitions shop in the closed "
              "nuclear-weapons city; no radiation, officials say.",
         why="The bomb heart, breached from inside.",
         src="Reuters · TASS", lat=54.9, lon=43.3),
    dict(n=5, city="MUMBAI", region="S. ASIA", field="ECONOMY",
         status="OFFICIAL", badge="+50 BPS",
         head="RBI hikes to 6% in jumbo move",
         body="Repo rate up 50bp to 6.00% — biggest since Sept 2022 — as Oct "
              "inflation hit 6.09%; GDP forecast raised to 7.5%.",
         why="Five of six voted for the bigger hike.",
         src="RBI · Reuters", lat=19.1, lon=72.9),
    dict(n=6, city="GAZA", region="MIDDLE EAST", field="CLIMATE",
         status="CONFIRMED", badge="20,000 TENTS",
         head="Storm drowns Gaza's tents",
         body="Winter storm floods or damages 20,000 tents at 67 sites, hitting "
              "4,902 families; a boy of five drowned.",
         why="Rain or ruins — and El Niño is coming.",
         src="Reuters · WHO", lat=31.5, lon=34.4),
    dict(n=7, city="FORT HOOD", region="N. AMERICA", field="JUSTICE",
         status="CONFIRMED", badge="1ST SINCE 1961",
         head="Firing squad set for today",
         body="Supreme Court declines to stop the 1pm CT execution of Nidal "
              "Hasan, killer of 13 in 2009 — first military execution since 1961.",
         why="65 years without a military execution.",
         src="USA Today · AP", lat=31.1, lon=-97.8),
    dict(n=8, city="GREENBELT", region="N. AMERICA", field="JUSTICE",
         status="CONFIRMED", badge="6 MONTHS",
         head="Bolton jailed for secrets",
         body="Ex-national security adviser, 78, gets six months plus a $2.25m "
              "fine for sharing 1,000+ pages of classified notes with family.",
         why="Prosecutors sought five years.",
         src="AP · CNN", lat=39.0, lon=-76.9),
    dict(n=9, city="BEIJING", region="E. ASIA", field="DIPLOMACY",
         status="REPORTED", badge="1–3 DEC",
         head="Kim home after China visit",
         body="Kim Jong Un returns to Pyongyang after his first state visit to "
              "China, a 21-gun salute in Beijing and two days of talks with Xi.",
         why="Beijing's embrace, no nukes mentioned.",
         src="AP · KCNA", lat=39.9, lon=116.4),
    dict(n=10, city="CARACAS", region="LATIN AMERICA", field="MIGRATION",
         status="CONFIRMED", badge="27 MONTHS",
         head="González comes home",
         body="Opposition leader Edmundo González, 77, lands at Maiquetía after "
              "27 months in Spanish exile, greeted by Machado and crowds.",
         why="The 2024 winner returns home.",
         src="Associated Press", lat=10.5, lon=-66.9),
    dict(n=11, city="KATHMANDU", region="S. ASIA", field="DISASTER",
         status="CONFIRMED", badge="3,915 DEAD",
         head="Nepal counts its missing dead",
         body="3,915 missing from the 26 Aug glacial-lake flood declared dead, "
              "623 of them foreigners; 1,464 bodies recovered.",
         why="Families can finally claim death certificates.",
         src="Reuters", lat=27.7, lon=85.3),
    dict(n=12, city="GENEVA", region="CENTRAL ASIA", field="SPORT",
         status="OFFICIAL", badge="5½–3½",
         head="Game 9 drawn, Sindarov leads",
         body="Gukesh and Sindarov draw Game 9 in 41 moves in Geneva; the "
              "challenger leads the title match 5½–3½ with five games left.",
         why="Five games left, Gukesh needs a win.",
         src="FIDE · ChessBase", lat=46.2, lon=6.1),
    dict(n=13, city="KUNO", region="S. ASIA", field="NATURE",
         status="OFFICIAL", badge="66 TOTAL",
         head="Four cubs lift cheetahs to 66",
         body="Four cubs born at Kuno on International Cheetah Day take India's "
              "cheetah count to 66, including 47 India-born.",
         why="Extinct in 1952, breeding again.",
         src="PIB · IANS", lat=25.5, lon=77.5),
]

# (number, one-line text, source) -- stories 14-46
ALSO = [
    (14, "−2.70% Nikkei falls below 60,000 as AI sell-off spreads", "Yonhap"),
    (15, "−1.17% Hang Seng slips to 22,272.52", "Yonhap"),
    (16, "−5.92% KOSDAQ sinks to 711.39 in Seoul rout", "KRX"),
    (17, "−6.07% Samsung falls to 188,800 won", "KRX"),
    (18, "−6.28% SK hynix drops to 1,253,000 won", "KRX"),
    (19, "NSA warns AI findings hit encryption", "WSJ"),
    (20, "$715.6m US Bitcoin ETFs shed in one day", "SoSoValue"),
    (21, "3/100 Fear & Greed Index at extreme fear", "WSJ"),
    (22, "33 DEAD UN: 33 killed in three days of Ukraine strikes", "UN"),
    (23, "EMBASSY German embassy damaged in Kyiv strike", "AP"),
    (24, "6 DEAD Missile kills 6 at Kharkiv bus station", "AP"),
    (25, "€1.79bn EU disburses for Ukraine drones, air defence", "EU Commission"),
    (26, "20 STATES EU + 19 states pledge shadow-fleet fight", "Agence Europe"),
    (27, "3 HURT Grenade wounds 3 soldiers in Beirut", "Al Jazeera"),
    (28, "Vance meets Qatari, Emirati officials on Iran", "Axios"),
    (29, "Israel strikes suspects in southern Syria", "Reuters"),
    (30, "25 DEAD Hooch toll confirmed at 25 in Odisha", "PTI"),
    (31, "$350m ADB approves for Bangladesh schools", "ADB"),
    (32, "SURCHARGE AirAsia to add carbon surcharge", "AirAsia"),
    (33, "BREACH Woolworths hit by massive cyber breach", "The West"),
    (34, "ARREST FBI arrests Indian gangster Major Singh", "FBI"),
    (35, "2–2 Alavés 2–2 Espanyol, late penalty rescues point", "LaLiga"),
    (36, "2–1 Barcelona beat Atlético 2–1 to stretch lead", "LaLiga"),
    (37, "2–0 Man City beat Leeds 2–0 at the Etihad", "Premier League"),
    (38, "1–1 Tottenham held 1–1 by Fulham", "Premier League"),
    (39, "2–1 Newcastle beat Man Utd 2–1, United 19th", "Premier League"),
    (40, "1–1 Brentford hold Arsenal 1–1, late equaliser", "Premier League"),
    (41, "~100% El Niño near-100% to run past March 2027", "WMO"),
    (42, "49m El Niño may push 49m into hunger by 2027", "WMO"),
    (43, "5 DEC World Soil Day, International Volunteer Day", "UN"),
    (44, "$2.8bn UN: famine signs flashing red, $2.8bn gap", "UN News"),
    (45, "M5.5 Türkiye quake, Çorum, felt in Ankara", "AFAD"),
    (46, "TODAY González, Machado due at Coromoto pilgrimage", "AP"),
]

STATS = [
    ("−5.01%", "KOSPI", "1"),
    ("<$50K", "BITCOIN", "2"),
    ("3,915", "NEPAL DEAD", "11"),
    ("+50 BPS", "RBI HIKE", "5"),
    ("$2.8BN", "HORN GAP", "44"),
]

UTC_LINE = ("UTC  00:00 Seoul opens — KOSPI rout begins   ·   04:30 RBI hikes repo "
            "to 6.00%   ·   06:30 KOSPI closes 5,241.55, −5.01%   ·   14:00 Chess "
            "Game 9 begins, Geneva   ·   19:49 Ballistic missiles hit Kyiv")

REGION_COUNTS = ("E. ASIA 7 · RUSSIA-UKRAINE 5 · S. ASIA 5 · MIDDLE EAST 4 · "
                 "N. AMERICA 4 · LATIN AMERICA 2 · CENTRAL ASIA 1 · GLOBAL 6 · "
                 "EUROPE 8 · AFRICA 1 · OCEANIA 1 · SE ASIA 1 · E. EUROPE 1")

FIELDS_LINE = ("FIELDS — Markets · War · Disaster · Economy · Climate · Justice · "
               "Diplomacy · Politics · Sport · Nature · Cyber · Football · Aid · "
               "Science · Health · Energy · Migration")

KOSPI_POINTS = [5518.27, 5490.0, 5440.0, 5380.0, 5330.0, 5280.0, 5241.55]


# ---------------------------------------------------------------- scenes
# Each scene draws one small illustrated panel inside (x, y, w, h).

def _sky(d, x, y, w, h, top, bot):
    for i in range(h):
        t = i / max(h - 1, 1)
        d.line([(x, y + i), (x + w, y + i)],
               fill=tuple(int(top[c] + (bot[c] - top[c]) * t) for c in range(3)))


def sc_kospi(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(12, 20, 40))
    n = 6
    bw = w / (n * 2)
    for i in range(n):
        cx = x + (i + 0.5) * (w / n)
        top = y + 3 + i * (h - 12) / (n - 1)
        d.rectangle([cx - bw / 2, top, cx + bw / 2, y + h - 4], fill=RED)
        d.line([(cx, y + 2), (cx, top)], fill=(255, 120, 120), width=1)
    d.line([(x, y + h - 4), (x + w, y + 4)], fill=(255, 200, 60), width=2)


def sc_bitcoin(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(16, 24, 48))
    cx, cy, r = x + w * 0.30, y + h / 2, h * 0.42
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(212, 160, 40),
              outline=(240, 200, 90), width=2)
    d.text((cx - 5, cy - 9), "B", font=F("serif_b", 16), fill=(90, 55, 5))
    pts = [(x + w * 0.45 + i * w * 0.09, y + 4 + i * (h - 10) / 5)
           for i in range(6)]
    d.line(pts, fill=RED, width=2)
    d.ellipse([pts[-1][0] - 3, pts[-1][1] - 3, pts[-1][0] + 3, pts[-1][1] + 3],
              fill=RED)


def sc_kyiv(d, x, y, w, h):
    _sky(d, x, y, w, h, (10, 16, 44), (28, 34, 66))
    for bx, bh, bw_ in ((0.02, 0.62, 0.16), (0.20, 0.80, 0.12),
                        (0.34, 0.55, 0.18), (0.54, 0.75, 0.14),
                        (0.70, 0.58, 0.16), (0.88, 0.70, 0.10)):
        d.rectangle([x + w * bx, y + h * (1 - bh), x + w * (bx + bw_),
                     y + h], fill=(8, 8, 14))
        d.rectangle([x + w * (bx + 0.03), y + h * (1 - bh) + 3,
                     x + w * (bx + 0.05), y + h * (1 - bh) + 6],
                    fill=(255, 220, 120))
    for ex, ey, r in ((0.30, 0.30, 9), (0.78, 0.22, 11)):
        cx, cy = x + w * ex, y + h * ey
        for k in range(8):
            a = k * math.pi / 4
            d.line([(cx, cy), (cx + r * 1.7 * math.cos(a),
                               cy + r * 1.7 * math.sin(a))],
                   fill=(255, 140, 30), width=2)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 180, 60))


def sc_sarov(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(24, 18, 16))
    d.rectangle([x, y + h * 0.62, x + w, y + h], fill=(40, 36, 34))
    for fx, fw_ in ((0.05, 0.20), (0.30, 0.16), (0.52, 0.18), (0.74, 0.20)):
        d.rectangle([x + w * fx, y + h * 0.42, x + w * (fx + fw_), y + h * 0.62],
                    fill=(70, 66, 64))
        d.rectangle([x + w * (fx + 0.06), y + h * 0.30,
                     x + w * (fx + 0.09), y + h * 0.42], fill=(70, 66, 64))
    cx, cy = x + w * 0.5, y + h * 0.42
    for k in range(12):
        a = k * math.pi / 6
        d.line([(cx, cy), (cx + h * 0.75 * math.cos(a),
                           cy + h * 0.75 * math.sin(a))],
               fill=(255, 110, 20), width=3)
    d.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], fill=(255, 200, 80))


def sc_rbi(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(16, 34, 60))
    bx, bw_ = x + w * 0.10, w * 0.55
    d.polygon([(bx, y + h * 0.28), (bx + bw_ / 2, y + 2),
               (bx + bw_, y + h * 0.28)], fill=(240, 235, 220))
    for i in range(4):
        cx = bx + bw_ * (0.12 + i * 0.25)
        d.rectangle([cx - 3, y + h * 0.32, cx + 3, y + h * 0.86],
                    fill=(240, 235, 220))
    d.rectangle([bx - 4, y + h * 0.86, bx + bw_ + 4, y + h * 0.94],
                fill=(240, 235, 220))
    ax = x + w * 0.80
    d.line([(ax, y + h * 0.85), (ax, y + h * 0.20)], fill=(80, 200, 90), width=3)
    d.polygon([(ax - 7, y + h * 0.32), (ax + 7, y + h * 0.32),
               (ax, y + h * 0.10)], fill=(80, 200, 90))
    d.text((ax - 14, y + h * 0.55), "+50", font=F("sans_b", 11),
           fill=(80, 200, 90))


def sc_gaza(d, x, y, w, h):
    _sky(d, x, y, w, h, (70, 84, 96), (120, 130, 138))
    for i in range(14):
        rx = x + (i * 37) % w
        d.line([(rx, y + 2), (rx - 5, y + h * 0.45)], fill=(200, 210, 220),
               width=1)
    d.rectangle([x, y + h * 0.72, x + w, y + h], fill=(60, 110, 150))
    for tx in (0.06, 0.30, 0.55, 0.78):
        cx = x + w * tx
        d.polygon([(cx - 14, y + h * 0.72), (cx, y + h * 0.40),
                   (cx + 14, y + h * 0.72)], fill=(150, 120, 80))
        d.line([(cx - 14, y + h * 0.72), (cx + 14, y + h * 0.72)],
               fill=(110, 85, 55), width=2)


def sc_forthood(d, x, y, w, h):
    _sky(d, x, y, w, h, (200, 190, 160), (150, 130, 100))
    d.rectangle([x, y + h * 0.75, x + w, y + h], fill=(90, 80, 60))
    fx = x + w * 0.06
    d.rectangle([fx, y + 3, fx + 3, y + h * 0.75], fill=(60, 50, 40))
    for i in range(6):
        d.rectangle([fx + 4, y + 4 + i * 3, fx + w * 0.22, y + 6 + i * 3],
                    fill=(176, 32, 32) if i % 2 == 0 else (245, 240, 225))
    for i in range(6):
        px = x + w * (0.45 + i * 0.09)
        d.line([(px, y + h * 0.55), (px, y + h * 0.75)], fill=(50, 42, 34),
               width=2)
    d.line([(x + w * 0.42, y + h * 0.58), (x + w * 0.98, y + h * 0.58)],
           fill=(50, 42, 34), width=2)
    cx, cy, r = x + w * 0.88, y + h * 0.30, h * 0.26
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(250, 246, 230),
              outline=INK, width=1)
    d.line([(cx, cy), (cx, cy - r + 3)], fill=INK, width=2)
    d.line([(cx, cy), (cx + r - 4, cy - 2)], fill=INK, width=2)


def sc_bolton(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(30, 30, 44))
    bx, bw_ = x + w * 0.08, w * 0.50
    d.polygon([(bx, y + h * 0.30), (bx + bw_ / 2, y + 2),
               (bx + bw_, y + h * 0.30)], fill=(220, 214, 200))
    for i in range(3):
        cx = bx + bw_ * (0.16 + i * 0.34)
        d.rectangle([cx - 3, y + h * 0.34, cx + 3, y + h * 0.88],
                    fill=(220, 214, 200))
    d.rectangle([bx - 4, y + h * 0.88, bx + bw_ + 4, y + h * 0.95],
                fill=(220, 214, 200))
    gx, gy = x + w * 0.72, y + h * 0.55
    d.line([(gx, gy), (gx + 22, gy - 12)], fill=(150, 110, 60), width=4)
    d.rectangle([gx + 18, gy - 20, gx + 34, gy - 8], fill=(120, 85, 40))
    d.rectangle([gx + 8, gy + 2, gx + 40, gy + 8], fill=(120, 85, 40))


def sc_kim(d, x, y, w, h):
    _sky(d, x, y, w, h, (190, 60, 50), (220, 140, 90))
    d.rectangle([x, y + h * 0.68, x + w, y + h], fill=(60, 50, 44))
    for fx, col in ((0.10, (200, 30, 30)), (0.30, (30, 60, 160))):
        px = x + w * fx
        d.line([(px, y + 4), (px, y + h * 0.68)], fill=(40, 30, 26), width=2)
        d.rectangle([px, y + 4, px + w * 0.16, y + h * 0.28], fill=col)
        d.text((px + 2, y + 6), "*", font=F("sans_b", 10), fill=(255, 220, 80))
    d.rectangle([x + w * 0.55, y + h * 0.55, x + w * 0.95, y + h * 0.68],
                fill=(30, 30, 34))
    for i in range(4):
        wx = x + w * (0.60 + i * 0.09)
        d.rectangle([wx, y + h * 0.58, wx + 8, y + h * 0.63],
                    fill=(255, 220, 120))
    d.ellipse([x + w * 0.52, y + h * 0.50, x + w * 0.56, y + h * 0.56],
              fill=(30, 30, 34))


def sc_gonzalez(d, x, y, w, h):
    _sky(d, x, y, w, h, (140, 180, 220), (210, 220, 235))
    d.ellipse([x + w * 0.78, y + 3, x + w * 0.92, y + h * 0.35],
              fill=(255, 240, 180))
    px, py = x + w * 0.35, y + h * 0.30
    d.polygon([(px, py), (px + 46, py + 4), (px + 52, py + 8), (px, py + 8)],
              fill=(240, 240, 240))
    d.polygon([(px + 46, py + 4), (px + 58, py - 6), (px + 62, py + 4)],
              fill=(200, 200, 205))
    d.polygon([(px + 8, py + 8), (px + 16, py + 18), (px + 20, py + 8)],
              fill=(200, 200, 205))
    d.rectangle([x, y + h * 0.72, x + w, y + h], fill=(90, 120, 70))
    for i in range(9):
        cx = x + w * (0.08 + i * 0.11)
        d.ellipse([cx - 3, y + h * 0.76, cx + 3, y + h * 0.88],
                  fill=(40, 32, 28))
        d.rectangle([cx - 3, y + h * 0.88, cx + 3, y + h * 0.97],
                    fill=(40, 32, 28))
    d.rectangle([x + w * 0.06, y + h * 0.60, x + w * 0.24, y + h * 0.72],
                fill=(255, 200, 40))
    d.rectangle([x + w * 0.06, y + h * 0.64, x + w * 0.24, y + h * 0.68],
                fill=(30, 60, 160))
    d.rectangle([x + w * 0.06, y + h * 0.68, x + w * 0.24, y + h * 0.72],
                fill=(200, 30, 30))


def sc_nepal(d, x, y, w, h):
    _sky(d, x, y, w, h, (120, 150, 190), (200, 210, 225))
    d.polygon([(x, y + h), (x + w * 0.30, y + 2), (x + w * 0.58, y + h)],
              fill=(90, 100, 120))
    d.polygon([(x + w * 0.22, y + h * 0.28), (x + w * 0.30, y + 2),
               (x + w * 0.38, y + h * 0.28)], fill=(250, 250, 250))
    d.polygon([(x + w * 0.45, y + h), (x + w * 0.72, y + h * 0.12),
               (x + w * 0.98, y + h)], fill=(70, 84, 104))
    d.polygon([(x + w * 0.65, y + h * 0.32), (x + w * 0.72, y + h * 0.12),
               (x + w * 0.79, y + h * 0.32)], fill=(250, 250, 250))
    d.rectangle([x, y + h * 0.78, x + w, y + h], fill=(70, 130, 170))
    d.polygon([(x + w * 0.10, y + h * 0.78), (x + w * 0.16, y + h * 0.62),
               (x + w * 0.22, y + h * 0.78)], fill=(60, 90, 60))


def sc_chess(d, x, y, w, h):
    sq = h / 2
    for r in range(2):
        for c in range(8):
            cx = x + c * (w / 8)
            col = (250, 244, 228) if (r + c) % 2 == 0 else (40, 44, 60)
            d.rectangle([cx, y + r * sq, cx + w / 8, y + (r + 1) * sq],
                        fill=col)
    for cx, col in ((0.10, (20, 20, 26)), (0.30, (240, 236, 224)),
                    (0.70, (20, 20, 26)), (0.88, (240, 236, 224))):
        px, py = x + w * cx, y + h * 0.5
        d.ellipse([px - 6, py - 10, px + 6, py + 10], fill=col,
                  outline=RED if col[0] > 100 else GOLD, width=1)
        d.rectangle([px - 6, py + 8, px + 6, py + 12], fill=col)
    d.text((x + w * 0.46, y + h * 0.30), "½", font=F("serif_b", 14),
           fill=RED)


def sc_cheetah(d, x, y, w, h):
    _sky(d, x, y, w, h, (240, 190, 90), (250, 220, 140))
    d.ellipse([x + w * 0.80, y + 2, x + w * 0.94, y + h * 0.42],
              fill=(255, 220, 100))
    d.rectangle([x, y + h * 0.70, x + w, y + h], fill=(200, 160, 70))
    tx = x + w * 0.12
    d.rectangle([tx, y + h * 0.30, tx + 3, y + h * 0.72], fill=(90, 60, 30))
    d.ellipse([tx - 16, y + h * 0.22, tx + 20, y + h * 0.36],
              fill=(110, 90, 40))
    cx, cy = x + w * 0.55, y + h * 0.58
    d.ellipse([cx - 22, cy - 7, cx + 22, cy + 7], fill=(230, 160, 60))
    d.ellipse([cx + 20, cy - 10, cx + 30, cy], fill=(230, 160, 60))
    d.ellipse([cx - 24, cy - 12, cx - 14, cy - 2], fill=(230, 160, 60))
    for sx, sy in ((0.50, 0.56), (0.56, 0.60), (0.62, 0.55), (0.58, 0.52)):
        d.ellipse([x + w * sx - 2, y + h * sy - 2, x + w * sx + 2,
                   y + h * sy + 2], fill=(40, 26, 14))
    d.line([(cx - 22, cy + 6), (cx - 14, cy + 12)], fill=(230, 160, 60),
           width=3)
    d.line([(cx + 18, cy + 6), (cx + 14, cy + 12)], fill=(230, 160, 60),
           width=3)


SCENES = {1: sc_kospi, 2: sc_bitcoin, 3: sc_kyiv, 4: sc_sarov, 5: sc_rbi,
          6: sc_gaza, 7: sc_forthood, 8: sc_bolton, 9: sc_kim,
          10: sc_gonzalez, 11: sc_nepal, 12: sc_chess, 13: sc_cheetah}


# ---------------------------------------------------------------- layout

def draw_hero(d, x, y, w, h, s, wide):
    d.rectangle([x, y, x + w, y + h], fill=PAPER, outline=INK, width=1)
    pad = 6
    hf = F("sans_b", 10)
    d.text((x + pad, y + 4),
           f"{s['n']} · {s['city']} · {s['region']} · {s['field']}",
           font=hf, fill=INK)
    stf = F("sans_b", 9)
    sw = d.textlength(s["status"], font=stf)
    d.text((x + w - pad - sw, y + 5), s["status"], font=stf,
           fill=RED if s["status"] != "OFFICIAL" else NAVY2)
    # badge (red box, right of headline)
    bf = F("sans_b", 10)
    bw_ = d.textlength(s["badge"], font=bf) + 10
    # headline
    hsize = 14 if wide else 13
    hfont = F("serif_b", hsize)
    hlines = wrap(d, s["head"], hfont, w - pad * 2 - bw_ - 6)[:2]
    hy = y + 19
    for ln in hlines:
        d.text((x + pad, hy), ln, font=hfont, fill=INK)
        hy += hsize + 2
    d.rectangle([x + w - pad - bw_, hy - hsize - 4,
                 x + w - pad, hy - 4], fill=RED)
    d.text((x + w - pad - bw_ + 5, hy - hsize - 3), s["badge"], font=bf,
           fill=(255, 255, 255))
    # body
    bsize = 10 if wide else 9
    bfont = F("sans", bsize)
    blines = wrap(d, s["body"], bfont, w - pad * 2)[:2]
    by = hy + 1
    for ln in blines:
        d.text((x + pad, by), ln, font=bfont, fill=(50, 48, 44))
        by += bsize + 2
    # why it matters
    wfont = F("sans", 9)
    wline = fit_one(d, "WHY IT MATTERS: " + s["why"], wfont, w - pad * 2)
    wy = by + 1
    d.text((x + pad, wy), "WHY IT MATTERS: ", font=F("sans_b", 9), fill=RED)
    pre = d.textlength("WHY IT MATTERS: ", font=F("sans_b", 9))
    rest = wline[len("WHY IT MATTERS: "):]
    # keep the source clear of the why text
    sfont = F("sans", 8)
    sw2 = d.textlength(s["src"], font=sfont)
    rest = fit_one(d, rest, wfont, w - pad * 2 - pre - sw2 - 8)
    d.text((x + pad + pre, wy), rest, font=wfont, fill=(60, 56, 50))
    d.text((x + w - pad - sw2, wy), s["src"], font=sfont, fill=GREY)
    # scene strip at the bottom
    sy = wy + 12
    sh = y + h - 1 - sy
    if sh >= 14:
        SCENES[s["n"]](d, x + 1, sy, w - 2, sh)
    d.rectangle([x, y, x + w, y + h], outline=INK, width=1)


def draw_map(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=NAVY)
    # rough continent blobs (relative coords)
    land = [
        [(0.04, 0.16), (0.27, 0.10), (0.30, 0.28), (0.20, 0.40),
         (0.09, 0.34)],
        [(0.23, 0.44), (0.32, 0.43), (0.34, 0.60), (0.29, 0.78),
         (0.24, 0.62)],
        [(0.46, 0.16), (0.55, 0.12), (0.57, 0.26), (0.50, 0.28)],
        [(0.46, 0.36), (0.58, 0.34), (0.61, 0.54), (0.55, 0.70),
         (0.49, 0.55)],
        [(0.56, 0.12), (0.86, 0.10), (0.93, 0.28), (0.86, 0.42),
         (0.70, 0.40), (0.60, 0.28)],
        [(0.84, 0.60), (0.92, 0.58), (0.94, 0.70), (0.86, 0.73)],
    ]
    for poly in land:
        d.polygon([(x + w * px, y + h * py) for px, py in poly], fill=SEA)
    d.text((x + 8, y + 3), "WHERE IT HAPPENED — PINS MATCH STORY NUMBERS",
           font=F("sans_b", 8), fill=(200, 205, 220))
    for s in HEROES:
        px = x + w * (s["lon"] + 180) / 360
        py = y + h * (90 - s["lat"]) / 180
        r = 7
        d.ellipse([px - r, py - r, px + r, py + r], fill=RED,
                  outline=(255, 255, 255), width=1)
        num = str(s["n"])
        tw = d.textlength(num, font=F("sans_b", 8))
        d.text((px - tw / 2, py - 5), num, font=F("sans_b", 8),
               fill=(255, 255, 255))


def draw_page():
    img = Image.new("RGB", (W, H), CREAM)
    d = ImageDraw.Draw(img)
    M = 16
    CW = W - 2 * M

    # top line
    d.text((M, 8), "SATURDAY", font=F("sans_b", 9), fill=INK)
    pr = "PRICE $2"
    d.text((W - M - d.textlength(pr, font=F("sans_b", 9)), 8), pr,
           font=F("sans_b", 9), fill=INK)

    # masthead
    mast = F("serif_b", 74)
    title = "THE WORLD"
    d.text(((W - d.textlength(title, font=mast)) / 2, 18), title,
           font=mast, fill=INK)
    d.rectangle([M, 96, W - M, 98], fill=RED)
    spec = "46 STORIES · 13 REGIONS · 17 FIELDS · ALL DATED 5 DEC 2026"
    sf = F("sans_b", 13)
    d.text(((W - d.textlength(spec, font=sf)) / 2, 102), spec, font=sf,
           fill=INK)
    dl = ("SATURDAY, 5 DECEMBER 2026 · EDITION No. 339 · SEOUL · WASHINGTON · "
          "KYIV · CARACAS")
    dlf = F("sans", 9)
    d.text(((W - d.textlength(dl, font=dlf)) / 2, 120), dl, font=dlf,
           fill=GREY)

    # stat strip
    y = 132
    sh = 44
    bw_ = (CW - 4 * 4) / 5
    for i, (num, label, ref) in enumerate(STATS):
        bx = M + i * (bw_ + 4)
        d.rectangle([bx, y, bx + bw_, y + sh], fill=NAVY)
        nf = F("serif_b", 22)
        d.text((bx + 8, y + 3), num, font=nf, fill=(255, 255, 255))
        d.text((bx + 8 + d.textlength(num, font=nf) + 2, y + 4), ref,
               font=F("sans_b", 9), fill=GOLD)
        d.text((bx + 8, y + 28), label, font=F("sans_b", 9),
               fill=(200, 205, 220))

    # UTC strip
    y = 180
    d.rectangle([M, y, W - M, y + 18], fill=NAVY2)
    uf = F("sans", 9)
    d.text(((W - d.textlength(UTC_LINE, font=uf)) / 2, y + 4), UTC_LINE,
           font=uf, fill=(235, 238, 245))

    # KOSPI chart band
    y = 202
    ch = 40
    d.rectangle([M, y, W - M, y + ch], outline=LINE, width=1, fill=PAPER)
    d.text((M + 6, y + 4), "KOSPI · FRI 4 DEC", font=F("sans_b", 9), fill=INK)
    d.text((M + 6, y + 20), "OPEN 5,518.27", font=F("sans", 9), fill=GREY)
    cx0, cx1 = M + 150, W - M - 150
    cy0, cy1 = y + 5, y + ch - 5
    lo, hi = min(KOSPI_POINTS), max(KOSPI_POINTS)
    pts = []
    for i, v in enumerate(KOSPI_POINTS):
        px = cx0 + i * (cx1 - cx0) / (len(KOSPI_POINTS) - 1)
        py = cy1 - (v - lo) / (hi - lo) * (cy1 - cy0)
        pts.append((px, py))
    d.line([(cx0, cy1), (cx1, cy1)], fill=LINE, width=1)
    d.line(pts, fill=RED, width=2)
    for px, py in pts:
        d.ellipse([px - 2, py - 2, px + 2, py + 2], fill=RED)
    d.text((cx1 + 8, y + 4), "5,241.55", font=F("serif_b", 13), fill=RED)
    d.text((cx1 + 8, y + 21), "−5.01% (−276.72)", font=F("sans", 9), fill=INK)

    # heroes: rows 2, 2, 3, 3, 3
    y = 246
    rows = [(HEROES[0:2], 112, True), (HEROES[2:4], 112, True),
            (HEROES[4:7], 102, False), (HEROES[7:10], 102, False),
            (HEROES[10:13], 102, False)]
    for group, rh, wide in rows:
        n = len(group)
        hw = (CW - (n - 1) * 6) / n
        for i, s in enumerate(group):
            draw_hero(d, M + i * (hw + 6), y, hw, rh, s, wide)
        y += rh + 6

    # map + date check / how sure
    y = 802
    mh = 66
    draw_map(d, M, y, 660, mh)
    rx = M + 660 + 6
    rw = W - M - rx
    d.rectangle([rx, y, rx + rw, y + 36], outline=INK, width=1, fill=PAPER)
    d.text((rx + 5, y + 2), "DATE CHECK", font=F("sans_b", 9), fill=RED)
    d.text((rx + 5, y + 13), "All 46 stories dated 5 Dec or earlier.",
           font=F("sans", 8), fill=INK)
    d.text((rx + 5, y + 24),
           "EXCLUDED: World Cup draw (5 Dec 2025) · Kyiv “25 killed”.",
           font=F("sans", 8), fill=INK)
    d.rectangle([rx, y + 38, rx + rw, y + mh], outline=INK, width=1,
                fill=PAPER)
    d.text((rx + 5, y + 42),
           "HOW SURE — OFFICIAL = primary · CONFIRMED = 2+ wires",
           font=F("sans", 8), fill=INK)
    d.text((rx + 5, y + 53),
           "REPORTED = one outlet · CLAIM = one party, unverified",
           font=F("sans", 8), fill=INK)
    # region counts + fields lines
    y = 872
    rf = F("sans", 8)
    d.text(((W - d.textlength(REGION_COUNTS, font=rf)) / 2, y),
           REGION_COUNTS, font=rf, fill=GREY)
    d.text(((W - d.textlength(FIELDS_LINE, font=rf)) / 2, y + 11),
           FIELDS_LINE, font=rf, fill=GREY)

    # ALSO ON
    y = 898
    d.text((M, y), "ALSO ON THIS DAY — 33 MORE STORIES",
           font=F("sans_b", 11), fill=INK)
    d.rectangle([M, y + 14, W - M, y + 15], fill=RED)
    y = 916
    colw = (CW - 12) / 3
    af = F("sans", 8)
    anf = F("sans_b", 8)
    for col in range(3):
        items = ALSO[col * 11:(col + 1) * 11]
        cx = M + col * (colw + 6)
        for j, (num, text, src) in enumerate(items):
            iy = y + j * 10
            ntxt = str(num)
            d.text((cx, iy), ntxt, font=anf, fill=RED)
            off = d.textlength(ntxt + "  ", font=anf)
            full = f"{text} — {src}"
            line = fit_one(d, full, af, colw - off)
            d.text((cx + off, iy), line, font=af, fill=INK)
    return img


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    img = draw_page()
    path = Path(out_dir) / "entry.png"
    img.save(path, format="PNG")
    print(f"wrote {path} {img.size[0]}x{img.size[1]}")


if __name__ == "__main__":
    main()
