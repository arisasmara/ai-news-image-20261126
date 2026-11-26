#!/usr/bin/env python3
"""Render the 26 November 2026 world-news broadsheet (1024x1024).

Fresh renderer written for the news-image-20261126 bounty: 3 heroes,
10 panels, 37 supporting stories, world map, DATE CHECK, certainty
legend, big-numbers strip and UTC timeline. Every story is numbered
1-50 with a white numeral inside a circle coloured by region; the
region key is one row under the date. No region text inside stories.
Deterministic: no clock, no randomness, no network.
"""
import hashlib
import os

from PIL import Image, ImageDraw, ImageFont

W, H = 1024, 1024
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "entry.png")

# ---- palette ----
PAPER = (245, 239, 227)
PAPER2 = (238, 231, 214)
INK = (27, 26, 23)
INK_SOFT = (74, 70, 62)
GOLD = (176, 141, 46)
GOLD_DARK = (140, 108, 28)
RULE = (201, 190, 165)
BAND = (31, 42, 54)
MAP_BG = (232, 224, 200)
MAP_LAND = (198, 188, 158)
MAP_LINE = (168, 156, 122)

# region colours (dark, distinct, readable at small size)
REGIONS = {
    "EUROPE": (31, 78, 121),
    "ASIA": (176, 58, 46),
    "MIDDLE EAST": (125, 60, 152),
    "AMERICAS": (30, 132, 73),
    "AFRICA": (156, 107, 15),
    "OCEANIA": (15, 118, 110),
}
REGION_ORDER = ["EUROPE", "ASIA", "MIDDLE EAST", "AMERICAS", "AFRICA", "OCEANIA"]
REGION_COUNTS = {"EUROPE": 19, "ASIA": 15, "MIDDLE EAST": 7,
                 "AMERICAS": 3, "AFRICA": 3, "OCEANIA": 3}

CHIP_FILL = {
    "CONFIRMED": (31, 78, 121),
    "OFFICIAL": (30, 132, 73),
    "REPORTED": (125, 60, 152),
    "CLAIM": (156, 107, 15),
    "PROPOSAL": (90, 88, 84),
}

FONT_DIR = "/usr/share/fonts/truetype/dejavu"


def f(path, size):
    return ImageFont.truetype(os.path.join(FONT_DIR, path), size)


F_DATE = f("DejaVuSerif-Bold.ttf", 40)
F_HEAD = f("DejaVuSans-Bold.ttf", 13)
F_HERO_HEAD = f("DejaVuSans-Bold.ttf", 17)
F_PANEL_HEAD = f("DejaVuSans-Bold.ttf", 13)
F_BODY = f("DejaVuSans.ttf", 12)
F_PANEL_BODY = f("DejaVuSans.ttf", 11)
F_WHY = f("DejaVuSans.ttf", 12)
F_WHY_B = f("DejaVuSans-Bold.ttf", 12)
F_SUP = f("DejaVuSans.ttf", 10)
F_SMALL = f("DejaVuSans.ttf", 11)
F_SMALL_B = f("DejaVuSans-Bold.ttf", 11)
F_TINY = f("DejaVuSans.ttf", 9)
F_TINY_B = f("DejaVuSans-Bold.ttf", 9)
F_CHIP = f("DejaVuSans-Bold.ttf", 9)
F_CHIP_S = f("DejaVuSans-Bold.ttf", 8)
F_NUM = f("DejaVuSans-Bold.ttf", 13)
F_NUM_S = f("DejaVuSans-Bold.ttf", 10)
F_KEY = f("DejaVuSans-Bold.ttf", 12)
F_STRIP = f("DejaVuSans-Bold.ttf", 13)
F_SEC = f("DejaVuSans-Bold.ttf", 15)
F_BOX = f("DejaVuSans-Bold.ttf", 12)


def wrap(d, text, font, max_w):
    """Greedy word wrap; returns list of lines that fit max_w."""
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if d.textlength(trial, font=font) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def draw_chip(d, x, y, text, font=F_CHIP):
    """Small certainty chip; returns its width."""
    w = int(d.textlength(text, font=font)) + 10
    h = font.size + 7
    d.rounded_rectangle([x, y, x + w, y + h], radius=3,
                        fill=CHIP_FILL.get(text, (90, 88, 84)))
    d.text((x + 5, y + 3), text, font=font, fill=(255, 255, 255))
    return w


def num_circle(d, cx, cy, r, n, region):
    """White numeral inside a solid region-coloured circle."""
    fill = REGIONS[region]
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill,
              outline=(255, 255, 255), width=2)
    font = F_NUM if r >= 13 else F_NUM_S
    t = str(n)
    tw = d.textlength(t, font=font)
    d.text((cx - tw / 2, cy - font.size / 2 - 1), t, font=font,
           fill=(255, 255, 255))


def star(d, cx, cy, r, fill):
    """Five-point star."""
    import math
    pts = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        rad = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    d.polygon(pts, fill=fill)


def burst(d, cx, cy, r, fill):
    """Eight-point explosion burst."""
    import math
    pts = []
    for i in range(16):
        ang = i * math.pi / 8
        rad = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    d.polygon(pts, fill=fill)


# ---------------------------------------------------------------- data
# (num, region, headline, description, certainty, scene)
HEROES = [
    (1, "EUROPE", "GRAIN SHIPS HIT OFF ODESA",
     "Overnight strikes hit two foreign cargo ships carrying 100,000+ "
     "tonnes of grain near Odesa; shipments have all but stopped since July.",
     "Strikes on grain ships escalate the war into the global food chain.",
     "CONFIRMED", "ship"),
    (2, "EUROPE", "EU FIGHTS OVER \u20ac1.6TN BUDGET",
     "Leaders meet in Brussels over a \u20ac1.582tn budget for 2028\u201334 "
     "and a \u20ac45bn Ukraine loan. Merz threatens a veto unless all 27 back it.",
     "The decision decides whether Ukraine stays funded in 2027.",
     "CONFIRMED", "eu"),
    (3, "MIDDLE EAST", "GAZA: MORE KILLED, 3RD NIGHT",
     "Overnight strikes hit Gaza for a third straight night, killing a "
     "Hamas-appointed deputy minister and his wife in Deir Al-Balah.",
     "A third night of strikes tests a fragile year-old ceasefire.",
     "CONFIRMED", "gaza"),
]

