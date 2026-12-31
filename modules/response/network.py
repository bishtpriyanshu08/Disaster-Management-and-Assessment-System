"""OSM connectivity for classroom access scenarios. Never dispatch from this graph."""
import heapq
import math
import json
from pathlib import Path

EXAMPLE = Path(__file__).resolve().parents[2]/"data/examples"


def distance(a,b):
    dy = (a[0]-b[0])*111195
    dx = (a[1]-b[1])*111195*math.cos(math.radians((a[0]+b[0])/2))
    return math.hypot(dx,dy)


def simplify(data):
    ways=[]
    for item in data["elements"]:
        tags=item["tags"]
        if tags.get("access") in ("private","no") or tags.get("motor_vehicle")=="no":
            continue
        coords=[(p['lat'],p['lon']) for p in item['geometry']]
        one=tags.get('oneway','yes' if tags.get('junction')=='roundabout' else 'no')
        if one=='-1':
            coords.reverse()
        ways.append(dict(id=item['id'],name=tags.get('name',tags['highway']),
                         line=coords,one=one in ('-1','yes','1','true')))
    return dict(timestamp=data["osm3s"]["timestamp_osm_base"],ways=ways)


def fetch(point):
    import requests
    y,x=point
    box=f"{y-.018},{x-.021},{y+.018},{x+.021}"
    q='[out:json][timeout:20];way["highway"~"^(primary|secondary|tertiary|trunk|residential|unclassified|service)$"]('+box+');out geom;'
    r=requests.get("https://overpass.kumi.systems/api/interpreter", params={"data":q},timeout=30)
    r.raise_for_status()
    return simplify(r.json())


def route(ways, start, end, blocked=()):
    graph={}
    for way in ways:
        for p,q in zip(way["line"],way["line"][1:]):
            a,b=tuple(p),tuple(q)
            graph.setdefault(a,[])
            graph.setdefault(b,[])
            if way["id"] not in blocked:
                graph[a].append((b,way["id"]))
                if not way['one']:
                    graph[b].append((a,way["id"]))
    if not graph:
        return None
    u,v=[min(graph,key=lambda c:distance(c,target)) for target in (start,end)]
    gaps=[round(distance(u,start)),round(distance(v,end))]
    if max(gaps)>350:
        return None
    queue=[(0,u)]
    best={u:0}
    parent={}
    while queue:
        d,p=heapq.heappop(queue)
        if d>best[p]:
            continue
        if p==v:
            line=[p]
            links=[]
            while p!=u:
                p,road=parent[p]
                line.append(p)
                links.append(road)
            return dict(metres=round(d),line=line[::-1],ways=list(dict.fromkeys(links[::-1])),gaps=gaps)
        for q,road in graph[p]:
            new=d+distance(p,q)
            if new<best.get(q,float('inf')):
                best[q]=new
                parent[q]=(p,road)
                heapq.heappush(queue,(new,q))
    return None
