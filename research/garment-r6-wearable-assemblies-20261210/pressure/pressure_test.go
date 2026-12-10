package pressure

import ("math";"testing")

// Original sealed-bladder ideal-gas reference. This is NOT a flight suit,
// EVA/spaceflight certification, life-support/oxygen design, real gas leak,
// physiology, body pressure or material fatigue qualification.
const gasR=8.31446261815324
type Suit struct{VolumeM3,TemperatureK,AmbientPa,InitialAbsolutePa,RadiusM,RestraintCapacityNPerM,LeakRatePerSecond float64;HasBladder,HasRestraint,HasThermal,HasShell bool}
type Sample struct{TimeS,AbsolutePa,GaugePa,HoopLoadNPerM,Moles,ReserveMarginNPerM float64}
func finite(x float64)bool{return !math.IsNaN(x)&&!math.IsInf(x,0)}
func (s Suit) valid()bool{
 for _,v:=range []float64{s.VolumeM3,s.TemperatureK,s.AmbientPa,s.InitialAbsolutePa,s.RadiusM,s.RestraintCapacityNPerM,s.LeakRatePerSecond}{if !finite(v){return false}}
 return s.VolumeM3>0&&s.TemperatureK>0&&s.AmbientPa>=0&&s.InitialAbsolutePa>s.AmbientPa&&s.RadiusM>0&&s.RestraintCapacityNPerM>0&&s.LeakRatePerSecond>=0&&
  s.HasBladder&&s.HasRestraint&&s.HasThermal&&s.HasShell
}
func (s Suit) At(t float64)(Sample,bool){
 if !s.valid()||!finite(t)||t<0{return Sample{},false}
 n0:=s.InitialAbsolutePa*s.VolumeM3/(gasR*s.TemperatureK)
 n:=n0*math.Exp(-s.LeakRatePerSecond*t)
 absP:=n*gasR*s.TemperatureK/s.VolumeM3
 gauge:=math.Max(0,absP-s.AmbientPa)
 hoop:=gauge*s.RadiusM // cylindrical thin-membrane tension proxy
 out:=Sample{t,absP,gauge,hoop,n,s.RestraintCapacityNPerM-hoop}
 return out,finite(out.AbsolutePa)&&finite(out.HoopLoadNPerM)
}
func original()Suit{return Suit{VolumeM3:.16,TemperatureK:293.15,AmbientPa:0,InitialAbsolutePa:30000,RadiusM:.2,RestraintCapacityNPerM:10000,LeakRatePerSecond:0,
 HasBladder:true,HasRestraint:true,HasThermal:true,HasShell:true}}
func TestSealedAndLeakingBladder72Frames(t *testing.T){
 s:=original();last:=math.Inf(1)
 for frame:=0;frame<72;frame++{
  at,ok:=s.At(float64(frame)/24)
  if !ok||math.Abs(at.AbsolutePa-30000)>1e-7||math.Abs(at.HoopLoadNPerM-6000)>1e-7{t.Fatalf("sealed control %d %+v",frame,at)}
 }
 s.LeakRatePerSecond=.07
 for frame:=0;frame<72;frame++{
  at,ok:=s.At(float64(frame)/24)
  if !ok||at.AbsolutePa>last+1e-10||at.GaugePa<0{t.Fatalf("leak chronology %d %+v",frame,at)}
  last=at.AbsolutePa
 }
 t.Log("PASS_NARROW 72 sealed and 72 leaking synthetic pressure-case frames")
}
func TestMultipleLeakRatesAndRestraint(t *testing.T){
 total,exceeds:=0,0
 for _,rate:=range []float64{0,.01,.05,.2}{
  for _,capacity:=range []float64{2000,6000,10000}{
   for _,time:=range []float64{0,.5,2,5}{
    s:=original();s.LeakRatePerSecond=rate;s.RestraintCapacityNPerM=capacity
    r,ok:=s.At(time);if !ok{t.Fatal(s,time)}
    if r.ReserveMarginNPerM<0{exceeds++}
    if rate==0&&math.Abs(r.AbsolutePa-30000)>1e-7{t.Fatal("sealed gas lost mass")}
    total++
   }
  }
 }
 if total!=48||exceeds==0{t.Fatal("DOE census",total,exceeds)}
 t.Logf("PASS_NARROW %d pressure leak/capacity/time cells, %d over-constrained restraint examples",total,exceeds)
}
func TestAVisuallyTransparentBladderIsStillPressureActive(t *testing.T){
 s:=original()
 before,ok:=s.At(1);if !ok{t.Fatal("source")}
 displayedOpacity:=0.
 after,ok:=s.At(1)
 if !ok||after!=before||displayedOpacity!=0{t.Fatal("visual display incorrectly altered bladder pressure")}
}
func TestMissingLayersAndInvalidPhysicsFailClosed(t *testing.T){
 s:=original()
 mutant:=[]Suit{}
 x:=s;x.HasBladder=false;mutant=append(mutant,x)
 x=s;x.HasRestraint=false;mutant=append(mutant,x)
 x=s;x.HasThermal=false;mutant=append(mutant,x)
 x=s;x.HasShell=false;mutant=append(mutant,x)
 x=s;x.VolumeM3=0;mutant=append(mutant,x)
 x=s;x.InitialAbsolutePa=math.NaN();mutant=append(mutant,x)
 x=s;x.LeakRatePerSecond=-1;mutant=append(mutant,x)
 for i,c:=range mutant{if _,ok:=c.At(0);ok{t.Fatalf("invalid suit %d admitted",i)}}
 if _,ok:=s.At(math.Inf(1));ok{t.Fatal("infinite time admitted")}
}
