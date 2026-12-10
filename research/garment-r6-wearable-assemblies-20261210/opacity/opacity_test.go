package opacity

import ("math";"testing")

// Authored display opacity is NOT optical transmission or existence.
// Separate components retain positive mass and live collision even at zero alpha.
type Layer struct {
 ID,MaterialID,SourceSHA string
 Opacity,PhysicalTransmission,MassKg float64
 MechanicalActive,DesignHidden bool
}
func finite(v float64)bool{return !math.IsNaN(v)&&!math.IsInf(v,0)}
func valid(l Layer)bool{
 if l.ID==""||l.MaterialID==""||l.SourceSHA==""||!finite(l.Opacity)||l.Opacity<0||l.Opacity>1||
    !finite(l.PhysicalTransmission)||l.PhysicalTransmission<0||l.PhysicalTransmission>1||
    !finite(l.MassKg)||l.MassKg<=0{return false}
 return true
}
func Composite(background,foreground,alpha float64)(float64,bool){
 if !finite(background)||!finite(foreground)||!finite(alpha)||background<0||foreground<0||background>1||foreground>1||alpha<0||alpha>1{return 0,false}
 return alpha*foreground+(1-alpha)*background,true
}
func RenderOpacity(l Layer)(float64,bool){
 if !valid(l){return 0,false}
 if l.DesignHidden{return 0,true}
 return l.Opacity,true
}
func ExportAlphaMode(l Layer)(string,bool){
 if !valid(l){return "",false}
 // glTF BLEND = alpha coverage/compositing; PBR transmission is a separate
 // property. This is an authoring/export classification, not a glTF exporter.
 if l.Opacity<1{return "BLEND",true}
 return "OPAQUE",true
}
func original()Layer{return Layer{ID:"support-1",MaterialID:"synthetic-fabric",SourceSHA:"original-source-sha",Opacity:1,PhysicalTransmission:0,MassKg:.15,MechanicalActive:true}}
func TestContinuousOpacity101Stops(t *testing.T){
 base:=original()
 previous:=-1.
 for i:=0;i<=100;i++{
  base.Opacity=float64(i)/100
  a,ok:=RenderOpacity(base)
  if !ok||a<previous||math.Abs(a-base.Opacity)>1e-14{t.Fatalf("step %d: alpha %g valid %v",i,a,ok)}
  got,ok:=Composite(.2,.8,a)
  if !ok||math.Abs(got-(.2+.6*float64(i)/100))>1e-12{t.Fatalf("compositing %d: %g",i,got)}
  mode,ok:=ExportAlphaMode(base)
  if !ok||(i<100&&mode!="BLEND")||(i==100&&mode!="OPAQUE"){t.Fatal("export mode",i,mode)}
  previous=a
 }
 t.Log("PASS_NARROW 101 continuous opacity stops including endpoints 0.0 and 1.0")
}
func TestInvisibleDesignLayerRetainsPhysics72Frames(t *testing.T){
 layer:=original()
 for frame:=0;frame<72;frame++{
  layer.Opacity=.5+.5*math.Sin(2*math.Pi*float64(frame)/72)
  layer.DesignHidden=true
  a,ok:=RenderOpacity(layer)
  if !ok||a!=0||!layer.MechanicalActive||layer.MassKg!=.15{t.Fatalf("hidden physical component lost frame=%d",frame)}
  layer.DesignHidden=false
  shown,ok:=RenderOpacity(layer)
  if !ok||math.Abs(shown-layer.Opacity)>1e-12{t.Fatal("authoring visibility changed physical material")}
 }
 t.Log("PASS_NARROW 72 keyed frames: hidden support remained mechanically active")
}
func TestOpticalTransmissionIsNotAlphaCoverage(t *testing.T){
 l:=original();l.PhysicalTransmission=.85
 l.Opacity=1
 mode,ok:=ExportAlphaMode(l)
 if !ok||mode!="OPAQUE"{t.Fatal("transmission wrongly exported as alpha blend")}
 l.Opacity=0
 if a,ok:=RenderOpacity(l);!ok||a!=0||l.PhysicalTransmission!=.85||!l.MechanicalActive{t.Fatal("visual opacity destroyed optical/mechanical fields")}
}
func TestMalformedAndNonfiniteFailures(t *testing.T){
 source:=original()
 cases:=[]Layer{}
 for _,mutation:=range []func(*Layer){
  func(x *Layer){x.Opacity=math.NaN()},
  func(x *Layer){x.Opacity=-.1},
  func(x *Layer){x.Opacity=1.01},
  func(x *Layer){x.PhysicalTransmission=math.Inf(1)},
  func(x *Layer){x.MassKg=0},
  func(x *Layer){x.SourceSHA=""},
 }{c:=source;mutation(&c);cases=append(cases,c)}
 for i,c:=range cases{if _,ok:=RenderOpacity(c);ok{t.Fatalf("bad material %d accepted",i)}}
 if _,ok:=Composite(.2,.5,math.NaN());ok{t.Fatal("nonfinite compositing accepted")}
}
