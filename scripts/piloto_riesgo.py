"""Indice RELATIVO de exposicion por tramos de 100 m (PE-30C). Pesos heuristicos, sin calibrar con campo."""
import csv, json
from pathlib import Path
import numpy as np, rasterio
from rasterio.features import rasterize
from scipy.ndimage import map_coordinates, gaussian_filter1d, uniform_filter1d
from scipy.stats import spearmanr
from pyproj import Transformer
from shapely.geometry import LineString
from shapely.ops import substring, unary_union
P = Path(__file__).resolve().parent.parent / "piloto"; D = P / "datos"
to_utm = Transformer.from_crs(4326, 32719, always_xy=True); to_ll = Transformer.from_crs(32719, 4326, always_xy=True)
eje = LineString(json.loads((D / "eje.json").read_text()))
segs = [substring(eje, i*100, (i+1)*100) for i in range(int(round(eje.length/100)))]
with rasterio.open(D / "S2_2017-08-23.tif") as d: A = d.read().astype("float32"); tr = d.transform
with rasterio.open(D / "S2_2026-08-26.tif") as d: B = d.read().astype("float32")
nd = lambda a, b: (a - b) / np.maximum(a + b, 1)
ok = ~np.isin(A[5], [0,3,8,9,10]) & ~np.isin(B[5], [0,3,8,9,10])
perdida = (nd(A[3], A[2]) > .6) & (nd(B[3], B[2]) < .4)      # vegetacion -> suelo/agua
agua = (nd(B[1], B[4]) > .1) & (nd(B[3], B[2]) < .2)         # MNDWI alto y sin vegetacion
def frac(mask, r):
    v = []
    for s in segs:
        g = s.buffer(r).difference(eje.buffer(30)); x0, y0, x1, y1 = g.bounds
        c0, r0 = (int(q) for q in ~tr * (x0, y1)); c1, r1 = (int(q) + 1 for q in ~tr * (x1, y0))
        w = rasterize([g], (r1-r0, c1-c0), transform=tr * rasterio.Affine.translation(c0, r0)).astype(bool) & ok[r0:r1, c0:c1]
        v.append(mask[r0:r1, c0:c1][w].mean() if w.any() else np.nan)
    return np.array(v)
# perfil sobre el eje (evita comparar la via con la copa del bosque)
with rasterio.open(D / "dem.tif") as d: Z = d.read(1); tz = d.transform
s = np.arange(0, eje.length, 10.); pts = np.array([eje.interpolate(x).coords[0] for x in s])
cc = (pts[:,0]-tz.c)/tz.a-.5; rr = (pts[:,1]-tz.f)/tz.e-.5
z = gaussian_filter1d(map_coordinates(Z, [rr, cc], order=1), 15)
m = lambda q: q[:len(segs)*10].reshape(len(segs), 10).mean(1)
hondo = np.maximum(m(uniform_filter1d(z, 200) - z), 0); pend = m(np.abs(np.gradient(z, 10.))*100)
osm = json.loads((D / "osm.json").read_text(encoding="utf-8"))
rios = unary_union([LineString([to_utm.transform(*c) for c in v["coords"]]) for v in osm["agua"]])
dist = np.array([q.distance(rios) for q in segs])
def factores(r): return {"hondonada_m": hondo, "agua_frac": frac(agua, r), "cauce_dist_m": dist, "perdida_veg_frac": frac(perdida, r), "pendiente_pct": pend}
def norm(F):
    c = []
    for k, v in F.items():
        v = np.maximum(0, 1 - v/1000) if k == "cauce_dist_m" else v
        t = np.nanpercentile(v, 95); c.append(np.clip(np.nan_to_num(v)/(t if t > 0 else 1), 0, 1))
    return np.array(c).T
W = np.array([.25, .25, .20, .20, .10]); F = factores(300); X = norm(F); R = X @ W * 100
n = len(segs); nr, na = round(.2*n), round(.5*n); o = np.argsort(-R); cl = np.full(n, "verde", object); cl[o[:na]] = "ambar"; cl[o[:nr]] = "rojo"
rng = np.random.default_rng(1); M = 2000; hit = np.zeros(n)
for w in rng.dirichlet(np.ones(5), M): hit[np.argsort(-(X @ w))[:nr]] += 1
est = hit / M
print("tramos", n, "| pixeles validos %.2f%%" % (100*ok.mean()), "| tramos sin dato", int(sum(np.isnan(v).sum() for v in F.values())))
for k, v in F.items(): print(f"{k:17s} min {np.nanmin(v):.3f} mediana {np.nanmedian(v):.3f} p95 {np.nanpercentile(v,95):.3f} max {np.nanmax(v):.3f} | corr con riesgo {spearmanr(v,R)[0]:.2f}")
for r in (200, 500):
    R2 = norm(factores(r)) @ W; print(f"radio {r} m: Spearman {spearmanr(R,R2)[0]:.2f}; rojos comunes {len(set(o[:nr]) & set(np.argsort(-R2)[:nr]))}/{nr}")
