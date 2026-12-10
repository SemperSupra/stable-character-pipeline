package fit

import (
 "math"
 "strings"
 "testing"
 "scp.local/garment-anatomy-boundary-r11/boundary"
)
func pair(frame int,force float64)boundary.Coupling{
 return boundary.Coupling{Frame:frame,CanonicalID:"original-fictional-A",
 BodySourceSHA:strings.Repeat("a",64),GarmentSourceSHA:strings.Repeat("c",64),
 ForceOnBodyN:boundary.Vec3{Z:force},ForceOnGarmentN:boundary.Vec3{Z:-force},
 ContactNormal:boundary.Vec3{Z:1},PatchAreaM2:.012}
}
func TestForceExchangeAndPressureProxy(t *testing.T){
 for f:=0;f<72;f++{
  force:=1+math.Sin(float64(f)*math.Pi/36)
  p:=pair(f,force)
  q,e:=p.PressureProxyPa()
  if e!=nil||math.Abs(q-force/.012)>1e-10{t.Fatal(f,q,e)}
  if p.CanonicalID!="original-fictional-A"{t.Fatal("coupling modified identity")}
 }
 t.Log("PASS_NARROW 72 equal-and-opposite source-original force interface samples; not measured skin pressure")
}
func Test27CrossedAnatomyGarmentEaseCells(t *testing.T){
 count,negative,slack:=0,0,0
 for _,shape:=range []float64{.85,1.0,1.15}{
  for _,restRatio:=range []float64{.75,.95,1.05}{
   for _,region:=range []float64{.9,1,1.1}{
    canonicalRadius:=.15*shape*region
    f:=boundary.Fit{RestLengthM:2*math.Pi*canonicalRadius*restRatio,
      CurrentLengthM:2*math.Pi*canonicalRadius}
    e,err:=f.EngineeringStrain();if err!=nil{t.Fatal(err)}
    if math.Abs(e-(1/restRatio-1))>1e-12{t.Fatal("strain ratio inconsistent")}
    count++;if e>0{negative++}else{slack++}
   }
  }
 }
 if count!=27||negative!=18||slack!=9{t.Fatal("DOE census incorrect",count,negative,slack)}
 t.Logf("PASS_NARROW %d source-only morphology/ease/region cells; no calibrated tissue/fabric",count)
}
func TestMissingForceOrProvenanceFails(t *testing.T){
 p:=pair(0,12)
 mutations:=[]boundary.Coupling{}
 q:=p;q.ForceOnGarmentN=boundary.Vec3{Z:-10};mutations=append(mutations,q)
 q=p;q.PatchAreaM2=0;mutations=append(mutations,q)
 q=p;q.BodySourceSHA="source-without-sha";mutations=append(mutations,q)
 q=p;q.CanonicalID="";mutations=append(mutations,q)
 q=p;q.ContactNormal=boundary.Vec3{Z:.8};mutations=append(mutations,q)
 q=p;q.ForceOnBodyN=boundary.Vec3{Z:math.NaN()};mutations=append(mutations,q)
 for i,b:=range mutations{if _,e:=b.PressureProxyPa();e==nil{t.Fatalf("invalid force exchange %d accepted",i)}}
 for i,f:=range []boundary.Fit{
  {RestLengthM:0,CurrentLengthM:1},
  {RestLengthM:1,CurrentLengthM:-1},
  {RestLengthM:math.NaN(),CurrentLengthM:1},
 }{if _,e:=f.EngineeringStrain();e==nil{t.Fatalf("invalid strain %d accepted",i)}}
}
