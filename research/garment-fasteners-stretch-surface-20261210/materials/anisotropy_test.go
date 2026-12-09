package materials

import (
 "math"
 "testing"
)

// All values are illustrative mechanical coefficients, NOT named fabrics.
// Distinct warp/weft laws allow a reproducible directional baseline.
type Profile struct{
 WarpLinearNPerM,WeftLinearNPerM,WarpCubicNPerM,WeftCubicNPerM float64
 ShearNPerM,BendNm,MassKgPerM2,ThicknessM,Friction,Damping float64
}
func (p Profile) Valid()bool{
 v:=[]float64{p.WarpLinearNPerM,p.WeftLinearNPerM,p.WarpCubicNPerM,p.WeftCubicNPerM,p.ShearNPerM,p.BendNm,p.MassKgPerM2,p.ThicknessM,p.Friction,p.Damping}
 for _,x:=range v{if math.IsNaN(x)||math.IsInf(x,0)||x<0{return false}}
 return p.WarpLinearNPerM>0&&p.WeftLinearNPerM>0&&p.ShearNPerM>0&&p.MassKgPerM2>0&&p.ThicknessM>0
}
type Response struct{WarpTensionNPerM,WeftTensionNPerM,ShearNPerM float64}
func tension(linear,cubic,strain float64)float64{
 if strain<0{return 0} // wrinkling/buckling under compression is NOT represented.
 return linear*strain+cubic*strain*strain*strain
}
func ResponseAt(p Profile,warpStrain,weftStrain,shear float64)(Response,bool){
 if !p.Valid(){return Response{},false}
 for _,v:=range []float64{warpStrain,weftStrain,shear}{if math.IsNaN(v)||math.IsInf(v,0)||math.Abs(v)>2{return Response{},false}}
 r:=Response{tension(p.WarpLinearNPerM,p.WarpCubicNPerM,warpStrain),
 tension(p.WeftLinearNPerM,p.WeftCubicNPerM,weftStrain),p.ShearNPerM*shear}
 return r,!math.IsInf(r.WarpTensionNPerM,0)&&!math.IsInf(r.WeftTensionNPerM,0)&&!math.IsInf(r.ShearNPerM,0)
}
func baseline()Profile{return Profile{WarpLinearNPerM:180,WeftLinearNPerM:60,WarpCubicNPerM:500,WeftCubicNPerM:200,ShearNPerM:20,BendNm:.003,MassKgPerM2:.20,ThicknessM:.001,Friction:.5,Damping:.03}}
func TestWarpWeftAndHardening(t *testing.T){
 p:=baseline()
 r,ok:=ResponseAt(p,.2,.2,.1)
 if !ok||r.WarpTensionNPerM<=r.WeftTensionNPerM||r.ShearNPerM!=2{t.Fatal(r,ok)}
 p.WarpLinearNPerM,p.WeftLinearNPerM=p.WeftLinearNPerM,p.WarpLinearNPerM
 p.WarpCubicNPerM,p.WeftCubicNPerM=p.WeftCubicNPerM,p.WarpCubicNPerM
 flipped,ok:=ResponseAt(p,.2,.2,.1)
 if !ok||math.Abs(flipped.WarpTensionNPerM-r.WeftTensionNPerM)>1e-10||math.Abs(flipped.WeftTensionNPerM-r.WarpTensionNPerM)>1e-10{t.Fatal(flipped,r)}
}
func TestOriginalConstitutiveDOE(t *testing.T){
 n:=0
 for _,warp:=range []float64{20,80,200}{
  for _,weft:=range []float64{20,70,200}{
   for _,strain:=range []float64{0,.1,.25,.5}{
    p:=baseline();p.WarpLinearNPerM=warp;p.WeftLinearNPerM=weft
    r,ok:=ResponseAt(p,strain,strain,.03)
    if !ok||r.WarpTensionNPerM<0||r.WeftTensionNPerM<0{t.Fatal(r)}
    n++
   }
  }
 }
 if n!=36{t.Fatal(n)}
 t.Logf("PASS_NARROW 36 original orthotropic monotone response cells")
}
func TestNonfiniteAndMissingMaterialParameters(t *testing.T){
 p:=baseline()
 variants:=[]Profile{}
 a:=p;a.WarpLinearNPerM=math.NaN();variants=append(variants,a)
 a=p;a.MassKgPerM2=0;variants=append(variants,a)
 a=p;a.ThicknessM=-.001;variants=append(variants,a)
 a=p;a.Friction=math.Inf(1);variants=append(variants,a)
 a=p;a.ShearNPerM=0;variants=append(variants,a)
 for i,c:=range variants{if c.Valid(){t.Fatalf("invalid %d",i)}}
 if _,ok:=ResponseAt(p,math.NaN(),0,0);ok{t.Fatal("NaN strain accepted")}
 if _,ok:=ResponseAt(p,3,0,0);ok{t.Fatal("out-of-domain strain accepted")}
}
