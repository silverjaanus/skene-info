#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ig_yksik.py -- uhekordne IG karussell + story failist ig/yksik.json (22.12.2026).

Kaitsed: postitab ainult paeval "kuupaev"; sama captioniga postitust ei tee teist korda;
story't ei tee, kui samal paeval on see juba tehtud (story'de arv enne kaivitust > 0 -> --story-sunni).
Kasutus:  IG_TOKEN=... python scripts/ig_yksik.py [--dry-run] [--mis koik|postitus|story] [--story-sunni]
"""
import argparse, datetime as dt, json, os, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ig_karussell import call, oota_valmis, IG_USER_ID, TZ, REPO

BASE = "https://www.skene.info/"


def avalda(token, **params):
    c = call("POST", f"{IG_USER_ID}/media", {**params, "access_token": token})
    oota_valmis(c["id"], token)
    return call("POST", f"{IG_USER_ID}/media_publish", {"creation_id": c["id"], "access_token": token})["id"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--mis", default="koik", choices=["koik", "postitus", "story"])
    ap.add_argument("--story-sunni", action="store_true")
    a = ap.parse_args()
    token = os.environ.get("IG_TOKEN", "").strip() or sys.exit("VIGA: IG_TOKEN puudub")
    j = json.load(open(os.path.join(REPO, "ig", "yksik.json"), encoding="utf-8"))
    tana = dt.datetime.now(TZ).date().isoformat()
    if j["kuupaev"] != tana:
        sys.exit(f"VIGA: yksik.json on {j['kuupaev']}, tana on {tana} -- ei postita")
    cap = j["caption"]
    if len(cap) > 2200 or not 2 <= len(j["pildid"]) <= 10:
        sys.exit("VIGA: caption > 2200 marki voi pilte pole 2-10")
    for p in j["pildid"] + [j["story"]]:
        r = urllib.request.urlopen(urllib.request.Request(f"{BASE}{p}?v={int(time.time())}", method="HEAD"), timeout=30)
        if r.status != 200 or "image/jpeg" not in r.headers.get("Content-Type", ""):
            sys.exit(f"VIGA: {p} -> {r.status} {r.headers.get('Content-Type')}")
    m = call("GET", "me/media", {"fields": "caption,permalink", "limit": 15, "access_token": token}).get("data", [])
    olemas = next((x["permalink"] for x in m if (x.get("caption") or "").strip() == cap.strip()), None)
    storyd = call("GET", f"{IG_USER_ID}/stories", {"fields": "id,timestamp", "access_token": token}).get("data", [])
    tanased = [s for s in storyd if dt.datetime.strptime(s["timestamp"], "%Y-%m-%dT%H:%M:%S%z").astimezone(TZ).date().isoformat() == tana]
    print(f"Pildid OK, caption {len(cap)} marki, sama postitus olemas: {olemas or 'ei'}, tanaseid story'sid: {len(tanased)}")
    if a.dry_run:
        print("DRY-RUN: ei postita"); return
    if a.mis in ("koik", "postitus"):
        if olemas:
            print("Postitus on juba tehtud -- jatan vahele")
        else:
            lapsed = [call("POST", f"{IG_USER_ID}/media", {"image_url": BASE + p, "is_carousel_item": "true",
                                                           "access_token": token})["id"] for p in j["pildid"]]
            for c in lapsed:
                oota_valmis(c, token)
            pid = avalda(token, media_type="CAROUSEL", children=",".join(lapsed), caption=cap)
            print("POSTITATUD:", call("GET", pid, {"fields": "permalink", "access_token": token}).get("permalink"))
    if a.mis in ("koik", "story"):
        if tanased and not a.story_sunni:
            print("Tana on story juba olemas -- jatan vahele (--story-sunni)")
        else:
            print("STORY POSTITATUD:", avalda(token, image_url=BASE + j["story"], media_type="STORIES"))


if __name__ == "__main__":
    main()
