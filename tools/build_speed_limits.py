"""Build OSM speed-limit tiles from a local Mississippi PBF; requires osmium.
Run: python tools/build_speed_limits.py mississippi-latest.osm.pbf
OSM data copyright OpenStreetMap contributors, ODbL.
"""
import osmium, json, math, re, sys
from pathlib import Path
from collections import defaultdict
tiles = defaultdict(list)
class Roads(osmium.SimpleHandler):
    def way(self,w):
        if not w.tags.get('highway'): return
        raw=w.tags.get('maxspeed','')
        m=re.fullmatch(r'(\d+) mph',raw)
        if not m or any(w.tags.get(k) for k in ('maxspeed:conditional','maxspeed:forward','maxspeed:backward','maxspeed:variable')): return
        speed=int(m[1])
        if not 5<=speed<=85: return
        for i in range(1,len(w.nodes)):
            a,b=w.nodes[i-1],w.nodes[i]
            if not a.location.valid() or not b.location.valid(): continue
            x,y,u,v=a.lon,a.lat,b.lon,b.lat
            row=[round(x,6),round(y,6),round(u,6),round(v,6),speed]
            for i in range(math.floor(min(x,u)*10),math.floor(max(x,u)*10)+1):
                for j in range(math.floor(min(y,v)*10),math.floor(max(y,v)*10)+1):
                    tiles[i,j].append(row)
Roads().apply_file(sys.argv[1],locations=True)
out=Path('speed-data');out.mkdir(exist_ok=True)
for (i,j),rows in tiles.items():
    (out/f'{i}_{j}.json').write_text(json.dumps(rows,separators=(',',':')))
(out/'source.json').write_text(json.dumps({'source':'OpenStreetMap contributors','license':'ODbL','url':'https://www.openstreetmap.org/copyright','tiles':len(tiles)}))
print('Built',len(tiles),'tiles')
