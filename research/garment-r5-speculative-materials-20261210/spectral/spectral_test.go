package spectral

import ("errors";"math";"testing")

// Three-band power-fraction toy reference. No validated textile spectroscopy,
// polarization, coherent wavefronts, scattering BSDF or real electrochromics.
type Optical struct{Transmitted,Reflected,Absorbed float64}
type Phase struct{ID string;Bands map[string]Optical}
type Controller struct{Phase string;EnergyJ float64}
const switchCostJ=.25
var required=[]string{"visible","near_ir","thermal_ir"}
func finite(v float64)bool{return !math.IsNaN(v)&&!math.IsInf(v,0)}
func validate(o Optical)bool{
 vals:=[]float64{o.Transmitted,o.Reflected,o.Absorbed}
 for _,v:=range vals{if !finite(v)||v<0||v>1{return false}}
 return math.Abs(o.Transmitted+o.Reflected+o.Absorbed-1)<1e-9
}
func (p Phase) Valid()bool{
 if p.ID==""||len(p.Bands)!=len(required){return false}
 for _,b:=range required{v,ok:=p.Bands[b];if !ok||!validate(v){return false}}
 return true
}
func syntheticPhases()map[string]Phase{
 return map[string]Phase{
  "clear":{ID:"clear",Bands:map[string]Optical{
   "visible":{.88,.07,.05},"near_ir":{.70,.20,.10},"thermal_ir":{.40,.20,.40}}},
  "opaque":{ID:"opaque",Bands:map[string]Optical{
   "visible":{.01,.36,.63},"near_ir":{.10,.15,.75},"thermal_ir":{.65,.20,.15}}},
  "camouflage":{ID:"camouflage",Bands:map[string]Optical{
   "visible":{.03,.82,.15},"near_ir":{.06,.74,.20},"thermal_ir":{.20,.12,.68}}},
 }
}
// Exponential Beer-Lambert-like angular attenuation, holding the initial
// reflection fraction constant, is only an analytic reference.
func AngularResponse(o Optical,angleDegrees float64)(Optical,error){
 if !validate(o)||!finite(angleDegrees)||angleDegrees<0||angleDegrees>=85{return Optical{},errors.New("invalid optical state/angle")}
 cos:=math.Cos(angleDegrees*math.Pi/180)
 t:=math.Pow(o.Transmitted,1/cos)
 out:=Optical{t,o.Reflected,1-o.Reflected-t}
 if !validate(out){return Optical{},errors.New("energy conservation")}
 return out,nil
}
func Actuate(states map[string]Phase,s Controller,target string)(Controller,error){
 if !finite(s.EnergyJ)||s.EnergyJ<0{return Controller{},errors.New("invalid budget")}
 prev,ok:=states[s.Phase];if !ok||!prev.Valid(){return Controller{},errors.New("unknown current state")}
 next,ok:=states[target];if !ok||!next.Valid(){return Controller{},errors.New("unknown target state")}
 if s.Phase==target{return s,nil}
 if s.EnergyJ<switchCostJ{return Controller{},errors.New("no switching energy")}
 return Controller{Phase:target,EnergyJ:s.EnergyJ-switchCostJ},nil
}
func TestSpectralStateIndependentBands(t *testing.T){
 phases:=syntheticPhases()
 for name,p:=range phases{if !p.Valid(){t.Fatal("invalid original state",name)}}
 clear:=phases["clear"].Bands["visible"]
 opaque:=phases["opaque"].Bands["visible"]
 if clear.Transmitted<=.8||opaque.Transmitted>=.05{t.Fatal("visible optical contrast failed")}
 if phases["opaque"].Bands["thermal_ir"].Transmitted<=phases["clear"].Bands["thermal_ir"].Transmitted{
  t.Fatal("IR response incorrectly inferred from visible")
 }
}
func TestOriginal36AngleBandStateDOE(t *testing.T){
 total:=0
 for _,state:=range []string{"clear","opaque","camouflage"}{
  for _,band:=range required{
   for _,angle:=range []float64{0,25,55,80}{
    original:=syntheticPhases()[state].Bands[band]
    response,e:=AngularResponse(original,angle)
    if e!=nil||!validate(response)||response.Transmitted>original.Transmitted+1e-10{t.Fatal(state,band,angle,response,e)}
    total++
   }
  }
 }
 if total!=36{t.Fatal("DOE count",total)}
 t.Log("PASS_NARROW 36 original band/state/angle energy-balanced optical controls")
}
func TestOriginal72FrameSwitchBudget(t *testing.T){
 phases:=syntheticPhases()
 state:=Controller{Phase:"clear",EnergyJ:1}
 changed,blocked:=0,0
 for frame:=0;frame<72;frame++{
  target:="clear"
  if (frame/12)%2==1{target="opaque"}
  next,e:=Actuate(phases,state,target)
  if e!=nil{
   blocked++
   if state.EnergyJ>=switchCostJ-1e-12||state.Phase==target{t.Fatal("unexpected actuator failure",frame,e,state)}
   continue
  }
  if next.Phase!=state.Phase{changed++}
  state=next
 }
 if changed!=4||blocked!=12||state.EnergyJ!=0{t.Fatalf("energy/cycle incorrect transitions=%d blocked=%d final=%+v",changed,blocked,state)}
 t.Logf("PASS_NARROW 72 optical state frames, %d switches and %d energy-blocked controls",changed,blocked)
}
func TestPhysicalAndMalformedOpticsFailClosed(t *testing.T){
 bad:=[]Optical{{1,1,0},{.4,.4,.4},{math.NaN(),0,1},{-.01,0,1.01},{math.Inf(1),0,0}}
 for i,o:=range bad{if validate(o){t.Fatalf("impossible optical fractions %d accepted",i)}}
 if _,e:=AngularResponse(Optical{.8,.1,.1},90);e==nil{t.Fatal("grazing singularity accepted")}
 phases:=syntheticPhases()
 if _,e:=Actuate(phases,Controller{Phase:"clear",EnergyJ:.1},"opaque");e==nil{t.Fatal("energy-free switch accepted")}
 if _,e:=Actuate(phases,Controller{Phase:"clear",EnergyJ:1},"nonexistent");e==nil{t.Fatal("missing optical phase accepted")}
 if _,e:=Actuate(phases,Controller{Phase:"clear",EnergyJ:math.NaN()},"opaque");e==nil{t.Fatal("NaN budget accepted")}
}