PANELS = [
    (4, "ASIA", "TAI PO: ONE YEAR ON",
     "Hong Kong marks a year since the Wang Fuk Court fire killed 168.",
     "CONFIRMED", "fire"),
    (5, "ASIA", "BOGOR MINE: 13 DEAD",
     "Flooded illegal gold mine: 13 dead, 13 missing in a 100m shaft.",
     "CONFIRMED", "mine"),
    (6, "ASIA", "ASIA REBOUNDS",
     "Tech leads the rebound. Nikkei +0.9%, Taiex +2.5%; US shut.",
     "CONFIRMED", "chart"),
    (7, "MIDDLE EAST", "BRENT $96.57",
     "Brent settles +2.1% at $96.57 on Gulf fears. No WTI settlement.",
     "CONFIRMED", "oil"),
    (8, "ASIA", "KIM: SPREAD TACTICAL NUKES",
     "Kim calls wider deployment of tactical nuclear weapons 'urgent'.",
     "CONFIRMED", "missile"),
    (9, "ASIA", "BANGLADESH GARMENT UNREST",
     "Police fire tear gas as workers block highways over 36% pay rise.",
     "CONFIRMED", "factory"),
    (10, "ASIA", "KOREA HIKES TO 3.25%",
     "Bank of Korea raises rates 25bp to 3.25% in a 5\u20132 vote.",
     "OFFICIAL", "bank"),
    (11, "ASIA", "BANGKOK REFINERY FIRE",
     "Blast at Bangchak refinery injures 7, four seriously; units shut.",
     "CONFIRMED", "refinery"),
    (12, "EUROPE", "UK\u2013EU DEAL PUBLISHED",
     "Food and emissions texts out; leavers within 10 years must pay.",
     "REPORTED", "flags"),
    (13, "AMERICAS", "THANKSGIVING STORM HITS EAST",
     "Heavy rain, 60mph winds, coastal flooding as 81.5m Americans travel.",
     "CONFIRMED", "storm"),
]

# (num, region, one-liner) — columns read down: 14-23, 24-33, 34-42, 43-50
SUPPORTING = [
    (14, "EUROPE", "Kremlin: Kyiv spreading war to Med, Baltics \u2014 'very dangerous'"),
    (15, "EUROPE", "Bulgaria backs only \u20ac20bn civilian part of EU loan"),
    (16, "EUROPE", "Lukoil co-founder: retreat driven by politics, not choice"),
    (17, "EUROPE", "Russian missiles, 113 drones hit Kyiv overnight; 7 hurt"),
    (18, "EUROPE", "Drones hit Kryvyi Rih, Pavlohrad; power, heat disrupted"),
    (19, "EUROPE", "German consumer mood \u221230.2 for Dec, still deeply gloomy"),
    (20, "EUROPE", "BoE: 1m homeowners face +\u00a3200/mo mortgage bills in 2027"),
    (21, "EUROPE", "BBC: German boat dealer supplied 29% of Channel crossings"),
    (22, "EUROPE", "UK net migration 77,000 \u2014 lowest since 1997 ex-pandemic"),
    (23, "EUROPE", "Norse Atlantic grounds all flights, eyes bankruptcy"),
    (24, "EUROPE", "Tanker Med Emre sinks off Ibiza; 17 saved, 1 dead"),
    (25, "EUROPE", "Sinner out of Australian Open after knee surgery"),
    (26, "AFRICA", "Congo Ebola passes 12,021 cases, 5,904 dead"),
    (27, "AFRICA", "DRC summons Uganda envoy over Muhoozi's rebel post"),
    (28, "AFRICA", "Rwanda central bank hikes rates 75bp"),
    (29, "OCEANIA", "Flinders Island bushfire razes 6+ homes, 14,000 ha burnt"),
    (30, "OCEANIA", "Australia set to miss 2035 emissions target: only \u221248%"),
    (31, "OCEANIA", "Australia capex +12.2%, biggest since 2011, data centres"),
    (32, "MIDDLE EAST", "Abu Dhabi mandates calorie labels on menus from Jun 2027"),
    (33, "MIDDLE EAST", "Saudi intercepts 2 Houthi missiles bound for Riyadh"),
    (34, "MIDDLE EAST", "Six Iranian women sentenced to death over Jan protests"),
    (35, "ASIA", "Saudi, Turkish FMs in Islamabad to activate Makkah Pact"),
    (36, "AMERICAS", "Nvidia halts AI server shipments to 4 SE Asian nations"),
    (37, "ASIA", "Consumer crusader Wang Hai stranded in South Korea"),
    (38, "ASIA", "Congress sues Meta in India over Gandhi post removals"),
    (39, "ASIA", "US chip curbs slow China's AI race; Z.AI flagship delayed"),
    (40, "ASIA", "Fitch: chip curbs to slow Asia data-centre investment"),
    (41, "ASIA", "India asks Netflix to block Pakistani serial in India"),
    (42, "ASIA", "Asian govts answer US tariff plan; Taiwan holds at 15%"),
    (43, "ASIA", "Kim Do-yeong wins 2nd KBO MVP, youngest ever at 23"),
    (44, "EUROPE", "Europe +1.8% \u2014 STOXX 636.98 as tariff fears ease"),
    (45, "MIDDLE EAST", "2 Italians killed in Kuwait drone strike \u2014 Tehran denies"),
    (46, "MIDDLE EAST", "Katz: disarm Hamas or 1m Gazans displaced south"),
    (47, "EUROPE", "ECB minutes: December hike now ~93% priced in"),
    (48, "EUROPE", "Plze\u0148 thrash Benfica 4\u20130; Milan comeback, Bournemouth perfect"),
    (49, "AMERICAS", "Bears stun Lions 39\u201335 on final-seconds Thanksgiving TD"),
    (50, "EUROPE", "Germany foils Cologne synagogue bomb plot; 2 Iraqis held"),
]

