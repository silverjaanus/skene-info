#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""make_backstage_teade.py -- Skene Backstage'i teate pildid (22.12.2026, Silveri soov).

Teeb neli VALMISPILTI, mida automaatika ainult kasutab (ei joonista iga kord uuesti):
  icons/backstage-kiri.jpg          uudiskirja ploki pais   (data/uudiskiri-intro.json "pilt")
  ig/esile/backstage-kaas.png       karusselli kaane riba   (data/kaane-teade.json "pilt")
  ig/esile/backstage-paiseriba.png  TANA/HOMME story paise riba (data/kaane-teade.json "pilt_story")
  ig/esile/backstage-story.jpg      story esimene slaid     (data/ig_esile.json "valmispilt")
Kehtivusaeg on nendes JSON-ides ("kuni"), mitte siin.

Kasutus (Windowsis, Consolas + Arial):  python scripts/make_backstage_teade.py
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_weekly_image as mwi
from PIL import Image, ImageDraw, ImageFont

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KOLLANE = (0xF4, 0xE0, 0x3A)
TINT, PABER, HALL = mwi.TINT, mwi.PABER, mwi.HDRMUTED


def anton(s):
    return ImageFont.truetype(mwi.ANTON_PATH, s)


def anton_laiusele(d, tekst, laius):
    """Suurim Anton, millega tekst mahub antud laiusesse."""
    s = 400
    while d.textlength(tekst, font=anton(s)) > laius:
        s -= 2
    return anton(s)


def kiri(d, x, y, tekst, font, fill):
    """Joonista nii, et suurtahe ULEMINE serv on y peal; tagastab suurtahe korguse."""
    t, b = font.getbbox("H")[1], font.getbbox("H")[3]
    d.text((x, y - t), tekst, font=font, fill=fill)
    return b - t


def teibitriip(d, y, w, h=18, samm=36):
    """Kollane-must hoiatusteip (lavatagune)."""
    d.rectangle([0, y, w, y + h], fill=KOLLANE)
    for x in range(-samm, w + samm, samm):
        d.polygon([(x, y + h), (x + h, y), (x + h + samm // 2, y), (x + samm // 2, y + h)], fill=TINT)


def kirja_pais(out):
    W, H = 1008, 300          # kirjas 504 px lai (2x)
    im = Image.new("RGB", (W, H), TINT); d = ImageDraw.Draw(im)
    teibitriip(d, 0, W); teibitriip(d, H - 19, W)
    f = anton_laiusele(d, "SKENE BACKSTAGE", W - 96)
    h = f.getbbox("H")[3] - f.getbbox("H")[1]
    y = (H - h) // 2
    kiri(d, 48, y, "SKENE", f, PABER)
    kiri(d, 48 + d.textlength("SKENE ", font=f), y, "BACKSTAGE", f, KOLLANE)
    im.save(out, "JPEG", quality=92)


def kaane_riba(out):
    W, H, M = 1080, 262, mwi.MARGIN
    im = Image.new("RGB", (W, H), KOLLANE); d = ImageDraw.Draw(im)
    kiri(d, M, 26, "UUS: SKENE BACKSTAGE", mwi._font(mwi.MONO_B, 27), TINT)
    f = anton_laiusele(d, "TEE BÄNDILE TASUTA KODULEHT", W - 2 * M)
    h = kiri(d, M, 78, "TEE BÄNDILE TASUTA KODULEHT", f, TINT)
    y = 78 + h + 26
    kiri(d, M, y, "Soovi korral ka oma pood. Ostja maksab otse sinu Stripe'i kontole.",
         mwi._font(mwi.SANS_B, 27), TINT)
    a = mwi._font(mwi.MONO_B, 27)
    t = "backstage.skene.info"
    kiri(d, W - M - d.textlength(t, font=a), 26, t, a, TINT)
    im = im.crop((0, 0, W, y + 20 + 28))
    im.save(out)


def story_riba(out):
    """TANA/HOMME story paise riba (24.12.2026): veeris 72 nagu story'l, kiri telefonis loetav."""
    W, M = 1080, 72
    im = Image.new("RGB", (W, 400), KOLLANE); d = ImageDraw.Draw(im)
    y = 30
    y += kiri(d, M, y, "UUS: SKENE BACKSTAGE", mwi._font(mwi.MONO_B, 32), TINT) + 42
    t = "TEE BÄNDILE TASUTA KODULEHT JA POOD"
    y += kiri(d, M, y, t, anton_laiusele(d, t, W - 2 * M), TINT) + 26
    y += kiri(d, M, y, "backstage.skene.info", mwi._font(mwi.MONO_B, 40), TINT) + 32
    im.crop((0, 0, W, y)).save(out)


def story(out):
    W, H, M = 1080, 1920, 72
    im = Image.new("RGB", (W, H), TINT); d = ImageDraw.Draw(im)
    lg = Image.open(os.path.join(REPO, "scripts", "assets", "logo", "nadal-1.png")).convert("RGBA")
    lg = lg.resize((96, 96), Image.LANCZOS); im.paste(lg, (M, 230), lg)
    mono = mwi._font(mwi.MONO_B, 30)
    kiri(d, M + 122, 246, "UUS", mono, KOLLANE)
    kiri(d, M + 122, 292, "bändidele ja artistidele", mwi._font(mwi.MONO_R, 28), HALL)
    y = 392
    f1 = anton_laiusele(d, "BACKSTAGE", W - 2 * M)
    fs = anton(110)
    y += kiri(d, M, y, "SKENE", fs, PABER) + 26
    y += kiri(d, M, y, "BACKSTAGE", f1, KOLLANE) + 44
    teibitriip(d, y, W); y += 18 + 56
    pea, sisu = mwi._font(mwi.SANS_B, 46), mwi._font(mwi.SANS_R, 34)
    for nr, p, s in (("1", "Liitu e-postiga", "Tasuta. Koodi ega parooli pole vaja."),
                     ("2", "Tee bändile koduleht", "Pildid, kuulamislingid ja kontserdid."),
                     ("3", "Tee soovi korral oma pood", "Ostja maksab otse sinu Stripe'i kontole.")):
        kiri(d, M, y, nr, anton(104), KOLLANE)
        kiri(d, M + 96, y + 2, p, pea, PABER)
        kiri(d, M + 96, y + 60, s, sisu, HALL)
        y += 158
    fa = anton_laiusele(d, "BACKSTAGE.SKENE.INFO", W - 2 * M - 80)
    h = fa.getbbox("H")[3] - fa.getbbox("H")[1]
    y += 6
    d.rectangle([M, y, W - M, y + h + 72], fill=KOLLANE)
    kiri(d, M + 40, y + 36, "BACKSTAGE.SKENE.INFO", fa, TINT)
    print("story sisu lopp y =", y + h + 72, "(IG alumine kate algab ~1660)")
    im.save(out, "JPEG", quality=92)


if __name__ == "__main__":
    os.makedirs(os.path.join(REPO, "ig", "esile"), exist_ok=True)
    kirja_pais(os.path.join(REPO, "icons", "backstage-kiri.jpg"))
    kaane_riba(os.path.join(REPO, "ig", "esile", "backstage-kaas.png"))
    story_riba(os.path.join(REPO, "ig", "esile", "backstage-paiseriba.png"))
    story(os.path.join(REPO, "ig", "esile", "backstage-story.jpg"))
