package contact

import (
 "math"
 "testing"
 "scp.local/garment-anatomy-boundary-r11/boundary"
)
func patch(frame int,reverse bool)boundary.Surface{
 s:=boundary.Surface{Source:boundary.Source{
  CanonicalID:"original-skin-proxy",TopologySHA256:"4090a9f11460461437e4249e6a16aa5bccdf7f7391d34a1c18af8e5470316f55",
  Coordinate:boundary.CoordinateFrame,Units:boundary.Unit,
  Coverage:"external_skin",Rights:"original_synthetic",Frame:frame},
  Vertices:[]boundary.Vec3{{X:0,Y:0,Z:0},{X:1,Y:0,Z:0},{X:0,Y:1,Z:0}},
  Triangles:[]boundary.Triangle{{0,1,2}},TriangleRegions:[]string{"original-skin-patch"}}
 if reverse{s.Triangles[0]=boundary.Triangle{0,2,1};s.Source.TopologySHA256="8480227d11a0614c64d9607fcfb14c2eee29f8c8d6cbce65eb2057759e38385c"}
 return s
}
func TestTriangleInteriorSignedClearanceAcross72Frames(t *testing.T){
 for frame:=0;frame<72;frame++{
  s:=patch(frame,false)
  z:=.003+.001*math.Sin(float64(frame)*math.Pi/36)
  contact,e:=boundary.PointOnTriangleNormal(s,0,boundary.Vec3{X:.3,Y:.3,Z:z})
  if e!=nil||!contact.ProjectionInsideTriangle||
    math.Abs(contact.SignedPlaneClearanceM-z)>1e-12||contact.Frame!=frame{
    t.Fatal("triangle-interior contact drift",frame,contact,e)
  }
  below,e:=boundary.PointOnTriangleNormal(s,0,boundary.Vec3{X:.3,Y:.3,Z:-z})
  if e!=nil||below.SignedPlaneClearanceM>=0{t.Fatal("negative signed clearance lost",frame,e)}
 }
 t.Log("PASS_NARROW 72 exact original triangle-interior signed-plane queries; NOT true closed-body contact")
}
func TestWindingAndOutsideProjectionFalsifiers(t *testing.T){
 p:=boundary.Vec3{X:.3,Y:.3,Z:.02}
 a,e:=boundary.PointOnTriangleNormal(patch(0,false),0,p);if e!=nil{t.Fatal(e)}
 b,e:=boundary.PointOnTriangleNormal(patch(0,true),0,p);if e!=nil{t.Fatal(e)}
 if math.Abs(a.SignedPlaneClearanceM+b.SignedPlaneClearanceM)>1e-12{
  t.Fatal("signed normal orientation not preserved",a,b)
 }
 outside:=boundary.Vec3{X:.85,Y:.85,Z:.02}
 got,e:=boundary.PointOnTriangleNormal(patch(0,false),0,outside)
 if e==nil||got.ProjectionInsideTriangle{t.Fatal("external projected point falsely accepted",got)}
}
func TestTriangleRegionInvalidityFailsClosed(t *testing.T){
 s:=patch(0,false)
 attempts:=[]boundary.Surface{}
 v:=s;v.Vertices[2]=boundary.Vec3{X:2,Y:0,Z:0};attempts=append(attempts,v)
 v=patch(0,false);v.Triangles[0]=boundary.Triangle{0,0,1};attempts=append(attempts,v)
 v=patch(0,false);v.TriangleRegions[0]="";attempts=append(attempts,v)
 v=patch(0,false);v.Source.Coverage="musculoskeletal_reference";attempts=append(attempts,v)
 v=patch(0,false);v.Vertices[0].Z=math.NaN();attempts=append(attempts,v)
 for i,b:=range attempts{if _,e:=boundary.PointOnTriangleNormal(b,0,boundary.Vec3{X:.1,Y:.1,Z:.1});e==nil{t.Fatalf("invalid anatomy triangle %d accepted",i)}}
}