BIG_NUMBERS = [
    ("168", "TAI PO DEAD"),
    ("13", "BOGOR DEAD"),
    ("12,021", "EBOLA CASES"),
    ("$96.57", "BRENT"),
    ("636.98", "STOXX 600"),
    ("77,000", "UK NET MIGRATION"),
]

UTC_POINTS = (
    "03:47 Saudi intercept \u00b7 07:00 GfK released \u00b7 07:31 Bogor update \u00b7 "
    "07:45 Bangkok fire \u00b7 12:30 ECB minutes \u00b7 evening: Kuwait strike, "
    "Katz threat \u00b7 night: Europa League, Bears\u2013Lions"
)

DATE_CHECK = (
    "All 50 stories verified as 26 Nov 2026 events. Item 38's filing is "
    "dated 25 Nov; its 26 Nov news is the Reuters report and the protests. "
    "OUT: Samara refineries + Savasleyka airbase (25 Nov) \u00b7 Macy's parade "
    "delay announced (25 Nov) \u00b7 Trump on US Q3 GDP 4.3% (25 Nov) \u00b7 EU "
    "summit day-2 conclusions (27 Nov) \u00b7 Cowboys\u2013Eagles, Bills\u2013Chiefs "
    "(not final) \u00b7 Tokyo CPI (released after sweep)."
)

CERTAINTY = (
    "CONFIRMED = fact certain \u00b7 OFFICIAL = official statement \u00b7 "
    "REPORTED = confirmed by named outlets \u00b7 CLAIM = one side's claim, "
    "unverified \u00b7 PROPOSAL = announced plan, not yet done"
)

SOURCES = (
    "Sources: Reuters \u00b7 AP \u00b7 BBC \u00b7 AFP \u00b7 FT \u00b7 Yonhap \u00b7 "
    "AAP/ABC \u00b7 ABS \u00b7 ONS \u00b7 BoK \u00b7 BoE \u00b7 ECB \u00b7 UEFA \u00b7 "
    "h.ua \u00b7 SCMP \u00b7 Morningstar/Dow Jones \u00b7 NPR/WHRO \u00b7 PA \u00b7 "
    "The Times \u00b7 Financial News \u00b7 WSJ \u00b7 ARN News \u00b7 Xinhua \u00b7 "
    "Guardian \u00b7 Korea JoongAng Daily \u00b7 CNN \u00b7 dpa \u00b7 CBS \u00b7 The Edge"
)

