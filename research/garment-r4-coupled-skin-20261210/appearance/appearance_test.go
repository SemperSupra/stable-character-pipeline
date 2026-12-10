package appearance

import ("errors";"math";"testing")

// Appearance layers change an authored optical state, never canonical body shape.
// Independent physical garments and finite adhered films are not valid layers.
type Layer struct{
 ID,Kind,GeometrySHA,UVIsland string
 Start,End int
 Color [3]float64
 Opacity,Roughness,ThicknessM float64
}
func finite(v float64)bool{return !math.IsNaN(v)&&!math.IsInf(v,0)}
func (l Layer) Validate()error{
 if l.ID==""||l.GeometrySHA==""||l.UVIsland==""||l.Start<0||l.End<l.Start{return errors.New("missing source/time")}
 for _,v:=range l.Color{if !finite(v)||v<0||v>1{return errors.New("bad color")}}
 if !finite(l.Opacity)||l.Opacity<0||l.Opacity>1||!finite(l.Roughness)||l.Roughness<0||l.Roughness>1||!finite(l.ThicknessM)||l.ThicknessM<0{return errors.New("invalid optical/mechanical field")}
 switch l.Kind{
 case "tattoo","makeup","body_paint":
  if l.ThicknessM!=0{return errors.New("physical film mislabeled as zero-thickness pigment")}
 case "physical_film":
  if l.ThicknessM<=0{return errors.New("physical film needs positive thickness")}
 case "elastic_garment":return errors.New("independent garment not a skin pigment")
 default:return errors.New("unsupported appearance type")
 }
 return nil
}
func Composite(base [3]float64,ls []Layer,geometrySHA,uvIsland string,frame int)([3]float64,error){
 for _,x:=range base{if !finite(x)||x<0||x>1{return [3]float64{},errors.New("bad skin color")}}
 if geometrySHA==""||uvIsland==""||frame<0{return [3]float64{},errors.New("invalid source")}
 seen:=map[string]bool{}
 for _,l:=range ls{
  if err:=l.Validate();err!=nil{return [3]float64{},err}
  if seen[l.ID]{return [3]float64{},errors.New("duplicate layer")};seen[l.ID]=true
  if l.GeometrySHA!=geometrySHA||l.UVIsland!=uvIsland{return [3]float64{},errors.New("rebind required")}
  if l.Kind=="physical_film"{return [3]float64{},errors.New("mechanical film solver required")}
  if frame<l.Start||frame>l.End{continue}
  for i:=range base{base[i]=l.Opacity*l.Color[i]+(1-l.Opacity)*base[i]}
 }
 return base,nil
}
func tattoo()Layer{return Layer{ID:"tattoo-1",Kind:"tattoo",GeometrySHA:"original-topology-1",UVIsland:"arm",Start:0,End:144,Color:[3]float64{.8,.1,.2},Opacity:.5,Roughness:.65}}
func makeup()Layer{return Layer{ID:"makeup-1",Kind:"makeup",GeometrySHA:"original-topology-1",UVIsland:"arm",Start:24,End:48,Color:[3]float64{.1,.4,.7},Opacity:.3,Roughness:.3}}
func TestPersistentAppearanceAndTemporaryMakeupOrder(t *testing.T){
 base:=[3]float64{.2,.25,.3};ls:=[]Layer{tattoo(),makeup()}
 initial,e:=Composite(base,ls,"original-topology-1","arm",0);if e!=nil||math.Abs(initial[0]-.5)>1e-12{t.Fatal(initial,e)}
 applied,e:=Composite(base,ls,"original-topology-1","arm",36)
 if e!=nil||math.Abs(applied[0]-(.3*.1+.7*.5))>1e-12{t.Fatal(applied,e)}
 after,e:=Composite(base,ls,"original-topology-1","arm",72);if e!=nil||after!=initial{t.Fatal("temporary makeup did not expire",after,e)}
 reversed,e:=Composite(base,[]Layer{makeup(),tattoo()},"original-topology-1","arm",36)
 if e!=nil||reversed==applied{t.Fatal("appearance compositing order lost")}
 if base!=[3]float64{.2,.25,.3}{t.Fatal("canonical appearance mutated")}
}
func TestOriginal72FrameAppearanceTimeline(t *testing.T){
 base:=[3]float64{.18,.25,.34};active:=0
 for frame:=0;frame<72;frame++{
  got,err:=Composite(base,[]Layer{tattoo(),makeup()},"original-topology-1","arm",frame)
  if err!=nil{t.Fatal(err)}
  if frame>=24&&frame<=48{active++}else if math.Abs(got[0]-(.5*.8+.5*.18))>1e-12{t.Fatal("time-independent tattoo drift")}
 }
 if active!=25{t.Fatal("window",active)}
 t.Log("PASS_NARROW 72 original appearance frames, 25 with temporary makeup")
}
func TestFilmGarmentAndMalformedAppearanceRefused(t *testing.T){
 base:=[3]float64{.2,.2,.2};origin:=tattoo();invalid:=[]Layer{}
 x:=origin;x.ThicknessM=.0001;invalid=append(invalid,x)
 x=origin;x.Kind="physical_film";invalid=append(invalid,x)
 x=origin;x.Kind="elastic_garment";invalid=append(invalid,x)
 x=origin;x.Opacity=math.NaN();invalid=append(invalid,x)
 x=origin;x.Start=50;x.End=2;invalid=append(invalid,x)
 x=origin;x.Color[0]=-1;invalid=append(invalid,x)
 x=origin;x.GeometrySHA="remeshed";invalid=append(invalid,x)
 x=origin;x.UVIsland="wrong-island";invalid=append(invalid,x)
 for i,l:=range invalid{if _,err:=Composite(base,[]Layer{l},origin.GeometrySHA,origin.UVIsland,36);err==nil{t.Fatalf("invalid layer accepted %d",i)}}
 if _,err:=Composite(base,[]Layer{origin,origin},origin.GeometrySHA,origin.UVIsland,36);err==nil{t.Fatal("duplicated layer accepted")}
}
