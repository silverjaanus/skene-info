#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""make_backstage_postitus.py -- Skene Backstage'i eraldi IG-postitus (3 pilti) ja story (22.12.2026).

Sisend: kaks ekraanipilti lehelt synghus.skene.info (1000 px laiad, telefonivaade).
Kasutus:  python scripts/make_backstage_postitus.py <leht.png> <toode.png>
Valjund:  ig/esile/backstage-post-{1,2,3}.jpg, ig/esile/backstage-post-story.jpg
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_weekly_image as mwi
from make_backstage_teade import KOLLANE, TINT, PABER, HALL, REPO, anton, anton_laiusele, kiri, teibitriip
from PIL import Image, ImageDraw

W, M = 1080, 64


def korgus(f):
    b = f.getbbox("H"); return b[3] - b[1]


def telefon(im, src, x, y, w, h, raam=TINT):
    """Ekraanipilt telefoniraamis; h = nahtav korgus (alt loigatud)."""
    r, p = 44, 14
    s = src.resize((w, round(src.height * w / src.width)), Image.LANCZOS).crop((0, 0, w, h))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([x - p - 3, y - p - 3, x + w + p + 3, y + h + p + 3], r + p + 3, fill=HALL)
    d.rounded_rectangle([x - p, y - p, x + w + p, y + h + p], r + p, fill=raam)
    m = Image.new("L", (w * 2, h * 2), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w * 2 - 1, h * 2 - 1], r * 2, fill=255)
    im.paste(s, (x, y), m.resize((w, h), Image.LANCZOS))


def logo(im, x, y, s=84):
    lg = Image.open(os.path.join(REPO, "scripts", "assets", "logo", "nadal-1.png")).convert("RGBA")
    lg = lg.resize((s, s), Image.LANCZOS); im.paste(lg, (x, y), lg)


def aadress(d, y, h=112, m=M):
    f = anton_laiusele(d, "BACKSTAGE.SKENE.INFO", W - 2 * m - 80)
    k = korgus(f)
    d.rectangle([m, y, W - m, y + k + 56], fill=KOLLANE)
    kiri(d, m + 40, y + 28, "BACKSTAGE.SKENE.INFO", f, TINT)
    return y + k + 56


def slaid1(leht, out):
    H = 1350
    im = Image.new("RGB", (W, H), TINT); d = ImageDraw.Draw(im)
    logo(im, M, 48)
    kiri(d, M + 108, 62, "UUS: SKENE BACKSTAGE", mwi._font(mwi.MONO_B, 30), KOLLANE)
    kiri(d, M + 108, 104, "bändidele ja artistidele", mwi._font(mwi.MONO_R, 26), HALL)
    y = 200
    for t, c in (("TEE BÄNDILE", PABER), ("TASUTA KODULEHT", KOLLANE)):
        f = anton_laiusele(d, t, W - 2 * M) if c == KOLLANE else anton(158)
        y += kiri(d, M, y, t, f, c) + 34
    teibitriip(d, y + 6, W)
    y += 72
    telefon(im, leht, (W - 640) // 2, y, 640, H - y + 80)
    im.save(out, "JPEG", quality=92)


def slaid2(toode, out):
    H = 1350
    im = Image.new("RGB", (W, H), KOLLANE); d = ImageDraw.Draw(im)
    kiri(d, M, 62, "SOOVI KORRAL", mwi._font(mwi.MONO_B, 32), TINT)
    f = anton_laiusele(d, "KA OMA POOD", W - 2 * M)
    y = 122 + kiri(d, M, 122, "KA OMA POOD", f, TINT) + 40
    b = mwi._font(mwi.SANS_B, 36)
    for t in ("Ostja maksab otse sinu Stripe'i kontole.", "Skene vahendustasu ei võta."):
        kiri(d, M, y, t, b, TINT); y += 50
    telefon(im, toode, (W - 640) // 2, y + 42, 640, H - y + 40)
    im.save(out, "JPEG", quality=92)


def sammud(d, y, vahe, m=M):
    pea, sisu = mwi._font(mwi.SANS_B, 46), mwi._font(mwi.SANS_R, 34)
    for nr, p, s in (("1", "Liitu e-postiga", "Tasuta. Koodi ega parooli pole vaja."),
                     ("2", "Tee bändile koduleht", "Pildid, kuulamislingid ja kontserdid."),
                     ("3", "Tee soovi korral oma pood", "Stripe'i tasu tavaliselt 1,5% + 0,25 € makse kohta.")):
        kiri(d, m, y, nr, anton(104), KOLLANE)
        kiri(d, m + 96, y + 2, p, pea, PABER)
        kiri(d, m + 96, y + 60, s, sisu, HALL)
        y += vahe
    return y


def slaid3(out):
    H = 1350
    im = Image.new("RGB", (W, H), TINT); d = ImageDraw.Draw(im)
    f = anton_laiusele(d, "NII SEE KÄIB", W - 2 * M)
    y = 110 + kiri(d, M, 110, "NII SEE KÄIB", f, PABER) + 48
    teibitriip(d, y, W); y += 92
    y = sammud(d, y, 176)
    y = aadress(d, y + 14)
    kiri(d, M, y + 40, "Näide: synghus.skene.info", mwi._font(mwi.MONO_B, 32), PABER)
    kiri(d, M, y + 88, "@skene.info", mwi._font(mwi.MONO_R, 28), HALL)
    print("slaid 3 lopp", y + 116, "/", H)
    im.save(out, "JPEG", quality=92)


def story(leht, out):
    H, m = 1920, 72
    im = Image.new("RGB", (W, H), TINT); d = ImageDraw.Draw(im)
    logo(im, m, 230)
    kiri(d, m + 108, 244, "UUS: SKENE BACKSTAGE", mwi._font(mwi.MONO_B, 32), KOLLANE)
    kiri(d, m + 108, 288, "bändidele ja artistidele", mwi._font(mwi.MONO_R, 28), HALL)
    y = 380
    y += kiri(d, m, y, "TEE BÄNDILE", anton(130), PABER) + 32
    y += kiri(d, m, y, "TASUTA KODULEHT", anton_laiusele(d, "TASUTA KODULEHT", W - 2 * m), KOLLANE) + 34
    kiri(d, m, y, "Soovi korral ka oma pood.", mwi._font(mwi.SANS_B, 42), PABER)
    y += 100
    alus = 1450
    telefon(im, leht, (W - 560) // 2, y, 560, alus - y + 60)
    d.rectangle([0, alus, W, H], fill=TINT)
    teibitriip(d, alus, W)
    print("story lopp", aadress(d, alus + 46, m=m))
    im.save(out, "JPEG", quality=92)


if __name__ == "__main__":
    leht = Image.open(sys.argv[1]).convert("RGB"); toode = Image.open(sys.argv[2]).convert("RGB")
    k = os.path.join(REPO, "ig", "esile", "backstage-post-")
    slaid1(leht, k + "1.jpg"); slaid2(toode, k + "2.jpg"); slaid3(k + "3.jpg"); story(leht, k + "story.jpg")
