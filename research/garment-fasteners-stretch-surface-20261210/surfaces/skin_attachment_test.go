package surfaces

import (
 "math"
 "testing"
)
// This is an original barycentric geometry/UV witness for BODY-BOUND graphics.
// No independently deforming coating physics, UV seam crosswalk or skin biomechanics.
type V3 struct{X,Y,Z float64}
type V2 struct{U,V float64}
type Face struct{
 TopologyHash string
 FaceID int
 Position [3]V3
 UV [3]V2
}
type Attachment struct{
 TopologyHash string
 FaceID int
 Weights [3]float64
 Mode string // pigment or adhered_film
 ThicknessM float64
}
type Sample struct{World V3;UV V2}
func finite(f float64)bool{return !math.IsNaN(f)&&!math.IsInf(f,0)}
func Evaluate(face Face,link Attachment)(Sample,bool){
 if link.TopologyHash==""||face.TopologyHash!=link.TopologyHash||face.FaceID!=link.FaceID||face.FaceID<0{return Sample{},false}
 if link.Mode!="pigment"&&link.Mode!="adhered_film"{return Sample{},false}
 if !finite(link.ThicknessM)||link.ThicknessM<0{return Sample{},false}
 if link.Mode=="pigment"&&link.ThicknessM!=0{return Sample{},false}
 if link.Mode=="adhered_film"&&link.ThicknessM<=0{return Sample{},false}
 sum:=0.0
 for _,w:=range link.Weights{if !finite(w)||w<0||w>1{return Sample{},false};sum+=w}
 if math.Abs(sum-1)>1e-12{return Sample{},false}
 out:=Sample{}
 for i,w:=range link.Weights{
  p,uv:=face.Position[i],face.UV[i]
  for _,x:=range []float64{p.X,p.Y,p.Z,uv.U,uv.V}{if !finite(x){return Sample{},false}}
  out.World.X+=w*p.X;out.World.Y+=w*p.Y;out.World.Z+=w*p.Z
  out.UV.U+=w*uv.U;out.UV.V+=w*uv.V
 }
 return out,finite(out.World.X)&&finite(out.World.Y)&&finite(out.World.Z)&&finite(out.UV.U)&&finite(out.UV.V)
}
func fixture()Face{return Face{TopologyHash:"synthetic-topology-001",FaceID:7,
 Position:[3]V3{{0,0,0},{1,0,0},{0,1,0}},
 UV:[3]V2{{0,0},{1,0},{0,1}}}}
func tattoo()Attachment{return Attachment{TopologyHash:"synthetic-topology-001",FaceID:7,Weights:[3]float64{.2,.3,.5},Mode:"pigment",ThicknessM:0}}
func TestPaintSticksToDeformedSkinAcross72Frames(t *testing.T){
 f,a:=fixture(),tattoo()
 init,ok:=Evaluate(f,a);if !ok{t.Fatal("initial")}
 for frame:=0;frame<72;frame++{
  phase:=2*math.Pi*float64(frame)/72
  f.Position[0].Z=.02*math.Sin(phase)
  f.Position[1].X=1+.1*math.Sin(phase)
  f.Position[2].Y=1+.04*math.Cos(phase)
  r,ok:=Evaluate(f,a);if !ok{t.Fatalf("frame=%d",frame)}
  expected:=V3{.3*f.Position[1].X,.5*f.Position[2].Y,.2*f.Position[0].Z}
  if math.Abs(r.World.X-expected.X)>1e-12||math.Abs(r.World.Y-expected.Y)>1e-12||math.Abs(r.World.Z-expected.Z)>1e-12{t.Fatalf("world drift frame=%d %+v",frame,r)}
  if r.UV!=init.UV{t.Fatalf("UV drift frame=%d %+v",frame,r)}
 }
 t.Log("PASS_NARROW 72 animated synthetic triangle positions; stable pigment barycentric UV")
}
func TestAdheredFilmIsNotPigment(t *testing.T){
 f,a:=fixture(),tattoo()
 a.Mode="adhered_film";a.ThicknessM=.0002
 if _,ok:=Evaluate(f,a);!ok{t.Fatal("film denied")}
 a.Mode="pigment"
 if _,ok:=Evaluate(f,a);ok{t.Fatal("physical thickness masqueraded as zero-thickness pigment")}
}
func TestRebindAndMalformedSourceFailClosed(t *testing.T){
 f,a:=fixture(),tattoo()
 f.TopologyHash="remeshed";if _,ok:=Evaluate(f,a);ok{t.Fatal("topology changed without rebind")}
 f=fixture();f.FaceID=8;if _,ok:=Evaluate(f,a);ok{t.Fatal("face identity mismatch")}
 f=fixture();a.Weights=[3]float64{.4,.4,.4};if _,ok:=Evaluate(f,a);ok{t.Fatal("weights not normalized")}
 a=tattoo();a.Weights[0]=math.NaN();if _,ok:=Evaluate(f,a);ok{t.Fatal("NaN barycentric accepted")}
 a=tattoo();f.UV[1].U=math.Inf(1);if _,ok:=Evaluate(f,a);ok{t.Fatal("bad UV accepted")}
 a=tattoo();a.Mode="free_garment";if _,ok:=Evaluate(f,a);ok{t.Fatal("cloth layer wrongly treated as body-painted film")}
}
