"""Localize sampled distortion and vertex overlap from the native binary record."""
import argparse
from bisect import bisect_right
from hashlib import sha256
import io
import json
from math import atan2, cos, dist, hypot, isfinite, pi, sin, tau
from pathlib import Path
import struct
import zipfile


# Four original raw inputs and archive locators in the R39 evidence bundle.
BASE = {
    "regular-profile-2-12-total": ("regular-profile","9ec6bdb97b99634ac7c6e5e95889f59171d5741d9a5086edea26ae12d62682a6"),
    "direct-regular-profile-2-24-total": ("direct-regular-profile","da74873d8be2beb63712a593ed524630b74b0787fb8c6ce462c4902a2b4dd9aa"),
    "regular-profile-3-12-total": ("refine","6b01c044fa291f06fd2e9f3a63919a8970882d8692f5c5fb930902cad4af4b53"),
    "direct-regular-profile-3-24-total": ("direct-refine","7b278befcf72ee1012e93f775a1b6904475ff7bd3d2e2e6bfa2c1bb9390af809"),
}


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def topology(width, strips):
    return [[a,b,b+width,a+width] for a in range(width*strips)
            for b in (a-a%width+(a+1)%width,)]


def read_points(f,count):
    raw = f.read(12*count)
    need(len(raw)==12*count,"truncated positions")
    pts = list(struct.iter_unpack("<fff",raw))
    need(all(isfinite(x) and isfinite(y) and isfinite(z) for x,y,z in pts),"nonfinite")
    return pts


def support(skin):
    # Recover the polygon orientation directly, without reading the driver.
    phi = atan2(skin[0][1],skin[0][0])
    axes = [(cos(phi+i*tau/48),sin(phi+i*tau/48)) for i in range(48)]
    heights,radii = [],[]
    for start in range(0,720,48):
        x,y,z = skin[start]
        r = hypot(x,y)
        need(r>0 and (not heights or z>heights[-1]),"unsupported slice")
        for (u,v),(a,b,c) in zip(axes,skin[start:start+48],strict=True):
            need(dist((u*r,v*r,z),(a,b,c))<1e-7,"non-coaxial support")
        heights.append(z)
        radii.append(r)
    return heights,radii,phi


def vertex_gap(p, model):
    # Signed radial gap to a co-oriented 48-gon, independent of the face oracle.
    heights,radii,phi = model
    x,y,z = p
    need(heights[0]<=z<=heights[-1],"outside support")
    j = min(len(heights)-2,bisect_right(heights,z)-1)
    t = (z-heights[j])/(heights[j+1]-heights[j])
    r = radii[j]+t*(radii[j+1]-radii[j])
    angle = (atan2(y,x)-phi)%(tau/48)-pi/48
    return hypot(x,y)-r*cos(pi/48)/cos(angle)


def normal(a,b,c):
    x,y,z = b[0]-a[0],b[1]-a[1],b[2]-a[2]
    p,q,r = c[0]-a[0],c[1]-a[1],c[2]-a[2]
    u,v,w = y*r-z*q,z*p-x*r,x*q-y*p
    return hypot(u,v,w),u*(a[0]+b[0]+c[0])+v*(a[1]+b[1]+c[1])


def split(quad,bit):
    a,b,c,d = quad
    return ((a,b,d),(b,c,d)) if bit else ((a,b,c),(a,c,d))


def unique(items):
    result = dict(items)
    need(len(result)==len(items),"duplicate header key")
    return result


