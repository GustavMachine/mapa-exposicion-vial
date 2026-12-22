"""Corredor de 25 km de la PE-30C: eje en UTM 19S, Sentinel-2 (2017, 2026) y relieve Copernicus GLO-30."""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, rasterio, requests
from rasterio.io import MemoryFile
from rasterio.merge import merge
from pyproj import Transformer
from shapely.geometry import LineString, Point
from shapely.ops import linemerge, substring
sys.path.insert(0, str(Path(__file__).parent))
from cdse_auth import get_token, ROOT
D = ROOT / "piloto" / "datos"
T = Transformer.from_crs(4326, 32719, always_xy=True)
osm = json.loads((D / "osm.json").read_text(encoding="utf-8"))
line = linemerge([LineString([T.transform(*c) for c in v["coords"]]) for v in osm["vias"]])
assert line.geom_type == "LineString", "El eje no es continuo"
if line.coords[0][0] > line.coords[-1][0]: line = LineString(line.coords[::-1])
mid = line.project(Point(*T.transform(-70.0011779, -12.9617474)))
a = max(0, min(mid - 12500, line.length - 25000))
eje = substring(line, a, a + 25000)
print(f"via disponible {line.length/1000:.1f} km; piloto {eje.length/1000:.1f} km; distancia a La Pampa (OSM) {line.distance(Point(*T.transform(-70.0011779, -12.9617474)))/1000:.1f} km")
(D / "eje.json").write_text(json.dumps(list(eje.coords)))
b = eje.bounds
X0, Y0, X1, Y1 = (int(np.floor((b[0]-1500)/30)*30), int(np.floor((b[1]-1500)/30)*30), int(np.ceil((b[2]+1500)/30)*30), int(np.ceil((b[3]+1500)/30)*30))
XM = X0 + round((X1 - X0) / 60) * 30
S2 = '''//VERSION=3
function setup(){return{input:[{bands:["B02","B03","B04","B08","B11","SCL","dataMask"]}],output:{bands:7,sampleType:"UINT16"}}}
function evaluatePixel(s){return[s.B02*10000,s.B03*10000,s.B04*10000,s.B08*10000,s.B11*10000,s.SCL,s.dataMask]}'''
DEM = '''//VERSION=3
function setup(){return{input:["DEM","dataMask"],output:{bands:2,sampleType:"FLOAT32"}}}
function evaluatePixel(s){return[s.DEM,s.dataMask]}'''
tok = get_token()["access_token"]
def req(job):
    name, (x0, x1) = job
    if name == "dem":
        data, res, ev = {"type": "dem", "dataFilter": {"demInstance": "COPERNICUS_30"}, "processing": {"upsampling": "BILINEAR"}}, 30, DEM
    else:
        data, res, ev = {"type": "sentinel-2-l2a", "dataFilter": {"timeRange": {"from": f"{name}T00:00:00Z", "to": f"{name}T23:59:59Z"}}}, 10, S2
    r = requests.post("https://sh.dataspace.copernicus.eu/api/v1/process", timeout=(10, 50),
        headers={"Authorization": f"Bearer {tok}", "Accept": "image/tiff"},
        json={"input": {"bounds": {"bbox": [x0, Y0, x1, Y1], "properties": {"crs": "http://www.opengis.net/def/crs/EPSG/0/32719"}}, "data": [data]},
              "output": {"resx": res, "resy": res, "responses": [{"identifier": "default", "format": {"type": "image/tiff"}}]}, "evalscript": ev})
    if r.status_code != 200: raise RuntimeError(f"{name} HTTP {r.status_code} {r.text[:300]}")
    return r.content
jobs = [(n, h) for n in ("2017-08-23", "2026-08-26", "dem") for h in ((X0, XM), (XM, X1))]
with ThreadPoolExecutor(3) as ex: out = list(ex.map(req, jobs))
for i, n in enumerate(("2017-08-23", "2026-08-26", "dem")):
    srcs = [MemoryFile(c).open() for c in out[2*i:2*i+2]]
    arr, tr = merge(srcs)
    f = D / (f"{n}.tif" if n == "dem" else f"S2_{n}.tif")
    with rasterio.open(f, "w", driver="GTiff", width=arr.shape[2], height=arr.shape[1], count=arr.shape[0], dtype=arr.dtype, crs=32719, transform=tr, compress="deflate") as d: d.write(arr)
    msg = f"{f.name} {arr.shape} sin dato {100*(arr[-1]==0).mean():.2f}%"
    if n == "dem": msg += f" cota {arr[0].min():.0f}-{arr[0].max():.0f} m"
    else: msg += f" nubes/sombra/cirro {100*np.isin(arr[5],[3,8,9,10]).mean():.2f}%"
    print(msg)