# ---------------------------------------------------------------- scenes
def scene(d, box, kind):
    """Flat illustration inside box (x0, y0, x1, y1). Simple shapes only."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    if kind == "ship":
        d.rectangle(box, fill=(24, 48, 74))
        d.rectangle([x0, y0 + h * 0.62, x1, y1], fill=(16, 32, 52))
        d.rectangle([x0 + w * 0.18, y0 + h * 0.42, x0 + w * 0.62, y0 + h * 0.62],
                    fill=(90, 96, 104))
        d.rectangle([x0 + w * 0.24, y0 + h * 0.30, x0 + w * 0.34, y0 + h * 0.42],
                    fill=(120, 126, 134))
        for i in range(3):
            d.rectangle([x0 + w * (0.22 + i * 0.13), y0 + h * 0.47,
                         x0 + w * (0.30 + i * 0.13), y0 + h * 0.57],
                        fill=(214, 164, 60))
        burst(d, x0 + w * 0.80, y0 + h * 0.30, 13, (232, 126, 40))
        burst(d, x0 + w * 0.68, y0 + h * 0.20, 7, (244, 180, 60))
        for i in range(4):
            d.line([x0 + w * 0.08, y0 + h * (0.70 + i * 0.08),
                    x1 - w * 0.08, y0 + h * (0.70 + i * 0.08)],
                   fill=(70, 110, 150), width=1)
    elif kind == "eu":
        d.rectangle(box, fill=(31, 78, 121))
        import math
        for i in range(12):
            ang = -math.pi / 2 + i * math.pi / 6
            star(d, x0 + w / 2 + 0.34 * w * math.cos(ang),
                 y0 + h / 2 + 0.34 * h * math.sin(ang), 5, (232, 193, 90))
        t = "\u20ac1.6TN"
        tw = d.textlength(t, font=F_STRIP)
        d.text((x0 + (w - tw) / 2, y0 + h / 2 - 9), t, font=F_STRIP,
               fill=(255, 255, 255))
    elif kind == "gaza":
        d.rectangle(box, fill=(22, 28, 44))
        d.ellipse([x0 + w * 0.78, y0 + h * 0.10, x0 + w * 0.78 + 16,
                   y0 + h * 0.10 + 16], fill=(232, 220, 170))
        d.rectangle([x0 + w * 0.06, y0 + h * 0.55, x0 + w * 0.30, y1],
                    fill=(12, 15, 24))
        d.rectangle([x0 + w * 0.34, y0 + h * 0.40, x0 + w * 0.58, y1],
                    fill=(16, 20, 32))
        d.rectangle([x0 + w * 0.62, y0 + h * 0.62, x0 + w * 0.84, y1],
                    fill=(12, 15, 24))
        for bx, by in [(0.12, 0.62), (0.18, 0.72), (0.42, 0.50), (0.48, 0.62),
                       (0.68, 0.70)]:
            d.rectangle([x0 + w * bx, y0 + h * by, x0 + w * bx + 5,
                         y0 + h * by + 7], fill=(232, 193, 90))
        burst(d, x0 + w * 0.46, y0 + h * 0.34, 10, (232, 126, 40))
        d.ellipse([x0 + w * 0.40, y0 + h * 0.14, x0 + w * 0.40 + 22,
                   y0 + h * 0.14 + 12], fill=(120, 120, 125))
        d.ellipse([x0 + w * 0.47, y0 + h * 0.06, x0 + w * 0.47 + 16,
                   y0 + h * 0.06 + 10], fill=(120, 120, 125))
    elif kind == "fire":
        d.rectangle(box, fill=(52, 44, 38))
        d.rectangle([x0 + w * 0.14, y0 + h * 0.30, x0 + w * 0.86, y1],
                    fill=(96, 84, 70))
        for r in range(3):
            for c in range(5):
                d.rectangle([x0 + w * (0.20 + c * 0.13), y0 + h * (0.38 + r * 0.20),
                             x0 + w * (0.28 + c * 0.13), y0 + h * (0.50 + r * 0.20)],
                            fill=(232, 193, 90) if (r + c) % 3 else (60, 52, 44))
        d.polygon([(x0 + w * 0.50, y0 + h * 0.02), (x0 + w * 0.60, y0 + h * 0.22),
                   (x0 + w * 0.55, y0 + h * 0.30), (x0 + w * 0.45, y0 + h * 0.30),
                   (x0 + w * 0.40, y0 + h * 0.22)], fill=(232, 126, 40))
        d.ellipse([x0 + w * 0.66, y0 + h * 0.06, x0 + w * 0.66 + 20,
                   y0 + h * 0.06 + 12], fill=(150, 145, 135))
    elif kind == "mine":
        d.rectangle(box, fill=(122, 90, 58))
        d.rectangle([x0, y0, x1, y0 + h * 0.28], fill=(70, 90, 110))
        d.polygon([(x0 + w * 0.30, y0 + h * 0.28), (x0 + w * 0.55, y0 + h * 0.28),
                   (x0 + w * 0.75, y1), (x0 + w * 0.50, y1)], fill=(40, 28, 18))
        d.rectangle([x0 + w * 0.30, y0 + h * 0.28, x0 + w * 0.55, y0 + h * 0.36],
                    fill=(60, 44, 28))
        for i in range(3):
            d.arc([x0 + w * (0.55 + i * 0.14), y0 + h * 0.78,
                   x0 + w * (0.69 + i * 0.14), y0 + h * 0.98],
                  start=180, end=360, fill=(90, 140, 190), width=2)
        d.rectangle([x0 + w * 0.08, y0 + h * 0.10, x0 + w * 0.20, y0 + h * 0.24],
                    fill=(232, 193, 90))
    elif kind == "chart":
        d.rectangle(box, fill=(28, 52, 44))
        for i in range(1, 4):
            d.line([x0, y0 + h * i / 4, x1, y0 + h * i / 4],
                   fill=(60, 90, 78), width=1)
        pts = [(x0 + w * 0.06, y0 + h * 0.78), (x0 + w * 0.22, y0 + h * 0.66),
               (x0 + w * 0.34, y0 + h * 0.72), (x0 + w * 0.50, y0 + h * 0.50),
               (x0 + w * 0.66, y0 + h * 0.55), (x0 + w * 0.82, y0 + h * 0.30),
               (x0 + w * 0.94, y0 + h * 0.18)]
        d.line(pts, fill=(96, 220, 140), width=3, joint="curve")
        d.polygon([(pts[-1][0], pts[-1][1]), (pts[-1][0] - 8, pts[-1][1] + 2),
                   (pts[-1][0] - 2, pts[-1][1] + 8)], fill=(96, 220, 140))
        for cx, cy, ch in [(0.14, 0.70, 10), (0.30, 0.62, 8), (0.58, 0.46, 12)]:
            d.rectangle([x0 + w * cx - 3, y0 + h * cy, x0 + w * cx + 3,
                         y0 + h * cy + ch], fill=(150, 200, 170))
    elif kind == "oil":
        d.rectangle(box, fill=(38, 38, 44))
        d.rounded_rectangle([x0 + w * 0.30, y0 + h * 0.34, x0 + w * 0.70, y1 - 4],
                            radius=4, fill=(16, 16, 18))
        d.rectangle([x0 + w * 0.30, y0 + h * 0.46, x0 + w * 0.70, y0 + h * 0.50],
                    fill=(60, 60, 66))
        t = "$"
        tw = d.textlength(t, font=F_STRIP)
        d.text((x0 + (w - tw) / 2, y0 + h * 0.58), t, font=F_STRIP,
               fill=(232, 193, 90))
        d.polygon([(x0 + w * 0.50, y0 + h * 0.04), (x0 + w * 0.58, y0 + h * 0.22),
                   (x0 + w * 0.54, y0 + h * 0.32), (x0 + w * 0.46, y0 + h * 0.32),
                   (x0 + w * 0.42, y0 + h * 0.22)], fill=(232, 126, 40))
        d.line([x0 + w * 0.84, y0 + h * 0.70, x0 + w * 0.84, y0 + h * 0.30],
               fill=(96, 220, 140), width=3)
        d.polygon([(x0 + w * 0.84, y0 + h * 0.22), (x0 + w * 0.78, y0 + h * 0.34),
                   (x0 + w * 0.90, y0 + h * 0.34)], fill=(96, 220, 140))
    elif kind == "missile":
        d.rectangle(box, fill=(26, 32, 52))
        for sx, sy in [(0.12, 0.18), (0.30, 0.10), (0.70, 0.14), (0.88, 0.30),
                       (0.55, 0.08)]:
            star(d, x0 + w * sx, y0 + h * sy, 3, (255, 255, 255))
        d.polygon([(x0 + w * 0.62, y0 + h * 0.18), (x0 + w * 0.72, y0 + h * 0.30),
                   (x0 + w * 0.50, y0 + h * 0.52), (x0 + w * 0.40, y0 + h * 0.40)],
                  fill=(190, 195, 200))
        d.polygon([(x0 + w * 0.50, y0 + h * 0.52), (x0 + w * 0.40, y0 + h * 0.40),
                   (x0 + w * 0.30, y0 + h * 0.50)], fill=(140, 145, 150))
        burst(d, x0 + w * 0.34, y0 + h * 0.58, 9, (232, 126, 40))
        d.ellipse([x0 + w * 0.78, y0 + h * 0.66, x0 + w * 0.78 + 22,
                   y0 + h * 0.66 + 13], fill=(200, 200, 205))
    elif kind == "factory":
        d.rectangle(box, fill=(64, 74, 84))
        d.rectangle([x0 + w * 0.10, y0 + h * 0.55, x0 + w * 0.90, y1],
                    fill=(40, 46, 54))
        d.polygon([(x0 + w * 0.10, y0 + h * 0.55), (x0 + w * 0.25, y0 + h * 0.35),
                   (x0 + w * 0.40, y0 + h * 0.55), (x0 + w * 0.55, y0 + h * 0.35),
                   (x0 + w * 0.70, y0 + h * 0.55), (x0 + w * 0.90, y0 + h * 0.55)],
                  fill=(40, 46, 54))
        d.rectangle([x0 + w * 0.76, y0 + h * 0.12, x0 + w * 0.84, y0 + h * 0.55],
                    fill=(52, 58, 66))
        d.ellipse([x0 + w * 0.74, y0 + h * 0.02, x0 + w * 0.74 + 16,
                   y0 + h * 0.02 + 10], fill=(180, 180, 185))
        d.ellipse([x0 + w * 0.80, y0 - 2, x0 + w * 0.80 + 12,
                   y0 + h * 0.08], fill=(180, 180, 185))
        for i in range(3):
            d.rectangle([x0 + w * (0.20 + i * 0.22), y0 + h * 0.68,
                         x0 + w * (0.28 + i * 0.22), y0 + h * 0.84],
                        fill=(232, 193, 90))
    elif kind == "bank":
        d.rectangle(box, fill=(52, 68, 88))
        d.polygon([(x0 + w * 0.14, y0 + h * 0.42), (x0 + w * 0.50, y0 + h * 0.14),
                   (x0 + w * 0.86, y0 + h * 0.42)], fill=(232, 193, 90))
        for i in range(3):
            d.rectangle([x0 + w * (0.22 + i * 0.24), y0 + h * 0.46,
                         x0 + w * (0.30 + i * 0.24), y1 - 6], fill=(235, 235, 235))
        d.rectangle([x0 + w * 0.10, y1 - 6, x0 + w * 0.90, y1], fill=(232, 193, 90))
        d.line([x0 + w * 0.84, y0 + h * 0.70, x0 + w * 0.84, y0 + h * 0.30],
               fill=(96, 220, 140), width=3)
        d.polygon([(x0 + w * 0.84, y0 + h * 0.22), (x0 + w * 0.78, y0 + h * 0.34),
                   (x0 + w * 0.90, y0 + h * 0.34)], fill=(96, 220, 140))
    elif kind == "refinery":
        d.rectangle(box, fill=(56, 50, 46))
        d.rectangle([x0 + w * 0.12, y0 + h * 0.40, x0 + w * 0.26, y1],
                    fill=(80, 76, 70))
        d.rectangle([x0 + w * 0.30, y0 + h * 0.55, x0 + w * 0.44, y1],
                    fill=(80, 76, 70))
        d.rectangle([x0 + w * 0.52, y0 + h * 0.30, x0 + w * 0.62, y1],
                    fill=(96, 92, 86))
        d.rectangle([x0 + w * 0.68, y0 + h * 0.50, x0 + w * 0.88, y1],
                    fill=(80, 76, 70))
        d.polygon([(x0 + w * 0.57, y0 + h * 0.06), (x0 + w * 0.64, y0 + h * 0.24),
                   (x0 + w * 0.60, y0 + h * 0.30), (x0 + w * 0.54, y0 + h * 0.30),
                   (x0 + w * 0.50, y0 + h * 0.24)], fill=(232, 126, 40))
        d.ellipse([x0 + w * 0.66, y0 + h * 0.10, x0 + w * 0.66 + 18,
                   y0 + h * 0.10 + 11], fill=(150, 145, 135))
        d.ellipse([x0 + w * 0.74, y0 + h * 0.02, x0 + w * 0.74 + 14,
                   y0 + h * 0.02 + 9], fill=(150, 145, 135))
    elif kind == "flags":
        d.rectangle([x0, y0, x0 + w / 2, y1], fill=(31, 78, 121))
        d.rectangle([x0, y0 + h * 0.42, x0 + w / 2, y0 + h * 0.58],
                    fill=(255, 255, 255))
        d.rectangle([x0 + w * 0.20, y0, x0 + w * 0.30, y1], fill=(255, 255, 255))
        d.rectangle([x0, y0 + h * 0.46, x0 + w / 2, y0 + h * 0.54],
                    fill=(200, 40, 40))
        d.rectangle([x0 + w * 0.225, y0, x0 + w * 0.275, y1], fill=(200, 40, 40))
        d.rectangle([x0 + w / 2, y0, x1, y1], fill=(31, 78, 121))
        import math
        for i in range(8):
            ang = -math.pi / 2 + i * math.pi / 4
            star(d, x0 + w * 0.75 + 0.16 * w * math.cos(ang),
                 y0 + h / 2 + 0.16 * h * math.sin(ang), 4, (232, 193, 90))
    elif kind == "storm":
        d.rectangle(box, fill=(74, 88, 104))
        d.ellipse([x0 + w * 0.08, y0 + h * 0.10, x0 + w * 0.42, y0 + h * 0.42],
                  fill=(52, 60, 72))
        d.ellipse([x0 + w * 0.34, y0 + h * 0.04, x0 + w * 0.72, y0 + h * 0.38],
                  fill=(64, 74, 88))
        d.ellipse([x0 + w * 0.62, y0 + h * 0.14, x0 + w * 0.94, y0 + h * 0.44],
                  fill=(52, 60, 72))
        for i in range(5):
            d.line([x0 + w * (0.16 + i * 0.16), y0 + h * 0.58,
                    x0 + w * (0.12 + i * 0.16), y0 + h * 0.82],
                   fill=(150, 180, 210), width=2)
        d.polygon([(x0 + w * 0.52, y0 + h * 0.46), (x0 + w * 0.44, y0 + h * 0.70),
                   (x0 + w * 0.52, y0 + h * 0.70), (x0 + w * 0.46, y0 + h * 0.94),
                   (x0 + w * 0.62, y0 + h * 0.62), (x0 + w * 0.54, y0 + h * 0.62)],
                  fill=(232, 193, 90))


# ---------------------------------------------------------------- map
CONTINENTS = [
    # North America
    [(-168, 66), (-150, 70), (-135, 69), (-125, 71), (-112, 68), (-95, 69),
     (-85, 66), (-82, 70), (-76, 62), (-68, 58), (-60, 52), (-55, 47),
     (-65, 44), (-70, 42), (-74, 39), (-76, 35), (-80, 32), (-81, 26),
     (-84, 30), (-90, 21), (-97, 26), (-105, 20), (-110, 23), (-114, 28),
     (-120, 34), (-124, 40), (-125, 49), (-132, 56), (-148, 60), (-162, 58)],
    # South America
    [(-79, 9), (-72, 12), (-64, 11), (-58, 7), (-52, 4), (-50, 0),
     (-44, -3), (-35, -8), (-38, -15), (-41, -22), (-48, -27), (-54, -34),
     (-62, -41), (-68, -50), (-70, -54), (-73, -48), (-72, -38), (-71, -28),
     (-72, -18), (-77, -12), (-80, -5), (-81, 1)],
    # Eurasia (single polygon: Europe + Asia, so no seam where they meet)
    [(-9, 37), (-9, 43), (-2, 49), (-5, 50), (0, 51), (4, 53), (8, 57),
     (11, 58), (13, 56), (18, 55), (21, 55), (25, 59), (28, 60), (30, 63),
     (33, 65), (38, 68), (45, 68), (55, 69), (65, 69), (70, 72), (80, 73),
     (90, 75), (100, 76), (110, 76), (120, 74), (130, 72), (140, 72),
     (150, 71), (160, 69), (170, 67), (178, 65), (173, 63), (164, 60),
     (158, 53), (156, 51), (150, 59), (143, 52), (141, 47), (140, 41),
     (137, 36), (133, 34), (129, 33), (127, 35), (126, 39), (122, 39),
     (121, 35), (120, 31), (118, 25), (113, 22), (109, 20), (108, 13),
     (106, 10), (104, 9), (101, 7), (99, 8), (98, 12), (96, 15), (93, 18),
     (91, 22), (88, 22), (85, 20), (81, 16), (78, 9), (76, 10), (74, 14),
     (72, 20), (69, 22), (66, 25), (62, 25), (58, 25), (55, 26), (52, 27),
     (50, 29), (48, 30), (47, 29), (49, 27), (51, 25), (54, 24), (57, 23),
     (59, 21), (58, 19), (55, 17), (52, 15), (48, 14), (45, 13), (43, 12),
     (41, 14), (40, 17), (39, 20), (38, 23), (37, 26), (36, 28), (35, 29),
     (36, 31), (36, 33), (36, 36), (33, 36), (30, 36), (27, 37), (24, 36),
     (22, 37), (21, 39), (19, 41), (16, 39), (15, 38), (16, 40), (14, 42),
     (12, 44), (9, 44), (7, 44), (4, 43), (1, 41), (-1, 38), (-3, 36),
     (-6, 36), (-9, 37)],
    # Africa
    [(-17, 15), (-16, 21), (-15, 27), (-10, 31), (-5, 35), (3, 37),
     (10, 37), (19, 32), (25, 32), (32, 31), (35, 28), (37, 24), (38, 20),
     (40, 15), (43, 11), (48, 11), (51, 12), (48, 6), (44, 0), (41, -4),
     (40, -10), (36, -18), (33, -26), (29, -32), (26, -34), (19, -35),
     (16, -29), (14, -22), (12, -16), (12, -8), (9, 4), (-8, 4), (-13, 8),
     (-16, 12)],
    [(113, -22), (114, -28), (115, -32), (117, -35), (122, -34), (127, -32),
     (132, -32), (135, -35), (137, -35), (139, -37), (142, -39), (145, -38),
     (147, -39), (150, -37), (153, -32), (153, -27), (151, -24), (148, -20),
     (146, -19), (142, -15), (142, -11), (137, -12), (135, -14), (132, -12),
     (130, -13), (126, -14), (123, -17), (118, -20), (114, -22)],
    # Japan
    [(130, 31), (133, 34), (137, 35), (139, 38), (141, 40), (143, 42),
     (141, 44), (139, 42), (137, 38), (133, 35), (131, 33)],
    # Indonesia / PNG
    [(95, 5), (98, 3), (102, -2), (106, -6), (110, -7), (114, -8),
     (118, -9), (122, -10), (126, -9), (130, -8), (132, -4), (136, -3),
     (140, -4), (141, -8), (138, -8), (134, -5), (130, -2), (126, 1),
     (122, 1), (119, 0), (115, 2), (110, 1), (105, -3), (100, 0), (97, 4)],
    # Philippines
    [(120, 18), (122, 18), (122, 14), (124, 11), (123, 9), (121, 7),
     (120, 10), (120, 14)],
    # New Zealand
    [(167, -45), (170, -43), (173, -41), (175, -38), (177, -38), (174, -41),
     (171, -43), (168, -46)],
    # UK
    [(-5, 50), (-3, 53), (-5, 56), (-3, 58), (-1, 57), (1, 52), (0, 51),
     (-3, 50)],
    # Madagascar
    [(44, -16), (47, -15), (50, -16), (49, -20), (47, -24), (45, -25),
     (44, -20)],
]

# story -> (lon, lat) for map pins
PINS = {
    1: (30.7, 46.5), 2: (4.4, 50.8), 3: (34.5, 31.5), 4: (114.2, 22.3),
    5: (106.8, -6.6), 6: (139.7, 35.7), 7: (50.1, 26.6), 8: (125.8, 39.0),
    9: (90.4, 23.8), 10: (127.0, 37.5), 11: (100.5, 13.8), 12: (-0.1, 51.5),
    13: (-74.0, 40.7), 14: (37.6, 55.8), 15: (23.3, 42.7), 16: (39.5, 54.5),
    17: (30.5, 50.5), 18: (33.4, 47.9), 19: (13.4, 52.5), 20: (-2.0, 51.0),
    21: (7.6, 51.7), 22: (1.5, 52.3), 23: (10.8, 59.9), 24: (1.4, 39.0),
    25: (145.0, -37.8), 26: (15.0, -4.0), 27: (18.0, -2.0), 28: (30.1, -1.9),
    29: (148.0, -40.0), 30: (149.1, -35.3), 31: (151.5, -34.0),
    32: (54.4, 24.5), 33: (46.7, 24.6), 34: (51.4, 35.7), 35: (73.1, 33.7),
    36: (103.8, 1.4), 37: (129.0, 36.0), 38: (77.2, 28.6), 39: (116.4, 39.9),
    40: (105.0, 3.0), 41: (79.0, 27.0), 42: (114.0, 38.0), 43: (125.0, 39.0),
    44: (8.7, 50.1), 45: (48.0, 29.4), 46: (36.0, 30.5), 47: (10.0, 49.0),
    48: (13.4, 49.7), 49: (-87.6, 41.9), 50: (7.0, 50.9),
}

STORY_REGION = {n: r for n, r, *_ in HEROES + PANELS}
STORY_REGION.update({n: r for n, r, _ in SUPPORTING})

# ---------------------------------------------------------------- layout
def draw_header(d):
    cx, cy, r = 40, 33, 23
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=GOLD_DARK, width=2,
              fill=(232, 224, 200))
    d.ellipse([cx - 10, cy - r + 3, cx + 10, cy + r - 3], outline=GOLD_DARK,
              width=1)
    d.line([cx - r, cy, cx + r, cy], fill=GOLD_DARK, width=1)
    d.line([cx, cy - r, cx, cy + r], fill=GOLD_DARK, width=1)
    d.text((72, 12), "26 NOVEMBER 2026", font=F_DATE, fill=INK)
    rt = "ONE DAY OF WORLD NEWS \u00b7 50 STORIES"
    d.text((1008 - d.textlength(rt, font=F_SMALL_B), 18), rt,
           font=F_SMALL_B, fill=INK_SOFT)
    rt2 = "THURSDAY"
    d.text((1008 - d.textlength(rt2, font=F_SMALL), 36), rt2,
           font=F_SMALL, fill=INK_SOFT)


def draw_key(d):
    labels = [(r, "%s %d" % (r, REGION_COUNTS[r])) for r in REGION_ORDER]
    raws = [d.textlength(t, font=F_KEY) + 30 for _, t in labels]
    avail = 992 - 4 * 5
    scale = avail / sum(raws)
    widths = [max(60, int(w * scale)) for w in raws]
    widths[-1] += 992 - (sum(widths) + 20)
    x = 16
    for (region, text), wdt in zip(labels, widths):
        d.rectangle([x, 60, x + wdt, 80], fill=REGIONS[region])
        tw = d.textlength(text, font=F_KEY)
        d.text((x + (wdt - tw) / 2, 66), text, font=F_KEY,
               fill=(255, 255, 255))
        x += wdt + 4


def draw_strip(d):
    d.rectangle([16, 84, 1008, 104], fill=BAND)
    total = 0
    for num, lab in BIG_NUMBERS:
        total += d.textlength(num, font=F_STRIP)
        total += d.textlength(" " + lab, font=F_SMALL_B)
    total += d.textlength("  \u00b7  ", font=F_SMALL_B) * (len(BIG_NUMBERS) - 1)
    x = (W - total) / 2
    y = 88
    for i, (num, lab) in enumerate(BIG_NUMBERS):
        if i:
            d.text((x, y + 1), "  \u00b7  ", font=F_SMALL_B, fill=GOLD)
            x += d.textlength("  \u00b7  ", font=F_SMALL_B)
        d.text((x, y), num, font=F_STRIP, fill=(255, 255, 255))
        x += d.textlength(num, font=F_STRIP)
        d.text((x, y + 1), " " + lab, font=F_SMALL_B, fill=(232, 193, 90))
        x += d.textlength(" " + lab, font=F_SMALL_B)


def draw_hero(d, x, num, region, head, desc, why, cert, kind):
    y0, w = 108, 320
    d.rectangle([x, y0, x + w, 292], outline=RULE, width=1,
                fill=(255, 255, 255))
    scene(d, (x, y0, x + w, y0 + 60), kind)
    num_circle(d, x + 22, y0 + 30, 14, num, region)
    cw = int(d.textlength(cert, font=F_CHIP)) + 10
    draw_chip(d, x + w - cw - 6, y0 + 6, cert)
    yy = 172
    for ln in wrap(d, head, F_HERO_HEAD, w - 20)[:2]:
        d.text((x + 10, yy), ln, font=F_HERO_HEAD, fill=INK)
        yy += 20
    yy = 214
    for ln in wrap(d, desc, F_PANEL_BODY, w - 20)[:3]:
        d.text((x + 10, yy), ln, font=F_PANEL_BODY, fill=INK_SOFT)
        yy += 14
    prefix = "WHY: "
    pw = d.textlength(prefix, font=F_WHY_B)
    yy = 258
    for i, ln in enumerate(wrap(d, why, F_WHY, w - 20 - pw)[:2]):
        if i == 0:
            d.text((x + 10, yy), prefix, font=F_WHY_B, fill=GOLD_DARK)
            d.text((x + 10 + pw, yy), ln, font=F_WHY, fill=INK_SOFT)
        else:
            d.text((x + 10, yy), ln, font=F_WHY, fill=INK_SOFT)
        yy += 13


def draw_panel(d, x, y0, num, region, head, desc, cert, kind):
    w, h = 192, 128
    d.rectangle([x, y0, x + w, y0 + h], outline=RULE, width=1,
                fill=(255, 255, 255))
    scene(d, (x, y0, x + w, y0 + 42), kind)
    num_circle(d, x + 17, y0 + 21, 12, num, region)
    cw = int(d.textlength(cert, font=F_CHIP_S)) + 10
    draw_chip(d, x + w - cw - 4, y0 + 4, cert, font=F_CHIP_S)
    yy = y0 + 46
    for ln in wrap(d, head, F_PANEL_HEAD, w - 20)[:2]:
        d.text((x + 10, yy), ln, font=F_PANEL_HEAD, fill=INK)
        yy += 15
    yy = y0 + 78
    for ln in wrap(d, desc, F_PANEL_BODY, w - 20)[:3]:
        d.text((x + 10, yy), ln, font=F_PANEL_BODY, fill=INK_SOFT)
        yy += 12.5


def draw_also(d):
    d.text((16, 560), "ALSO ON THURSDAY 26 NOVEMBER", font=F_SEC, fill=INK)
    rt = "37 MORE STORIES \u00b7 6 REGIONS"
    d.text((1008 - d.textlength(rt, font=F_SMALL), 563), rt,
           font=F_SMALL, fill=INK_SOFT)
    col_x = [16, 264, 512, 760]
    groups = [SUPPORTING[0:10], SUPPORTING[10:20], SUPPORTING[20:29],
              SUPPORTING[29:37]]
    for gx, grp in zip(col_x, groups):
        for i, (n, region, text) in enumerate(grp):
            sy = 578 + i * 23
            num_circle(d, gx + 8, sy + 9, 8, n, region)
            yy = sy
            for ln in wrap(d, text, F_SUP, 224)[:2]:
                d.text((gx + 20, yy), ln, font=F_SUP, fill=INK)
                yy += 11.5


def draw_utc(d):
    d.rectangle([16, 812, 1008, 836], fill=PAPER2)
    label = "THE DAY IN UTC  "
    lw = d.textlength(label, font=F_SMALL_B)
    d.text((20, 818), label, font=F_SMALL_B, fill=GOLD_DARK)
    yy = 814
    for ln in wrap(d, UTC_POINTS, F_SUP, 992 - lw - 12)[:2]:
        d.text((20 + lw + 4, yy), ln, font=F_SUP, fill=INK_SOFT)
        yy += 11


def draw_bottom(d):
    d.text((16, 842), "WHERE IT HAPPENED", font=F_BOX, fill=INK)
    mx0, my0, mx1, my1 = 16, 860, 512, 994
    d.rectangle([mx0, my0, mx1, my1], fill=MAP_BG, outline=RULE, width=1)

    def px(lon):
        return mx0 + (lon + 170) / 360.0 * (mx1 - mx0)

    def py(lat):
        return my0 + (80 - lat) / 138.0 * (my1 - my0)

    for cont in CONTINENTS:
        pts = [(px(lon), py(lat)) for lon, lat in cont]
        d.polygon(pts, fill=MAP_LAND, outline=MAP_LINE)
    for n in range(14, 51):
        lon, lat = PINS[n]
        r = 3
        d.ellipse([px(lon) - r, py(lat) - r, px(lon) + r, py(lat) + r],
                  fill=REGIONS[STORY_REGION[n]], outline=(255, 255, 255),
                  width=1)
    for n in range(1, 14):
        lon, lat = PINS[n]
        # nudge two pins that would overlap (Brussels/London ~4 deg apart)
        dx, dy = {2: (3.0, 0.8), 12: (-3.0, 0.8)}.get(n, (0.0, 0.0))
        cx, cy, r = px(lon + dx), py(lat + dy), 8
        d.ellipse([cx - r, cy - r, cx + r, cy + r],
                  fill=REGIONS[STORY_REGION[n]], outline=(255, 255, 255),
                  width=1)
        t = str(n)
        tw = d.textlength(t, font=F_NUM_S)
        d.text((cx - tw / 2, cy - 5), t, font=F_NUM_S, fill=(255, 255, 255))
    # date check box
    d.rectangle([524, 840, 1008, 1000], outline=RULE, width=1, fill=PAPER2)
    x = 534
    wdt = 1008 - 534 - 10
    d.text((x, 846), "DATE CHECK", font=F_BOX, fill=INK)
    yy = 862
    for ln in wrap(d, DATE_CHECK, F_SUP, wdt):
        d.text((x, yy), ln, font=F_SUP, fill=INK_SOFT)
        yy += 12.5
    yy += 4
    d.text((x, yy), "CERTAINTY", font=F_SMALL_B, fill=INK)
    yy += 14
    for ln in wrap(d, CERTAINTY, F_SUP, wdt):
        d.text((x, yy), ln, font=F_SUP, fill=INK_SOFT)
        yy += 12.5


def draw_sources(d):
    f8 = f("DejaVuSans.ttf", 8)
    for i, line in enumerate(SOURCES_LINES):
        tw = d.textlength(line, font=f8)
        d.text(((W - tw) / 2, 1003 + i * 10), line, font=f8, fill=INK_SOFT)


SOURCES_LINES = (
    "Sources: Reuters \u00b7 AP \u00b7 BBC \u00b7 AFP \u00b7 FT \u00b7 Yonhap \u00b7 "
    "AAP/ABC \u00b7 ABS \u00b7 ONS \u00b7 BoK \u00b7 BoE \u00b7 ECB \u00b7 UEFA \u00b7 "
    "h.ua \u00b7 SCMP \u00b7 Morningstar/Dow Jones \u00b7 NPR/WHRO \u00b7 PA \u00b7 "
    "The Times \u00b7 Financial News",
    "WSJ \u00b7 ARN News \u00b7 Xinhua \u00b7 Guardian \u00b7 Korea JoongAng Daily "
    "\u00b7 CNN \u00b7 dpa \u00b7 CBS \u00b7 The Edge",
)


def build():
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    draw_header(d)
    draw_key(d)
    draw_strip(d)
    for i, (n, region, head, desc, why, cert, kind) in enumerate(HEROES):
        draw_hero(d, 16 + i * 336, n, region, head, desc, why, cert, kind)
    for i, (n, region, head, desc, cert, kind) in enumerate(PANELS[:5]):
        draw_panel(d, 16 + i * 200, 296, n, region, head, desc, cert, kind)
    for i, (n, region, head, desc, cert, kind) in enumerate(PANELS[5:]):
        draw_panel(d, 16 + i * 200, 428, n, region, head, desc, cert, kind)
    draw_also(d)
    draw_utc(d)
    draw_bottom(d)
    draw_sources(d)
    img.save(OUT, format="PNG")
    data = open(OUT, "rb").read()
    print("sha256:", hashlib.sha256(data).hexdigest())
    print("bytes:", len(data))
    print("size:", img.size)


if __name__ == "__main__":
    build()
