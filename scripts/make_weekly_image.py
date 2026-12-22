#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
make_weekly_image.py -- genereerib skene.info nadalapildi(d) (metal-pool).

Loeb data/data.json, filtreerib tuleva E-P nadala Eesti uritused + reliisid,
renderdab 1080x1350 JPG(d) saidi varvipaletiga, logo nurgas juhuslikus variandis.

MITU PILTI (IG karussell): kui koik kirjed uhele pildile ei mahu, tehakse
jargmised lehed samas stiilis: nadal-<kuupaev>.jpg, nadal-<kuupaev>-2.jpg jne
(kuni MAX_PAGES lehte; Instagrami karusselli piir on 10 slaidi).
Lehekyljenumber (nt 2/3) kuvatakse alapealkirja real, kui lehti on >1.

Kasutus:
  python scripts/make_weekly_image.py                      # tulev E-P nadal
  python scripts/make_weekly_image.py --date 2026-07-13    # ref-kuupaev (test)
  python scripts/make_weekly_image.py --from 2026-07-13 --days 7
  python scripts/make_weekly_image.py --data data/data.json --out postitused/x.jpg

Reeglid (vt PROJEKT.md):
  - Ainult Eesti: c in {Tallinn, Tartu, mujal}. Rahvusvahelised jaavad valja.
  - Hinda EI leiutata: kui 'hind' puudub, jaetakse hinnarida ara.
  - Mahupiir lehe kohta: kuni MAX_ROWS kirjet; ulejaak -> jargmine leht.
    Kui ka MAX_PAGES lehte ei mahuta koike (ebatoenaoline), viimasele lehele
    rida "+N veel skene.info-s".