print("rojos que siguen en el 20% superior en >=70% de 2000 pesos al azar:", int((est[o[:nr]] >= .7).sum()), "de", nr, "| corte rojo", round(R[o[nr-1]],1), "| corte ambar", round(R[o[na-1]],1))
noms = ["hondonada", "agua cercana", "cauce cercano", "perdida de vegetacion", "pendiente"]; feats, rows = [], []
campo = set(rng.choice(np.where(cl=="rojo")[0], 10, False)) | set(rng.choice(np.where(cl=="ambar")[0], 10, False)) | set(rng.choice(np.where(cl=="verde")[0], 10, False))
for i, g in enumerate(segs):
    c = [tuple(round(q, 6) for q in to_ll.transform(*p)) for p in g.coords]; mid = to_ll.transform(*g.interpolate(50).coords[0])
    pr = {"tramo": i+1, "km_ini": round(i*.1, 1), "riesgo": round(float(R[i]), 1), "clase": cl[i], "estabilidad": round(float(est[i]), 2), "factor_principal": noms[int(np.argmax(X[i]*W))] if R[i] > 0 else "ninguno",
          **{k: None if np.isnan(v[i]) else round(float(v[i]), 3) for k, v in F.items()}, "lat": round(mid[1], 6), "lon": round(mid[0], 6)}
    rows.append(pr); feats.append({"type": "Feature", "properties": pr, "geometry": {"type": "LineString", "coordinates": c}})
(P / "riesgo_PE30C.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": feats}), encoding="utf-8")
with open(P / "riesgo_PE30C.csv", "w", newline="", encoding="utf-8-sig") as f: q = csv.DictWriter(f, rows[0]); q.writeheader(); q.writerows(rows)
# hoja ciega: no revela la clase para no sesgar al evaluador
with open(P / "hoja_campo.csv", "w", newline="", encoding="utf-8-sig") as f:
    q = csv.writer(f); q.writerow(["tramo", "lat", "lon", "google_maps", "baches_n", "grietas_0a3", "hundimiento_0a3", "agua_o_drenaje_0a3", "estado_general_1a5", "foto", "notas"])
    for i in sorted(campo): a = rows[i]; q.writerow([a["tramo"], a["lat"], a["lon"], f"https://maps.google.com/?q={a['lat']},{a['lon']}"] + [""]*7)
col = {"rojo": "#d7191c", "ambar": "#ffb000", "verde": "#2ca25f"}
cats = "".join(f'<category value="{k}" symbol="{i}" label="{k}" render="true"/>' for i, k in enumerate(col))
sy = "".join(f'<symbol type="line" name="{i}" alpha="1"><layer class="SimpleLine" enabled="1"><prop k="line_color" v="{int(h[1:3],16)},{int(h[3:5],16)},{int(h[5:],16)},255"/><prop k="line_width" v="1.4"/></layer></symbol>' for i, h in enumerate(col.values()))
(P / "riesgo_PE30C.qml").write_text(f'<qgis version="3.0"><renderer-v2 type="categorizedSymbol" attr="clase"><categories>{cats}</categories><symbols>{sy}</symbols></renderer-v2></qgis>', encoding="utf-8")
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
fig, ax = plt.subplots(2, 1, figsize=(16, 8), height_ratios=[2.2, 1], constrained_layout=True)
h, w = ok.shape; ext = [tr.c, tr.c+10*w, tr.f-10*h, tr.f]; rgb = B[[2,1,0]]; lo, hi = np.percentile(rgb, [2, 98])
ax[0].imshow(np.clip((rgb.transpose(1,2,0)-lo)/(hi-lo), 0, 1)**.8, extent=ext)
for g, c in zip(segs, cl): ax[0].plot(*g.xy, color=col[c], lw=4, solid_capstyle="butt")
for k in range(0, 26, 5): p = eje.interpolate(k*1000); ax[0].annotate(f"km {k}", (p.x, p.y), xytext=(0, 12), textcoords="offset points", color="white", ha="center", weight="bold")
for k, t in zip(col, ("Rojo: 20 % con mayor índice", "Ámbar: 30 % siguiente", "Verde: 50 % restante")): ax[0].plot([], [], color=col[k], lw=4, label=t)
ax[0].set_xlim(ext[:2]); ax[0].set_ylim(ext[2:]); ax[0].legend(loc="lower right"); ax[0].set(title="PE-30C junto a La Pampa: índice relativo de exposición (no mide el estado del pavimento)", xlabel="Este UTM 19S (m)", ylabel="Norte (m)")
ax[1].bar(np.arange(n)*.1+.05, R, .1, color=[col[c] for c in cl]); ax[1].set(xlim=(0, n/10), xlabel="km del piloto (oeste a este)", ylabel="Índice (0-100)"); ax[1].spines[["top", "right"]].set_visible(False)
fig.savefig(P / "mapa_riesgo.png", dpi=110)
for a in sorted(rows, key=lambda a: -a["riesgo"])[:12]: print(a["km_ini"], a["riesgo"], a["estabilidad"], a["factor_principal"], a["lat"], a["lon"])
