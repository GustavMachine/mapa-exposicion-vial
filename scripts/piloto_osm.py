"""Descarga vías y cursos de agua de OpenStreetMap (API 0.6, por recuadros) alrededor de La Pampa."""
import json, time, requests
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from pathlib import Path
OUT = Path(__file__).resolve().parent.parent / "piloto" / "datos"
W, S, E, N = -70.16, -13.08, -69.84, -12.88
NX, NY = 4, 2
HW = {"trunk", "primary", "secondary"}; WW = {"river", "stream", "canal", "drain"}

def tile(b):
    for k in range(2):
        try:
            r = requests.get("https://api.openstreetmap.org/api/0.6/map.json",
                             params={"bbox": ",".join(f"{v:.5f}" for v in b)},
                             headers={"User-Agent": "road-risk-script"}, timeout=(5, 25))
            if r.status_code == 200: return r.json()["elements"]
            msg = f"HTTP {r.status_code} {r.text[:100]}"
        except Exception as e: msg = str(e)[:120]
        print(b, msg, flush=True); time.sleep(2)
    return None

dx, dy = (E - W) / NX, (N - S) / NY
boxes = [(W + i*dx, S + j*dy, W + (i+1)*dx, S + (j+1)*dy) for i in range(NX) for j in range(NY)]
with ThreadPoolExecutor(2) as ex: res = list(ex.map(tile, boxes))
print("recuadros OK:", sum(r is not None for r in res), "de", len(boxes))
nodes, ways = {}, {}
for r in res:
    for e in r or []:
        if e["type"] == "node": nodes[e["id"]] = (e["lon"], e["lat"])
        elif e["type"] == "way": ways[e["id"]] = e
out = {"vias": [], "agua": []}
for w in ways.values():
    t = w.get("tags", {}); c = [nodes[n] for n in w["nodes"] if n in nodes]
    k = "vias" if t.get("highway") in HW else "agua" if t.get("waterway") in WW else None
    if k and len(c) > 1: out[k].append({"id": w["id"], "tags": t, "coords": c})
if all(r is not None for r in res):
    (OUT / "osm.json").write_text(json.dumps(out), encoding="utf-8")
for v in out["vias"]:
    t, g = v["tags"], v["coords"]
    print(v["id"], {k: t[k] for k in ("highway", "ref", "name", "surface", "bridge") if k in t}, len(g), [round(x, 4) for x in g[0] + g[-1]])
print(Counter(v["tags"]["waterway"] for v in out["agua"]))
