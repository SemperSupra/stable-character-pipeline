package anchors

import (
 "fmt"
 "math"
 "strings"
 "testing"
 "scp.local/garment-anatomy-boundary-r11/boundary"
)
func skin(frame int,scale float64)boundary.Surface{
 s:=boundary.Source{CanonicalID:"original-fictional-adult-A",TopologySHA256:strings.Repeat("a",64),
  RigSHA256:strings.Repeat("b",64),Coordinate:boundary.CoordinateFrame,Units:boundary.Unit,
  Coverage:"external_skin",Rights:"original_synthetic",Frame:frame}
 z:=.005*math.Sin(float64(frame)*math.Pi/36)
 return boundary.Surface{Source:s,Vertices:[]boundary.Vec3{
  {X:0,Y:0,Z:z},{X:scale,Y:0,Z:z},{X:0,Y:scale,Z:z},{X:scale,Y:scale,Z:z}},
  Triangles:[]boundary.Triangle{{0,1,2},{1,3,2}},TriangleRegions:[]string{"torso","torso"}}
}
func anchor()boundary.Anchor{return boundary.Anchor{ID:"original-sternum-region-proxy",Region:"torso",
 CanonicalID:"original-fictional-adult-A",TopologySHA256:strings.Repeat("a",64),
 Triangle:0,Barycentric:[3]float64{.2,.3,.5}}}
func Test72FrameMorphologyAndBarycentricAnchor(t *testing.T){
 a:=anchor();count:=0
 for frame:=0;frame<72;frame++{
  morph:=1+.18*math.Sin(math.Pi*float64(frame)/36)
  s:=skin(frame,morph)
  p,err:=a.WorldPoint(s)
  if err!=nil{t.Fatal(frame,err)}
  if math.Abs(p.X-.3*morph)>1e-12||math.Abs(p.Y-.5*morph)>1e-12||
   math.Abs(p.Z-.005*math.Sin(math.Pi*float64(frame)/36))>1e-12{
   t.Fatalf("anchor lost morphological correspondence f=%d %+v",frame,p)
  }
  if s.Source.CanonicalID!="original-fictional-adult-A"{t.Fatal("identity overwritten")}
  count++
 }
 if count!=72{t.Fatal("frame census",count)}
 t.Log("PASS_NARROW 72 morphing original skin frames, stable barycentric attachment; no real sternum registered")
}
func TestSourceRightsCoverageAndAxisFailure(t *testing.T){
 s:=skin(0,1);a:=anchor()
 if _,err:=a.WorldPoint(s);err!=nil{t.Fatal(err)}
 altered:=[]boundary.Surface{}
 x:=s;x.Source.Coverage="musculoskeletal_reference";altered=append(altered,x)
 x=s;x.Source.Rights="reference_only";altered=append(altered,x)
 x=s;x.Source.Coordinate="Y_UP";altered=append(altered,x)
 x=s;x.Source.Units="mm";altered=append(altered,x)
 x=s;x.Source.TopologySHA256=strings.Repeat("0",64);altered=append(altered,x)
 x=s;x.Vertices=[]boundary.Vec3{{X:0,Y:0,Z:0},{X:1,Y:0,Z:0},{X:2,Y:0,Z:0}};altered=append(altered,x)
 for i,b:=range altered{
  if _,err:=a.WorldPoint(b);err==nil{t.Fatalf("unadmitted skin/source mutation %d accepted",i)}
 }
 t.Log("PASS_NARROW reference-only Écorché-like skeleton cannot masquerade as an external body collider")
}
func TestWrongAnatomicalIDAndTopologyChangeFail(t *testing.T){
 s:=skin(1,1);a:=anchor()
 variants:=[]boundary.Anchor{}
 x:=a;x.CanonicalID="original-fictional-adult-B";variants=append(variants,x)
 x=a;x.TopologySHA256=strings.Repeat("b",64);variants=append(variants,x)
 x=a;x.Region="left_knee";variants=append(variants,x)
 x=a;x.Triangle=99;variants=append(variants,x)
 x=a;x.Barycentric=[3]float64{.1,.2,.3};variants=append(variants,x)
 x=a;x.Barycentric=[3]float64{.4,-.1,.7};variants=append(variants,x)
 x=a;x.Barycentric=[3]float64{math.NaN(),.1,.9};variants=append(variants,x)
 for i,q:=range variants{if _,e:=q.WorldPoint(s);e==nil{t.Fatal(fmt.Sprintf("stale/wrong anchor %d accepted",i))}}
}
