package hybrid

import ("math";"testing")

// Original reduced-order plate-on-fabric hinge/elastic tension reference.
// Not rigid-body dynamics, impact armor certification or actual FEM.
type Connection struct{RestAngleRad,HingeStiffnessNmRad,SoftStiffnessNPerM,LoadLeverM float64;PhysicalMassKg float64}
type Witness struct{MomentNm,SoftTensionN,ReactionN float64}
func finite(v float64)bool{return !math.IsNaN(v)&&!math.IsInf(v,0)}
func (c Connection) Valid()bool{
 for _,v:=range []float64{c.RestAngleRad,c.HingeStiffnessNmRad,c.SoftStiffnessNPerM,c.LoadLeverM,c.PhysicalMassKg}{if !finite(v){return false}}
 return c.HingeStiffnessNmRad>0&&c.SoftStiffnessNPerM>0&&c.LoadLeverM>0&&c.PhysicalMassKg>0
}
func (c Connection) Load(angleRad,softStrain,opacity float64)(Witness,bool){
 if !c.Valid()||!finite(angleRad)||!finite(softStrain)||!finite(opacity)||opacity<0||opacity>1||softStrain<0{return Witness{},false}
 moment:=c.HingeStiffnessNmRad*(angleRad-c.RestAngleRad)
 tension:=c.SoftStiffnessNPerM*softStrain
 // Load transferred by mechanical hinge/soft substrate; no visual opacity.
 reaction:=math.Abs(moment)/c.LoadLeverM+tension
 return Witness{moment,tension,reaction},finite(reaction)
}
func plate()Connection{return Connection{RestAngleRad:0,HingeStiffnessNmRad:12,SoftStiffnessNPerM:80,LoadLeverM:.1,PhysicalMassKg:1.5}}
func TestInvisibleArmorSupportStillTransfersLoad(t *testing.T){
 c:=plate()
 for frame:=0;frame<72;frame++{
  angle:=.25*math.Sin(2*math.Pi*float64(frame)/72)
  ref,ok:=c.Load(angle,.07,0);if !ok{t.Fatal("hidden plate rejected")}
  for _,opacity:=range []float64{.01,.25,.50,.75,1}{
   candidate,ok:=c.Load(angle,.07,opacity)
   if !ok||candidate!=ref{t.Fatal("visible state changed mechanical load",frame,opacity)}
  }
 }
 t.Log("PASS_NARROW 72 original rigid-on-soft motion frames invariant to continuous opacity")
}
func TestPlateAndHingeParametersCrossed(t *testing.T){
 n:=0
 for _,stiffness:=range []float64{3,12,30}{
  for _,lever:=range []float64{.05,.10,.2}{
   for _,strain:=range []float64{0,.05,.15,.3}{
    c:=plate();c.HingeStiffnessNmRad=stiffness;c.LoadLeverM=lever
    r,ok:=c.Load(.2,strain,.5)
    if !ok||r.ReactionN<r.SoftTensionN||r.SoftTensionN<0{t.Fatal(c,r)}
    n++
   }
  }
 }
 if n!=36{t.Fatal("DOE count",n)}
 t.Log("PASS_NARROW 36 original rigid-soft coupling parameter cells")
}
func TestHingeDirectionAndPhysicalMassRemainIndependent(t *testing.T){
 c:=plate();a,_:=c.Load(.3,.1,1);b,_:=c.Load(-.3,.1,0)
 if a.MomentNm<=0||b.MomentNm>=0||a.ReactionN!=b.ReactionN{t.Fatal("hinge response is not symmetric",a,b)}
 if c.PhysicalMassKg<=0{t.Fatal("positive physical mass lost")}
}
func TestInvalidHybridInputFailsClosed(t *testing.T){
 c:=plate()
 mutants:=[]Connection{}
 x:=c;x.LoadLeverM=0;mutants=append(mutants,x)
 x=c;x.HingeStiffnessNmRad=math.NaN();mutants=append(mutants,x)
 x=c;x.PhysicalMassKg=0;mutants=append(mutants,x)
 for i,m:=range mutants{if _,ok:=m.Load(.2,.1,.5);ok{t.Fatalf("invalid hybrid %d accepted",i)}}
 if _,ok:=c.Load(.3,.2,-.01);ok{t.Fatal("negative alpha admitted")}
 if _,ok:=c.Load(.3,.2,1.01);ok{t.Fatal("alpha over one admitted")}
 if _,ok:=c.Load(.3,-.2,0);ok{t.Fatal("negative strain accepted")}
}
