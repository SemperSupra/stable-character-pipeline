package fit

import (
 "math"
 "testing"
)

// An illustrative cylindrical membrane law, NOT a measured garment/skin model.
// K1 and K3 have N/m units. p=T/r is a scalar pressure proxy; this is
// NOT a clinically safe pressure recommendation and ignores anatomical variation.
type Law struct{ K1NPerM,K3NPerM,MaxEngineeringStrain,DesignPressureCapPa float64 }
type Estimate struct{
 EngineeringStrain,LineTensionNPerM,PressureProxyPa float64
 Slack,WithinSyntheticDesignLimits bool
}
func Evaluate(bodyCircumferenceM,garmentRestCircumferenceM float64,l Law)(Estimate,bool){
 vals:=[]float64{bodyCircumferenceM,garmentRestCircumferenceM,l.K1NPerM,l.K3NPerM,l.MaxEngineeringStrain,l.DesignPressureCapPa}
 for _,v:=range vals{if math.IsNaN(v)||math.IsInf(v,0)||v<0{return Estimate{},false}}
 if bodyCircumferenceM<=0||garmentRestCircumferenceM<=0||l.K1NPerM<=0||l.MaxEngineeringStrain<=0||l.DesignPressureCapPa<=0{return Estimate{},false}
 e:=bodyCircumferenceM/garmentRestCircumferenceM-1
 if e<=0 {return Estimate{EngineeringStrain:e,Slack:true,WithinSyntheticDesignLimits:false},true}
 tension:=l.K1NPerM*e+l.K3NPerM*e*e*e
 r:=bodyCircumferenceM/(2*math.Pi)
 p:=tension/r
 if math.IsInf(tension,0)||math.IsNaN(tension)||math.IsInf(p,0)||math.IsNaN(p){return Estimate{},false}
 return Estimate{EngineeringStrain:e,LineTensionNPerM:tension,PressureProxyPa:p,
  WithinSyntheticDesignLimits:e<=l.MaxEngineeringStrain&&p<=l.DesignPressureCapPa},true
}
func TestStretchAgainstNegativeEase(t *testing.T){
 l:=Law{K1NPerM:100,K3NPerM:60,MaxEngineeringStrain:.25,DesignPressureCapPa:200}
 last:=0.0
 for _,rest:=range []float64{1.0,.95,.9,.8,.7}{
  r,ok:=Evaluate(1,rest,l)
  if !ok||r.PressureProxyPa<last{t.Fatalf("rest=%g %+v",rest,r)}
  last=r.PressureProxyPa
  if rest==.7&&r.WithinSyntheticDesignLimits{t.Fatal("overstretch accepted")}
 }
 r,ok:=Evaluate(1,1.10,l);if !ok||!r.Slack||r.PressureProxyPa!=0||r.WithinSyntheticDesignLimits{t.Fatal(r,ok)}
}
func TestFixedGeometryMaterialSensitivity(t *testing.T){
 l:=Law{K1NPerM:100,K3NPerM:40,MaxEngineeringStrain:.35,DesignPressureCapPa:1000}
 soft,_:=Evaluate(1,.9,l)
 l.K1NPerM=500
 firm,_:=Evaluate(1,.9,l)
 if !(firm.PressureProxyPa>soft.PressureProxyPa){t.Fatal(soft,firm)}
}
func TestBlockedMorphologyMaterialDOE(t *testing.T){
 count,unsafe:=0,0
 for _,body:=range []float64{.88,.92,.96,1.00,1.04,1.08}{
  for _,rest:=range []float64{.7,.8,.9,1.0}{
   for _,k:=range []float64{50,150,450}{
    l:=Law{K1NPerM:k,K3NPerM:k*2,MaxEngineeringStrain:.3,DesignPressureCapPa:250}
    r,ok:=Evaluate(body,rest,l)
    if !ok{t.Fatalf("failed %g %g %g",body,rest,k)}
    count++
    if !r.WithinSyntheticDesignLimits{unsafe++}
   }
  }
 }
 if count!=72||unsafe==0 {t.Fatalf("coverage=%d limit-rejected=%d",count,unsafe)}
 t.Logf("PASS_NARROW 72 original geometry/material cases; %d outside explicitly synthetic design limits",unsafe)
}
func TestNonfiniteAndInvalidPressureInputs(t *testing.T){
 l:=Law{K1NPerM:100,K3NPerM:30,MaxEngineeringStrain:.3,DesignPressureCapPa:250}
 samples:=[][2]float64{{math.NaN(),.9},{1,0},{1,math.Inf(1)},{-1,.9}}
 for i,v:=range samples {if _,ok:=Evaluate(v[0],v[1],l);ok{t.Fatalf("invalid %d",i)}}
 bad:=[]Law{{K1NPerM:math.NaN(),MaxEngineeringStrain:.3,DesignPressureCapPa:250},{K1NPerM:100,MaxEngineeringStrain:0,DesignPressureCapPa:250},{K1NPerM:100,K3NPerM:-20,MaxEngineeringStrain:.3,DesignPressureCapPa:250}}
 for i,c:=range bad{if _,ok:=Evaluate(1,.9,c);ok{t.Fatalf("invalid law %d",i)}}
}