def parse(blob):
    f = io.BytesIO(blob)
    h = json.loads(f.readline(),object_pairs_hook=unique)
    c = h["case"]
    n = c["mesh"]
    need(type(n) is int and n in (1,2,3) and h["fps"]==24 and type(h["units_m"]) in (int,float) and h["units_m"]==1,"scale or clock")
    w = 24*n
    quads = topology(w,10*n)
    nv = (10*n+1)*w
    for key,expected in (("faces",quads),("support_faces",topology(48,14)),
                         ("pins",list(range(nv-w,nv)))):
        need(json.dumps(h[key])==json.dumps(expected),"ordered topology")
    first = dict(hoop25=None,hoop50=None,area_half=None,inward=None,vertex_inside=None)
    counts = dict.fromkeys(first,0)
    worst = dict(hoop_pct=0.,area_ratio=1.,vertex_gap_mm=float("inf"))
    for frame in range(1,73):
        need(f.read(4)==struct.pack("<I",frame),"clock")
        model = support(read_points(f,720))
        pts = read_points(f,nv)
        bits = f.read(len(quads))
        need(len(bits)==len(quads) and max(bits)<=1,"diagonals")
        if frame==1:
            edges=[(i,i-i%w+(i+1)%w) for i in range(nv)]
            lengths=[dist(pts[i],pts[j]) for i,j in edges]
            need(min(lengths)>1e-9,"collapsed rest edge")
            # Evaluate both diagonals in the same starting geometry. Blender
            # can change the tessellation independently on every frame.
            cells = []
            for q in quads:
                options=[]
                for b in (0,1):
                    pair=[]
                    for i,j,k in split(q,b):
                        area,radial = normal(pts[i],pts[j],pts[k])
                        need(area>1e-15 and radial>0,"invalid rest orientation")
                        pair.append((i,j,k,area))
                    options.append(pair)
                cells.append(options)
        eps,p,q = max((abs(dist(pts[i],pts[j])/lengths[i]-1),i,j) for i,j in edges)
        gap,vertex = min((vertex_gap(p,model),i) for i,p in enumerate(pts))
        smallest = (float("inf"),)
        inward = None
        for face,(options,bit) in enumerate(zip(cells,bits,strict=True)):
            for sub,(i,j,k,rest) in enumerate(options[bit]):
                area,radial = normal(pts[i],pts[j],pts[k])
                if area/rest < smallest[0]:
                    smallest=(area/rest,face,sub,i,j,k)
                if radial < 0 and inward is None:
                    inward=(face,sub,i,j,k)
        worst["hoop_pct"]=max(worst["hoop_pct"],eps*100)
        worst["vertex_gap_mm"]=min(worst["vertex_gap_mm"],1000*gap)
        worst["area_ratio"]=min(worst["area_ratio"],smallest[0])

        def record(key,index,**details):
            counts[key]+=1
            if first[key] is None:
                first[key]=dict(frame=frame,ring=index//w,sector=index%w,**details)
        for key,limit in (("hoop25",.25),("hoop50",.50)):
            if eps>limit:
                record(key,p,edge=[p,q],absolute_pct=eps*100)
        if smallest[0]<.5:
            ratio,j,s,*tri=smallest
            record("area_half",j,triangle=2*j+s,vertices=tri,area_ratio=ratio)
        if inward:
            j,s,*tri=inward
            record("inward",j,triangle=2*j+s,vertices=tri)
        if gap < -1e-6:
            record("vertex_inside",vertex,vertex=vertex,gap_mm=1000*gap)
    need(not f.read(1),"trailing observations")
    return dict(case=c["id"],sha256=sha256(blob).hexdigest(),mesh=n,vertices=nv,
                first=first,frames=counts,extrema=worst)


def inspect(path):
    """Call on an externally authenticated compatible R39/R40 raw capture."""
    return parse(Path(path).read_bytes())


def original(root):
    out={}
    for name,(lane,digest) in BASE.items():
        with zipfile.ZipFile(Path(root)/("r39-"+lane+".zip")) as z:
            blob=z.read("raw/"+name+".bin")
        need(sha256(blob).hexdigest()==digest,"raw checksum")
        out[name]=parse(blob)
        need(out[name]["case"]==name,"case")
    return out


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("path",type=Path,help="R39 evidence directory or one raw .bin file")
    p=cli.parse_args().path
    result=original(p) if p.is_dir() else inspect(p)
    print(json.dumps(result,sort_keys=True,allow_nan=False))