"""
import argparse, json, os, random, re, sys, datetime as dt

try:
    from PIL import Image, ImageDraw, ImageFont, ImageChops, ImageOps
except ImportError:
    sys.exit("Vajalik: pip install pillow")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (EESTI, CAT_ORDER, interleave_cats, parse_d, event_span, this_and_next_week,
                    in_window, today_local, in_scope, is_release, next_start, band_rida,
                    order_for_output, nadala_pealkiri)

# ---- palett (index.html :root) ----
PABER      = (0xF3, 0xF0, 0xE7)
TINT       = (0x1A, 0x1A, 0x1A)
HALL       = (0x5A, 0x56, 0x4C)
JOON       = (0x8F, 0x8A, 0x7C)
TELLISKIVI = (0x93, 0x39, 0x2C)   # kontsert
PLOOM      = (0x4E, 0x42, 0x75)   # klubi
SINEP      = (0xA8, 0x81, 0x1F)   # festival
PAATINA    = (0x2C, 0x5B, 0x54)   # reliis / merch

TYPE_COLOR = {"kontsert": TELLISKIVI, "festival": SINEP, "klubi": PLOOM,
              "reliis": PAATINA, "merch": PAATINA}
TYPE_LABEL = {"kontsert": "KONTSERT", "festival": "FESTIVAL", "klubi": "KLUBI",
              "reliis": "UUS RELIIS", "merch": "MERCH"}
# kategooria (alamdomeen) varvid + sildid — VARV eristab kategooriat karussellis
CAT_COLOR = {"metal": (0x93,0x39,0x2C), "rap": (0x2E,0x5E,0xAA), "klubi": (0x6E,0x45,0xA8)}
CAT_LABEL_IMG = {"metal":"METAL","rap":"RAP","klubi":"KLUBI"}

# ---- tume plakatipea (saidi paise umberdisain 08.2026, commit 3066137) ----
# Saidi paises on zanrisonad METAL / RAP / KLUBI pealkirjana tumedal tindil:
# esindatud kategooriad heledas tunnusvarvis, ulejaanud tuhmid. Sama loogika ka
# uudiskirjas (make_weekly_email.py CAT_BRIGHT / CAT_DIM) -- hoia neid koos.
HDRMUTED   = (0xA6, 0xA1, 0x92)
CAT_BRIGHT = {"metal": (0xD9, 0x6A, 0x52), "rap": (0x6E, 0x9B, 0xE0), "klubi": (0xA8, 0x7F, 0xE8)}
CAT_DIM    = {"metal": (0x70, 0x3E, 0x33), "rap": (0x40, 0x54, 0x73), "klubi": (0x5A, 0x47, 0x77)}
CAT_WORD   = {"metal": "METAL", "rap": "RAP", "klubi": "KLUBI"}   # brandisonad = saidil
KUUD_GEN = {1:"jaanuar",2:"veebruar",3:"marts",4:"aprill",5:"mai",6:"juuni",
            7:"juuli",8:"august",9:"september",10:"oktoober",11:"november",12:"detsember"}

W, H = 1080, 1350
MARGIN = 64
MAX_ROWS = 7
MAX_PAGES = 10   # Instagrami karusselli piir

X_DATE = MARGIN
X_BODY = MARGIN + 148
X_END = W - MARGIN
BODY_W = X_END - X_BODY

def _font(cands, size):
    for p in cands:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()

SANS_B = ["C:/Windows/Fonts/arialbd.ttf",
          "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
          "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
          "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
SANS_R = ["C:/Windows/Fonts/arial.ttf",
          "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
          "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
          "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
MONO_R = ["C:/Windows/Fonts/consola.ttf",
          "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
          "/usr/share/fonts/truetype/liberation2/LiberationMono-Regular.ttf"]
MONO_B = ["C:/Windows/Fonts/consolab.ttf",
          "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
          "/usr/share/fonts/truetype/liberation2/LiberationMono-Bold.ttf"]

# ---- ekraanifont (brand 09.2026): Anton zanrisonade ja suure pealkirja jaoks ----
# Anton on korgem/kitsam kui Arial Bold samal px-suurusel, seega kasutame eri
# suurust nii, et suurtahtede korgus (font.getbbox("METAL")) jaab endisega
# vorreldavaks. Kui Anton-faili ei leita, langeb tagasi Arial Boldile ENDISES
# suuruses (mitte Antoni suuruses), et fallback ei jaaks liiga vaikeseks.
ANTON_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "assets", "fonts", "Anton-Regular.ttf")

def _display_font(anton_size, fallback_size):
    if os.path.exists(ANTON_PATH):
        try:
            return ImageFont.truetype(ANTON_PATH, anton_size)
        except Exception:
            pass
    return _font(SANS_B, fallback_size)

def load_fonts():
    return {"eyebrow": _font(MONO_R, 24), "h1": _font(SANS_B, 80),
            "gword": _display_font(46, 54), "kicker": _font(MONO_R, 20),
            "kicker_b": _font(MONO_B, 20), "h2": _display_font(31, 38),
            "sub": _font(MONO_R, 26), "date": _font(MONO_B, 38),
            "wday": _font(MONO_R, 19), "tag": _font(MONO_B, 18),
            "title": _font(SANS_B, 35), "title_s": _font(SANS_B, 29),
            "bands": _font(MONO_R, 22), "venue": _font(SANS_B, 24),
            "price": _font(MONO_B, 22), "foot_b": _font(SANS_B, 29),
            "foot_r": _font(MONO_R, 21), "more": _font(SANS_B, 29)}

def wrap(draw, text, font, maxw, max_lines):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= maxw:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
            if len(lines) == max_lines:
                break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    lines = lines[:max_lines]
    if lines and draw.textlength(lines[-1], font=font) > maxw:
        s = lines[-1]
        while s and draw.textlength(s + "...", font=font) > maxw:
            s = s[:-1]
        lines[-1] = s + "..."
    return lines

def ellip(draw, text, font, maxw):
    if draw.textlength(text, font=font) <= maxw:
        return text
    while text and draw.textlength(text + "...", font=font) > maxw:
        text = text[:-1]
    return text + "..."

# Hinnarea eraldajad: koma AINULT siis, kui sellele ei jargne kohe number.
# ⚠ 04.09.2026 parandus: vana kood lõikas '45,10€ / 54,50€ (VIP)' -> '45', sest
# koma oli tingimusteta eraldaja ja eesti hinnas on koma KUMNENDKOHT.
_HIND_SEP = re.compile(r"\s*(?:;|—|/|,(?!\d)|\s-\s)\s*")
_HIND_SULUD = re.compile(r"\s*\([^)]*\)")
# Hinnamark tuki seest: '25€', '45,10€', '30 EUR', 'CHF 129.50', '7.77 eur'
_HIND_MARK = re.compile(
    r"(?:(?:CHF|EUR|USD)\s*)?\d+(?:[.,]\d+)?\s*(?:€|\bEUR\b|\beur\b|\$|\bUSD\b)?",
    re.IGNORECASE)


def price_text(e):
    """Hind pildile: KOIK 'praegu' hinnad kaldkriipsuga, verbose 'mark' jaetakse valja.

    - `hind.mark` (pikk seletus) ei joua pildile kunagi.
    - `praegu` tukeldatakse eraldajate järgi ja pannakse tagasi kokku " / "-ga,
      nii et koik hinnaklassid jaavad nahtavaks (Silveri otsus 04.09.2026).
    - Sulgudes tapsustused ('(VIP)', '(2 paeva)') visatakse ara -- rida peab mahtuma.
    - Kumnendkoma jaab alles: '45,10€ / 54,50€ (VIP)' -> '45,10€ / 54,50€'.
    - Vahemik uhe stringina ('15–20€') ei ole eraldaja, jaab terveks.
    - MITME hinna korral kooritakse igast tukist selgitav sona maha
      ('15€ eelmuuk' -> '15€'), sest hinnareale on ainult pool rida ruumi ja
      muidu lookaks `ellip()` rea "..."-ga pooleli. UHE hinna korral jaab
      tekst puutumata ('kontsert tasuta', 'eelmuuk -50%').
    """
    h = e.get("hind")
    if not h:
        return None
    raw = (h.get("praegu") or "").strip()
    if not raw:
        return None

    osad = []
    for tykk in _HIND_SEP.split(raw):
        tykk = _HIND_SULUD.sub("", tykk).strip(" .;,")
        if tykk and tykk not in osad:      # dubleerivad hinnaklassid kokku
            osad.append(tykk)

    if len(osad) > 1:                       # mitu hinda -> hoia rida luhike
        lyhi = []
        for tykk in osad:
            m = _HIND_MARK.search(tykk)
            t = m.group(0).strip() if (m and any(c.isdigit() for c in m.group(0))) else tykk
            if t and t not in lyhi:
                lyhi.append(t)
        osad = lyhi

    p = " / ".join(osad) if osad else raw

    if h.get("kuni") and h.get("jargmine"):
        return f"{p} → {h['jargmine']}"
    return p

# ---- lehe geomeetria (jagatud mootmise ja renderdamise vahel) ----
# Paise umberdisain 08.2026: tume plakatipea (0..HEAD_H) + heledal pealkirjarida.
# NB MAHT: vana paise kork oli TOP=300 / START_Y=308 ja lehele mahtus 6 kirjet.
# Uus pais on TAHTLIKULT kokku surutud nii, et START_Y jaab <= 300 -- vastasel
# juhul mahub lehele 5 kirjet ja karussell laheb pikemaks (35 kirjet: 6 -> 7 slaidi).
# Kui muudad allolevaid arve, kontrolli ule, mitu lehte tuleb.
FOOT_H = 120
HEAD_H = 176          # tumeda plakatipea korgus
LOGO_XY = (MARGIN, 38)
LOGO_SIZE = 100
GWORD_X = MARGIN + LOGO_SIZE + 28
GWORD_Y = 40
KICKER_Y = 110
H2_Y = HEAD_H + 28    # "TULEVAD URITUSED"
SUB_Y = H2_Y + 48     # kuupaevavahemik . kirjete arv . lehekulg
TOP = SUB_Y + 40
START_Y = TOP + 8
ROW_LIMIT = (H - FOOT_H) - 16

# 05.11.2026 (Silver): plaadikaas / plakat pisipildina rea paremas servas
THUMB = 116
THUMB_GAP = 22
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_THUMBS = {}

def thumb(e):
    """Kirje pisipilt (ruut THUMB px) voi None. Allikas: kirje `img` (pildid/*.webp)."""
    p = e.get("img")
    if not p:
        return None
    sub = {"rap": "rap", "klubi": "klubi"}.get(e.get("_cat"), "")   # alamsaitide pildid/
    p = os.path.join(sub, p) if sub else p
    if p not in _THUMBS:
        try:
            im = Image.open(os.path.join(REPO_ROOT, p)).convert("RGB")
            w, h = im.size
            s = min(w, h)
            im = im.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s))
            _THUMBS[p] = im.resize((THUMB, THUMB), Image.LANCZOS)
        except Exception:
            _THUMBS[p] = None
    return _THUMBS[p]

def body_w(e):
    return BODY_W - (THUMB + THUMB_GAP if thumb(e) is not None else 0)

def measure(d, fonts, e):
    """Uhe kirje rea korgus + ettearvutatud kujundus (font, pealkirjaread, bandid)."""
    tf = fonts["title"] if len(e.get("n", "")) < 40 else fonts["title_s"]
    tlines = wrap(d, e.get("n", ""), tf, body_w(e), 2)
    br = band_rida(e)   # 05.11.2026: pealkirjas olevat bandi ei korrata
    bands = " · ".join(br) if br is not None else e.get("a", "")
    h = 30 + len(tlines) * (tf.size + 3)
    if bands:
        h += fonts["bands"].size + 8
    h += fonts["venue"].size + 6
    if thumb(e) is not None:
        h = max(h, THUMB + 4)
    return max(h, 70) + 16, tf, tlines, bands

def paginate(d, fonts, entries, start_first=None):
    """Jaga kirjed lehtedeks: igal lehel kuni MAX_ROWS kirjet, mis korguselt mahuvad.

    start_first: 1. lehe (kaane) ridade algus-y, kui see erineb START_Y-st --
    kaanel on tume konks korgem kui tavaline pais, seega mahub sinna vahem ridu."""
    pages, cur, used = [], [], 0
    start = START_Y if start_first is None else start_first
    for e in entries:
        rh, tf, tlines, bands = measure(d, fonts, e)
        if cur and (len(cur) >= MAX_ROWS or start + used + rh > ROW_LIMIT):
            pages.append(cur)
            cur, used = [], 0
            start = START_Y
        cur.append([e, rh, tf, tlines, bands])
        used += rh
    if cur:
        pages.append(cur)
    return pages

def pick_logo(logo_dir):
    # Brand 09.2026: uus logo, 10 valmiskarvitud variandiga (nadal-1..nadal-10),
    # kleebitakse AS-IS (ei tindita) -- juhuslik varvivalik tuli saidi paisest siia.
    variants = [f"nadal-{i}" for i in range(1, 11)]
    random.shuffle(variants)
    for v in variants:
        p = os.path.join(logo_dir, f"{v}.png")
        if os.path.exists(p):
            return p
    return None

# NB brand 09.2026: allolev tint_logo() ei ole enam kasutuses (uus nadal-*.png
# logo kleebitakse as-is, vt pick_logo() + render_page()). Jaetud alles vana
# v1..v10 logo jaoks, kuni juht otsustab need failid kustutada.
def tint_logo(path, size, colour):
    """Varvib logo TINDI umber antud varvi ja teeb tausta labipaistvaks.

    Logofailid on must tint labipaistval (v10 puhul heledal) taustal -- tumedal
    plakatipeal oleksid nad nahtamatud. Mask = tindi tugevus (tume piksel ->
    tugev mask) KORRUTATUD algse alfaga, nii et tootavad molemat sorti failid."""
    im = Image.open(path).convert("RGBA")
    r, g, b, a = im.split()
    ink = ImageOps.invert(Image.merge("RGB", (r, g, b)).convert("L"))
    mask = ImageChops.multiply(ink, a)
    out = Image.new("RGBA", im.size, colour + (0,))
    out.putalpha(mask)
    return out.resize((size, size), Image.LANCZOS)

def render_page(rows, ws, we, total_n, page_no, n_pages, logo_path, out_path,
                fonts, overflow=0, cats_present=None, kaas=None, viimane=False):
    """Uks karusselli slaid. kaas={n_ev,n_rel,cats,veel} -> 1. slaid: tume konks
    (arv + kuupaevad) ja kohe esimesed kirjed. viimane=True -> jaluses uudiskirja kutse."""
    img = Image.new("RGB", (W, H), PABER)
    d = ImageDraw.Draw(img)

    # ---- tume plakatipea (saidi kujundus) ----
    cats_present = set(cats_present or CAT_ORDER)
    d.rectangle([0, 0, W, COVER_HEAD_H if kaas else HEAD_H], fill=TINT)

    # logo vasakule; uus logo on juba valmiskarvitud (nadal-*.png), kleebitakse
    # AS-IS (ei tindita) -- sama variant koigil lehtedel
    if logo_path:
        logo = Image.open(logo_path).convert("RGBA").resize((LOGO_SIZE, LOGO_SIZE), Image.LANCZOS)
        img.paste(logo, LOGO_XY, logo)

    # zanrisonad pealkirjana: esindatud kategooriad heledad, ulejaanud tuhmid
    gx = GWORD_X
    for c in CAT_ORDER:
        col = (CAT_BRIGHT if c in cats_present else CAT_DIM)[c]
        d.text((gx, GWORD_Y), CAT_WORD[c], font=fonts["gword"], fill=col)
        gx += d.textlength(CAT_WORD[c], font=fonts["gword"]) + 26

    # kicker: SKENE.INFO heledalt, ulejaanu tuhmilt (sama rida mis saidil)
    kx = GWORD_X
    d.text((kx, KICKER_Y), "SKENE.INFO", font=fonts["kicker_b"], fill=PABER)
    kx += d.textlength("SKENE.INFO", font=fonts["kicker_b"])
    d.text((kx, KICKER_Y), "  ▪  Eesti UG-muusika ühest kohast",
           font=fonts["kicker"], fill=HDRMUTED)

    # ---- pealkirjarida heledal (kaanel selle asemel tume konks) ----
    if kaas:
        row_start = COVER_START_Y
        riba = teade_pilt(TEADE)
        if riba:      # valmispilt tuleb KOHE paise alla, konks (arv, kuupaevad) nihkub allapoole
            img.paste(riba, (0, HEAD_H))
        _cover_hook(d, fonts, kaas, ws, we, dy=riba.height + RIBA_VAHE if riba else 0)
        if TEADE and not riba:
            _draw_teade(d, fonts, TEADE, COVER_HEAD_H - teade_height(d, fonts, TEADE))
    else:
        row_start = START_Y
        # pealkiri vaheldub nadalati -- ainus allikas common.nadala_pealkiri()
        d.text((MARGIN, H2_Y), nadala_pealkiri(ws).upper(), font=fonts["h2"], fill=TINT)
        if ws.month == we.month:
            rng = f"{ws.day}.–{we.day}. {KUUD_GEN[ws.month]} {we.year}"
        else:
            rng = f"{ws.day}. {KUUD_GEN[ws.month]} – {we.day}. {KUUD_GEN[we.month]} {we.year}"
        sub = f"{rng}  ·  {total_n} kirje" + ("" if total_n == 1 else "t")
        if n_pages > 1:
            sub += f"  ·  {page_no}/{n_pages}"
        d.text((MARGIN, SUB_Y), sub, font=fonts["sub"], fill=TELLISKIVI)
        d.line([(MARGIN, TOP), (W - MARGIN, TOP)], fill=TINT, width=3)

    used = sum(r[1] for r in rows)

    # jaota vaba ruum ridade vahele (tasakaal, kui pole overflow'i)
    slack = ROW_LIMIT - (row_start + used)
    gap = 0
    if overflow == 0 and len(rows) > 0 and slack > 0:
        gap = min(slack / len(rows), 46)

    WDAY = ["E", "T", "K", "N", "R", "L", "P"]
    y = row_start
    for e, rh, tf, tlines, bands in rows:
        ry = int(y + gap * 0.35)
        s, en = event_span(e)
        disp = parse_d(e["_disp"]) if e.get("_disp") else s
        col = CAT_COLOR.get(e.get("_cat"), HALL)

        d.text((X_DATE, ry + 2), f"{disp.day:02d}.{disp.month:02d}", font=fonts["date"], fill=TINT)
        if e.get("t") in ("reliis", "merch") or e.get("rel"):
            d.text((X_DATE, ry + 44), e.get("t", "reliis"), font=fonts["wday"], fill=col)
        else:
            wl = WDAY[disp.weekday()]
            if e.get("d2") and en > disp:
                wl += f" – {en.day:02d}.{en.month:02d}"
            d.text((X_DATE, ry + 44), wl, font=fonts["wday"], fill=HALL)

        lbl = CAT_LABEL_IMG.get(e.get("_cat"), e.get("_cat", "").upper())
        tw2 = d.textlength(lbl, font=fonts["tag"])
        d.rectangle([X_BODY, ry, X_BODY + tw2 + 16, ry + 25], fill=col)
        d.text((X_BODY + 8, ry + 3), lbl, font=fonts["tag"], fill=PABER)
        # 20.11.2026: esile tostetud kirje (esile_kuni, vt common.order_for_output) on
        # nimekirjas esimene -> kaanel; siin saab ta lisaks nahtava sildi
        if (e.get("esile_kuni") or "") >= ws.isoformat():
            et = "NÄDALA ESILETÕST"
            ex = X_BODY + tw2 + 16 + 8
            ew = d.textlength(et, font=fonts["tag"])
            d.rectangle([ex, ry, ex + ew + 16, ry + 25], fill=TINT)
            d.text((ex + 8, ry + 3), et, font=fonts["tag"], fill=PABER)

        bw = body_w(e)
        th = thumb(e)
        if th is not None:
            img.paste(th, (X_END - THUMB, ry + 2))
        x_end = X_BODY + bw

        ty = ry + 32
        for ln in tlines:
            d.text((X_BODY, ty), ln, font=tf, fill=TINT)
            ty += tf.size + 3
        if bands:
            d.text((X_BODY, ty + 2), ellip(d, bands, fonts["bands"], bw),
                   font=fonts["bands"], fill=HALL)
            ty += fonts["bands"].size + 8

        venue = e.get("v", "")
        if is_release(e):
            # reliisil/merchil pole asukohta -- naita tuubisilti (+ platvormi, kui teada),
            # muidu jaaks rida tuhjaks
            silt = "UUS MERCH" if e.get("t") == "merch" else "UUS RELIIS"
            loc = silt + (" · " + venue if venue else "")
        else:
            linn = e.get("linn") or ("" if e.get("c") == "mujal" else e.get("c", ""))
            loc = venue + (", " + linn if linn and linn.lower() not in venue.lower() else "")
        pt = price_text(e)
        ptt = None
        pw = 0
        if pt:
            ptt = ("Pilet: " + pt) if e.get("t") not in ("reliis", "merch") else pt
            ptt = ellip(d, ptt, fonts["price"], int(bw * 0.5))  # hind max pool laiust
            pw = d.textlength(ptt, font=fonts["price"])
        d.text((X_BODY, ty + 2), ellip(d, loc, fonts["venue"], bw - (pw + 24 if pw else 0)),
               font=fonts["venue"], fill=TINT)
        if ptt:
            d.text((x_end - pw, ty + 4), ptt, font=fonts["price"], fill=PAATINA)

        y += rh + gap
        d.line([(MARGIN, int(y) - 11), (W - MARGIN, int(y) - 11)], fill=JOON, width=1)

    if overflow > 0:
        d.text((X_BODY, int(y) + 8), f"+ veel {overflow} üritust — vaata skene.info",
               font=fonts["more"], fill=TELLISKIVI)

    # ---- footer ----
    fy = H - FOOT_H
    d.rectangle([0, fy, W, H], fill=TINT)
    d.text((MARGIN, fy + 28), "skene.info", font=fonts["foot_b"], fill=PABER)
    d.text((MARGIN, fy + 70), "üritused · reliisid · merch", font=fonts["foot_r"], fill=JOON)
    ig, ir = "JÄLGI  @skene.info", "Instagram · uus iga nädal"
    if kaas:
        veel = kaas.get("veel", 0)
        ig = "SIRVI EDASI  →"
        ir = ("veel %d kirje%s" % (veel, "" if veel == 1 else "t")) if veel > 0 else ir
    elif viimane:
        # uudiskirja kutse: varem eraldi viimane slaid, nuud jaluses,
        # et slaid jaaks kirjetele (Silveri otsus 20.11.2026)
        ig, ir = "TELLI IGAL REEDEL POSTKASTI", "tasuta · link profiilis · skene.info/liitu"
    d.text((W - MARGIN - d.textlength(ig, font=fonts["foot_b"]), fy + 28), ig,
           font=fonts["foot_b"], fill=PABER)
    d.text((W - MARGIN - d.textlength(ir, font=fonts["foot_r"]), fy + 70), ir,
           font=fonts["foot_r"], fill=JOON)

    img.save(out_path, "JPEG", quality=90)
    return out_path

# ---- kaas sisuga (Silveri otsus 20.11.2026) ----
# Enne (kasvuplaan, etapp 2, 09.10.2026): 1. slaid = ainult suur number, viimane =
# eraldi uudiskirja kutse -> kirjetele jai 8 slaidi ja kaas oli pooltuhi. IG
# statistika jargi naeb keskmine vaataja ~3 slaidi, seega peab sisu algama KAANEL.
# Nuud: 1. slaid = tume konks (arv, kuupaevad, kategooriad) + esimesed kirjed;
# uudiskirja kutse on viimase slaidi jaluses. Kirjetele jaab koik 10 slaidi.
# Esile tostetud kirje (manual.json "esile_kuni") on nimekirjas esimene
# (common.order_for_output) ja satub seega automaatselt kaanele.
COVER_HEAD_H = 406                 # kaane tumeda osa korgus (tavaleht: HEAD_H)
COVER_START_Y = COVER_HEAD_H + 20  # kaane ridade algus


# ---- kaane teateriba (Silveri soov 04.12.2026: Bandcamp Friday kaanel) ----
# data/kaane-teade.json: {aktiivne, kuni, pealkiri, tekst}. Aegub ise (kuni-kuupaev),
# nagu uudiskirja intro-plokk. Riba tuleb kaane tumeda osa alla, kirjed nihkuvad allapoole.
TEADE = None
TEADE_PAD = 20
RIBA_VAHE = 26    # tume vahe valmisriba ja suure arvu vahel (Ü tapid)


def load_teade(repo):
    p = os.path.join(repo, "data", "kaane-teade.json")
    if not os.path.exists(p):
        return None
    try:
        t = json.load(open(p, encoding="utf-8"))
    except Exception as ex:
        print(f"HOIATUS: {p} pole loetav ({ex}) -> kaane teadet ei tule.")
        return None
    if not t.get("aktiivne"):
        return None
    kuni = t.get("kuni")
    if kuni and parse_d(kuni) < today_local():
        print(f"MARKUS: kaane teade aegus {kuni} -> ei panda.")
        return None
    if not (t.get("pealkiri") or t.get("tekst")):
        return None
    return t


def teade_pilt(t):
    """22.12.2026: "pilt" = repo-suhteline valmisriba (1080 px lai) tekstiriba asemel."""
    if not t or not t.get("pilt"):
        return None
    try:
        im = Image.open(os.path.join(REPO_ROOT, t["pilt"])).convert("RGB")
        return im if im.width == W else im.resize((W, round(im.height * W / im.width)), Image.LANCZOS)
    except Exception as ex:
        print(f"HOIATUS: kaane teate pilt puudub ({ex}) -> tekstiriba.")
        return None


def teade_lines(d, fonts, t):
    return wrap(d, t.get("tekst") or "", fonts["venue"], W - 2 * MARGIN, 2) if t.get("tekst") else []


def teade_height(d, fonts, t):
    riba = teade_pilt(t)
    if riba:
        return riba.height + RIBA_VAHE
    h = TEADE_PAD * 2
    if t.get("pealkiri"):
        h += 58
    h += len(teade_lines(d, fonts, t)) * 32
    return h


def _draw_teade(d, fonts, t, y0):
    bh = teade_height(d, fonts, t)
    d.rectangle([0, y0, W, y0 + bh], fill=PAATINA)
    y = y0 + TEADE_PAD
    if t.get("pealkiri"):
        gb = fonts["gword"].getbbox(t["pealkiri"])
        d.text((MARGIN, y - gb[1]), t["pealkiri"], font=fonts["gword"], fill=PABER)
        y += 58
    for ln in teade_lines(d, fonts, t):
        d.text((MARGIN, y), ln, font=fonts["venue"], fill=PABER)
        y += 32


def _rng_text(ws, we):
    if ws.month == we.month:
        return f"{ws.day}.–{we.day}. {KUUD_GEN[ws.month]}"
    return f"{ws.day}. {KUUD_GEN[ws.month]} – {we.day}. {KUUD_GEN[we.month]}"


def _cover_hook(d, fonts, kaas, ws, we, dy=0):
    """Kaane tume konks: suur arv + URITUST, paremal kategooriate arvud, all kuupaevad."""
    num = _display_font(150, 132)
    y0 = HEAD_H + 26 + dy
    bb = num.getbbox("0")
    n_ev = kaas["n_ev"]
    d.text((MARGIN - 4, y0 - bb[1]), str(n_ev), font=num, fill=PABER)
    x = MARGIN - 4 + d.textlength(str(n_ev), font=num) + 24
    d.text((x, y0 - bb[1]), "ÜRITUST" if n_ev != 1 else "ÜRITUS", font=num,
           fill=CAT_BRIGHT["metal"])
    # paremal: METAL 33 / RAP 6 / KLUBI 30 (ainult esindatud), uksteise all
    gb = fonts["gword"].getbbox("M")
    cy = y0 - gb[1]
    for c in CAT_ORDER:
        n = kaas["cats"].get(c, 0)
        if not n:
            continue
        t = f"{CAT_WORD[c]} {n}"
        d.text((X_END - d.textlength(t, font=fonts["gword"]), cy), t, font=fonts["gword"],
               fill=CAT_BRIGHT[c])
        cy += 46
    # all: kuupaevavahemik + uued reliisid
    y = y0 + (bb[3] - bb[1]) + 22
    rng = _rng_text(ws, we).upper()
    d.text((MARGIN, y), rng, font=fonts["sub"], fill=PABER)
    n_rel = kaas["n_rel"]
    if n_rel:
        rt = "  ·  + %d uut reliisi" % n_rel if n_rel != 1 else "  ·  + 1 uus reliis"
        d.text((MARGIN + d.textlength(rng, font=fonts["sub"]), y), rt, font=fonts["sub"],
               fill=HDRMUTED)


def page_path(base_out, i):
    """1. leht = base_out; jargmised -2, -3 jne enne laiendit."""
    if i == 1:
        return base_out
    root, ext = os.path.splitext(base_out)
    return f"{root}-{i}{ext}"

NADAL_JPG_RE = re.compile(r"^nadal-(\d{4}-\d{2}-\d{2})(?:-\d+)?\.jpg$")
NADAL_MAX_AGE_DAYS = 28

def cleanup_nadal_dir(repo_root):
    """Kustutab nadal/ kaustast vanad nadalapildid (nadal-YYYY-MM-DD[-N].jpg),
    mille failinime kuupaev on vanem kui NADAL_MAX_AGE_DAYS paeva. latest.json
    ja postitused/ kaust jaavad puutumata; parsimatu failinimi jaetakse rahule."""
    nadal_dir = os.path.join(repo_root, "nadal")
    if not os.path.isdir(nadal_dir):
        return
    cutoff = today_local() - dt.timedelta(days=NADAL_MAX_AGE_DAYS)
    for fn in sorted(os.listdir(nadal_dir)):
        m = NADAL_JPG_RE.match(fn)
        if not m:
            continue
        try:
            fdate = parse_d(m.group(1))
        except ValueError:
            continue
        if fdate < cutoff:
            fp = os.path.join(nadal_dir, fn)
            try:
                os.remove(fp)
                print(f"kustutatud: nadal/{fn}")
            except OSError as ex:
                print(f"HOIATUS: ei suutnud kustutada nadal/{fn}: {ex}")

def main():
    ap = argparse.ArgumentParser()
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)
    ap.add_argument("--data", default=None, help="(vana) uks metal data.json; vaikimisi loeb koik 3 kategooriat repost")
    ap.add_argument("--repo", default=root, help="repo juur (loeb data/, rap/data/, klubi/data/)")
    ap.add_argument("--logo-dir", default=os.path.join(here, "assets", "logo"))
    ap.add_argument("--out", default=None)
    ap.add_argument("--date", default=None)
    ap.add_argument("--from", dest="frm", default=None)
    ap.add_argument("--days", type=int, default=7)
    args = ap.parse_args()
    global REPO_ROOT
    REPO_ROOT = args.repo   # pisipildid (kirje img) loetakse siit

    ref = parse_d(args.date) if args.date else today_local()
    if args.frm:
        ws = parse_d(args.frm)
        we = ws + dt.timedelta(days=args.days - 1)
    else:
        ws, we = this_and_next_week(ref)

    def _load(path, cat, acc):
        if not os.path.exists(path):
            return
        dd = json.load(open(path, encoding="utf-8"))
        for e in dd.get("entries", []):
            if in_scope(e) and in_window(e, ws, we):
                ee = dict(e); ee["_cat"] = cat; acc.append(ee)
    sel = []
    if args.data:
        _load(args.data, "metal", sel)            # vana kaitumine: uks fail = metal
    else:
        rp = args.repo
        _load(os.path.join(rp, "data", "data.json"), "metal", sel)
        _load(os.path.join(rp, "rap", "data", "data.json"), "rap", sel)
        _load(os.path.join(rp, "klubi", "data", "data.json"), "klubi", sel)
    # Jarjestus tuleb AINULT common.order_for_output()-ist (sama mis kirjal).
    sel = order_for_output(sel, ws)

    out = args.out or os.path.join(root, "postitused", f"nadal-{ws.isoformat()}.jpg")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    if not sel:
        print(f"Aken {ws}..{we}: 0 Eesti kirjet - pilti ei tehtud.")
        return

    fonts = load_fonts()
    d0 = ImageDraw.Draw(Image.new("RGB", (W, H), PABER))  # ainult mootmiseks
    global TEADE, COVER_HEAD_H, COVER_START_Y
    TEADE = load_teade(args.repo)
    if TEADE:
        th_ = teade_height(d0, fonts, TEADE)
        COVER_HEAD_H += th_
        COVER_START_Y += th_
        print(f"MARKUS: kaane teade aktiivne (kuni {TEADE.get('kuni') or '-'}), +{th_}px")
    pages = paginate(d0, fonts, sel, start_first=COVER_START_Y)

    overflow = 0
    if len(pages) > MAX_PAGES:
        cut = pages[MAX_PAGES:]
        overflow = sum(len(p) for p in cut)
        pages = pages[:MAX_PAGES]
        # viimasele lehele peab "+N veel" rida ara mahtuma
        last = pages[-1]
        while last and START_Y + sum(r[1] for r in last) > ROW_LIMIT - 50:
            overflow += 1
            last.pop()

    logo_path = pick_logo(args.logo_dir)
    n_pages = len(pages)
    # zanrisonad paises: heledad need kategooriad, mis sel nadalal PARISELT esinevad
    # (kogu karusselli peale, mitte lehe kaupa -- muidu vilguks pais slaidide vahel)
    cats_present = {e.get("_cat") for e in sel if e.get("_cat")}
    # 1. slaid = kaas SISUGA (konks + esimesed kirjed), viimase slaidi jaluses
    # uudiskirja kutse (20.11.2026; varem eraldi kaas + eraldi kutse-slaid)
    n_ev = sum(1 for e in sel if not is_release(e))
    kaas = {"n_ev": n_ev, "n_rel": len(sel) - n_ev,
            "cats": {c: sum(1 for e in sel if e.get("_cat") == c) for c in CAT_ORDER},
            "veel": len(sel) - len(pages[0])}
    paths = []
    for i, rows in enumerate(pages, start=1):
        p = render_page(rows, ws, we, len(sel), i, n_pages, logo_path,
                        page_path(out, i), fonts,
                        overflow=(overflow if i == n_pages else 0),
                        cats_present=cats_present,
                        kaas=(kaas if i == 1 else None),
                        viimane=(i == n_pages and n_pages > 1))
        paths.append(p)
    # vana jooksu ulejaanud lehed (nt eelmine kord 10 lehte, nuud 9) maha, muidu
    # make_weekly_caption.py korjaks need jarjestikuse numbri jargi kaasa
    k = n_pages + 1
    while os.path.exists(page_path(out, k)):
        os.remove(page_path(out, k))
        k += 1

    shown = sum(len(p_) for p_ in pages)
    print(f"OK: {shown} kirjet {n_pages} pildil"
          + (f", +{overflow} ule aare" if overflow else "")
          + f"; aken {ws}..{we}")
    for p in paths:
        print(f"  {p}")

    # nadal/ kausta vanade nadalapiltide auto-puhastus (postitused/ ja latest.json puutumata)
    cleanup_nadal_dir(args.repo)

if __name__ == "__main__":
    main()
