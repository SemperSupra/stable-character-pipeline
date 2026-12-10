package uvrebind

import ("math"; "testing")

// UV atlas spatial correspondence for original-only surface paint after
// controlled remeshing. It intentionally rejects ambiguous UV islands/edges;
// it cannot establish a trusted skin body or solve adhesive film mechanics.
type UV struct{X,Y float64}
type V3 struct{X,Y,Z float64}
type Face struct{ID,Island int;UVs [3]UV;Ps [3]V3}
type Anchor struct{FaceID,Island int;Weights [3]float64}
func finite(v float64)bool{return !math.IsNaN(v)&&!math.IsInf(v,0)}
func barycentric(p UV, f Face)([3]float64,bool){
 a,b,c:=f.UVs[0],f.UVs[1],f.UVs[2]
 for _,v:=range []float64{p.X,p.Y,a.X,a.Y,b.X,b.Y,c.X,c.Y}{if !finite(v){return [3]float64{},false}}
 det:=(b.Y-c.Y)*(a.X-c.X)+(c.X-b.X)*(a.Y-c.Y)
 if math.Abs(det)<1e-12{return [3]float64{},false}
 w0:=((b.Y-c.Y)*(p.X-c.X)+(c.X-b.X)*(p.Y-c.Y))/det
 w1:=((c.Y-a.Y)*(p.X-c.X)+(a.X-c.X)*(p.Y-c.Y))/det
 w2:=1-w0-w1
 if math.Min(w0,math.Min(w1,w2))< -1e-9{return [3]float64{},false}
 return [3]float64{w0,w1,w2},true
}
func Locate(uv UV,island int,faces []Face)(Anchor,bool){
 count:=0;var out Anchor
 for _,f:=range faces{
  if f.Island!=island||f.ID<0{continue}
  w,ok:=barycentric(uv,f);if !ok{continue}
  count++;out=Anchor{f.ID,island,w}
 }
 return out,count==1
}
func World(f Face,a Anchor)(V3,bool){
 if f.ID!=a.FaceID||f.Island!=a.Island{return V3{},false}
 sum:=0.0;out:=V3{}
 for i,w:=range a.Weights{
  if !finite(w)||w<0||w>1{return V3{},false}
  p:=f.Ps[i];for _,v:=range []float64{p.X,p.Y,p.Z}{if !finite(v){return V3{},false}}
  out.X+=w*p.X;out.Y+=w*p.Y;out.Z+=w*p.Z;sum+=w
 }
 return out,math.Abs(sum-1)<1e-8
}
func refined(t float64)[]Face{
 pos:=func(u,v float64)V3{return V3{u+.04*math.Sin(t),v+.02*math.Cos(t),.1*math.Sin(t)+.01*u+.02*v}}
 a,b,c,m:=UV{0,0},UV{1,0},UV{0,1},UV{.5,0}
 return []Face{
  {ID:11,Island:1,UVs:[3]UV{a,m,c},Ps:[3]V3{pos(0,0),pos(.5,0),pos(0,1)}},
  {ID:12,Island:1,UVs:[3]UV{m,b,c},Ps:[3]V3{pos(.5,0),pos(1,0),pos(0,1)}},
 }
}
func TestOriginalUVRebind72Frames(t *testing.T){
 samples:=[]UV{{.2,.4},{.7,.15}}
 for frame:=0;frame<72;frame++{
  time:=2*math.Pi*float64(frame)/72
  faces:=refined(time)
  for _,uv:=range samples{
   a,ok:=Locate(uv,1,faces);if !ok{t.Fatalf("failed rebind frame=%d uv=%+v",frame,uv)}
   var f Face;for _,ff:=range faces{if ff.ID==a.FaceID{f=ff}}
   world,ok:=World(f,a);if !ok{t.Fatal("world")}
   expect:=V3{uv.X+.04*math.Sin(time),uv.Y+.02*math.Cos(time),.1*math.Sin(time)+.01*uv.X+.02*uv.Y}
   if math.Abs(world.X-expect.X)>1e-9||math.Abs(world.Y-expect.Y)>1e-9||math.Abs(world.Z-expect.Z)>1e-9{t.Fatalf("rebind error frame=%d actual=%+v expected=%+v",frame,world,expect)}
  }
 }
 t.Log("PASS_NARROW two original UV paint anchors rebound across 72 motion samples with exact linear world-space deformation")
}
func TestSeamAndTopologyAmbiguityFailClosed(t *testing.T){
 faces:=refined(.4)
 // Exact common interior edge: two valid mappings => no automatic ownership.
 if _,ok:=Locate(UV{.3,.4},1,faces);ok{t.Fatal("ambiguous shared edge accepted")}
 if _,ok:=Locate(UV{.2,.4},2,faces);ok{t.Fatal("incorrect UV island accepted")}
 duplicated:=append([]Face{},faces...)
 f:=faces[0];f.ID=21;duplicated=append(duplicated,f)
 if _,ok:=Locate(UV{.2,.4},1,duplicated);ok{t.Fatal("overlapping UV ownership accepted")}
 if _,ok:=Locate(UV{.4,.9},1,faces);ok{t.Fatal("outside atlas accepted")}
 if _,ok:=Locate(UV{math.NaN(),.1},1,faces);ok{t.Fatal("nonfinite UV accepted")}
 bad:=faces[0];bad.UVs[1]=bad.UVs[0];bad.UVs[2]=bad.UVs[0]
 if _,ok:=barycentric(UV{0,0},bad);ok{t.Fatal("degenerate triangle accepted")}
}
