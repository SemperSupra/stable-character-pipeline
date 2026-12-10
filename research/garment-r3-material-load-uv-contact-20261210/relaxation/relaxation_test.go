package relaxation

import ("math"; "testing")

// Synthetic viscoelastic membrane tensile line-tension, units N/m. Does not
// model buckling, bi-axial textile fabric, skin, failure, physical safe fit,
// calibrated fabrics, or any named commercial material.
type Law struct{ EquilibriumNPerM,TransientNPerM,TauSeconds float64 }
type State struct{ Strain,TransientNPerM float64 }
func finite(v float64)bool{return !math.IsNaN(v)&&!math.IsInf(v,0)}
func (l Law) valid() bool {
 return finite(l.EquilibriumNPerM)&&l.EquilibriumNPerM>0 &&
 finite(l.TransientNPerM)&&l.TransientNPerM>0 &&
 finite(l.TauSeconds)&&l.TauSeconds>0
}
func (l Law) Hold(strain,timeSeconds float64)(float64,bool){
 if !l.valid()||!finite(strain)||strain<=0||!finite(timeSeconds)||timeSeconds<0{return 0,false}
 v:=strain*(l.EquilibriumNPerM+l.TransientNPerM*math.Exp(-timeSeconds/l.TauSeconds))
 return v,finite(v)
}
// Exact three-point inverse for an ideal unnoised step/hold at t=0,dt,2dt.
// Returns unknown when underdetermined/degenerate instead of silently fitting.
func FitHold(strain,dt float64,ys [3]float64)(Law,bool){
 if !finite(strain)||strain<=0||!finite(dt)||dt<=0{return Law{},false}
 for _,y:=range ys{if !finite(y)||y<=0{return Law{},false}}
 a:=ys[0]-ys[1];b:=ys[1]-ys[2]
 if a<=0||b<=0{return Law{},false}
 r:=b/a
 if !(r>0&&r<1){return Law{},false}
 baseline:=(ys[1]-r*ys[0])/(1-r)
 amplitude:=ys[0]-baseline
 out:=Law{baseline/strain,amplitude/strain,-dt/math.Log(r)}
 return out,out.valid()
}
// Integrates one 1D Maxwell transient with exact exponential decay, linear
// strain interpolation per step. Signed transient is retained; no compression
// cloth acceptance is asserted.
func (l Law) Advance(s State,newStrain,dt float64)(State,float64,bool){
 if !l.valid()||!finite(s.Strain)||!finite(s.TransientNPerM)||!finite(newStrain)||newStrain<0||!finite(dt)||dt<=0{return State{},0,false}
 decay:=math.Exp(-dt/l.TauSeconds)
 q:=s.TransientNPerM*decay+l.TransientNPerM*(newStrain-s.Strain)*l.TauSeconds/dt*(1-decay)
 tension:=l.EquilibriumNPerM*newStrain+q
 if !finite(q)||!finite(tension){return State{},0,false}
 return State{newStrain,q},tension,true
}
func TestFrozenStepHoldFitAndUnseenClock(t *testing.T){
 total:=0
 for _,ke:=range []float64{25,75,180}{
  for _,kv:=range []float64{15,80}{
   for _,tau:=range []float64{.12,.6,2.4}{
    truth:=Law{ke,kv,tau};var ys [3]float64
    for i:=range ys{ys[i],_=truth.Hold(.18,float64(i)*.07)}
    got,ok:=FitHold(.18,.07,ys)
    if !ok{t.Fatalf("fit refused truth=%+v ys=%v",truth,ys)}
    held,_:=got.Hold(.18,.31);expected,_:=truth.Hold(.18,.31)
    if math.Abs(held-expected)>1e-8{t.Fatalf("heldout mismatch %.12g %.12g",held,expected)}
    total++
   }
  }
 }
 if total!=18{t.Fatal(total)}
 t.Logf("PASS_NARROW 18 held-out inverse viscoelastic step/hold analytical controls")
}
func TestTemporal72FrameRateDependentLoop(t *testing.T){
 l:=Law{100,80,.15}
 var s State
 energy:=0.0
 prevT:=0.0
 n:=72
 for i:=1;i<=n;i++{
  epsilon:=.16+.05*math.Sin(2*math.Pi*float64(i)/float64(n))
  next,tt,ok:=l.Advance(s,epsilon,1.0/24)
  if !ok||!finite(tt){t.Fatalf("frame %d invalid",i)}
  energy+=.5*(prevT+tt)*(epsilon-s.Strain)
  s=next;prevT=tt
 }
 if math.Abs(s.Strain-.16)>1e-10||!finite(energy){t.Fatalf("loop invalid state=%+v work=%g",s,energy)}
 // The first loop starts unstressed, so energy is not a closed-cycle
 // hysteresis estimator; report rather than treating sign as physical work.
 t.Logf("PASS_NARROW 72 integration steps; first-loop stress-work surrogate %.8f N/m",energy)
}
func TestTemporalResolutionSensitivityAndInvalidModel(t *testing.T){
 l:=Law{100,120,.2}
 _,sFast,ok:=l.Advance(State{},.2,.01);if !ok{t.Fatal("fast")}
 _,sSlow,ok:=l.Advance(State{},.2,.5);if !ok{t.Fatal("slow")}
 if sFast<=sSlow{t.Fatalf("rate sensitivity lost fast=%g slow=%g",sFast,sSlow)}
 a:=Law{100,120,math.NaN()}
 if _,ok:=a.Hold(.2,0);ok{t.Fatal("NaN accepted")}
 if _,ok:=FitHold(.2,1,[3]float64{10,10,10});ok{t.Fatal("flat hold falsely identified")}
 if _,ok:=FitHold(.2,1,[3]float64{10,8,7.99});ok{t.Fatal("nonpositive equilibrium falsely identified")}
 if _,_,ok:=l.Advance(State{},math.Inf(1),.01);ok{t.Fatal("nonfinite strain accepted")}
 if _,_,ok:=l.Advance(State{},.2,0);ok{t.Fatal("zero dt accepted")}
}
