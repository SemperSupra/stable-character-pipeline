package coating

import ("errors";"math";"testing")

// Original scalar cohesive-zone normal/shear interface; not physical
// skin/tattoo/adhesive calibration, 3D film constitutive mechanics or contact.
type Law struct{ThicknessM,PeakTractionPa,DamageOnsetM,SeparationM,ShearWeight,MaxFilmStrain float64}
type State struct{MaxOpeningM,Damage float64;Cracked bool}
type Response struct{EquivalentOpeningM,TractionPa,NormalTractionPa,ShearTractionPa,Damage float64;Delaminated,Cracked bool}
func finite(v float64)bool{return !math.IsNaN(v)&&!math.IsInf(v,0)}
func (l Law) Validate()error{
 for _,v:=range []float64{l.ThicknessM,l.PeakTractionPa,l.DamageOnsetM,l.SeparationM,l.ShearWeight,l.MaxFilmStrain}{if !finite(v){return errors.New("nonfinite law")}}
 if l.ThicknessM<=0||l.PeakTractionPa<=0||l.DamageOnsetM<=0||l.SeparationM<=l.DamageOnsetM||l.ShearWeight<=0||l.MaxFilmStrain<=0{return errors.New("invalid coating law")}
 return nil
}
func (l Law) Advance(s State,openingM,shearDisplacementM,filmEngineeringStrain float64)(State,Response,error){
 if err:=l.Validate();err!=nil{return State{},Response{},err}
 for _,v:=range []float64{s.MaxOpeningM,s.Damage,openingM,shearDisplacementM,filmEngineeringStrain}{if !finite(v){return State{},Response{},errors.New("nonfinite motion/state")}}
 if s.MaxOpeningM<0||s.Damage<0||s.Damage>1||openingM<0||filmEngineeringStrain<0{return State{},Response{},errors.New("invalid opening/state")}
 gap:=math.Hypot(openingM,l.ShearWeight*shearDisplacementM)
 highest:=math.Max(s.MaxOpeningM,gap)
 damage:=s.Damage
 if highest>l.DamageOnsetM{
  if highest>=l.SeparationM{damage=1}else{
   candidate:=l.SeparationM*(highest-l.DamageOnsetM)/(highest*(l.SeparationM-l.DamageOnsetM))
   damage=math.Max(damage,candidate)
  }
 }
 if !finite(damage)||damage<0||damage>1{return State{},Response{},errors.New("damage invalid")}
 cracked:=s.Cracked||filmEngineeringStrain>=l.MaxFilmStrain
 next:=State{MaxOpeningM:highest,Damage:damage,Cracked:cracked}
 force:=(1-damage)*(l.PeakTractionPa/l.DamageOnsetM)*gap
 tn,ts:=0.0,0.0
 if gap>0{tn=force*openingM/gap;ts=force*l.ShearWeight*shearDisplacementM/gap}
 for _,x:=range []float64{force,tn,ts}{if !finite(x){return State{},Response{},errors.New("nonfinite traction")}}
 return next,Response{EquivalentOpeningM:gap,TractionPa:force,NormalTractionPa:tn,ShearTractionPa:ts,Damage:damage,Delaminated:damage>=1,Cracked:cracked},nil
}
func (l Law) FractureEnergyJPerM2()(float64,error){if e:=l.Validate();e!=nil{return 0,e};return .5*l.PeakTractionPa*l.SeparationM,nil}
func synthetic()Law{return Law{ThicknessM:.0002,PeakTractionPa:800,DamageOnsetM:.001,SeparationM:.005,ShearWeight:2,MaxFilmStrain:.25}}
func TestSeparationAndUnloadingDoNotHeal(t *testing.T){
 law:=synthetic();var state State;previous:=0.0
 for frame:=0;frame<=72;frame++{
  gap:=.006*float64(frame)/72
  next,obs,err:=law.Advance(state,gap,0,.1)
  if err!=nil||obs.Damage<previous||obs.Damage!=next.Damage{t.Fatalf("frame=%d %+v %+v %v",frame,next,obs,err)}
  previous=obs.Damage;state=next
 }
 if state.Damage!=1{t.Fatal("complete separation failed")}
 state,r,err:=law.Advance(state,.0001,0,0)
 if err!=nil||state.Damage!=1||r.TractionPa!=0||!r.Delaminated{t.Fatal("interface reattached without explicit repair",state,r,err)}
 t.Log("PASS_NARROW 73 source-original cohesive opening states with nonhealing delamination")
}
func TestPartialDamageAndFilmCrackIrreversible(t *testing.T){
 law:=synthetic();s,r,err:=law.Advance(State{},.003,0,.10)
 if err!=nil||r.Damage<=0||r.Damage>=1{t.Fatal("partial damage absent",r,err)}
 old:=r.Damage;s,r,err=law.Advance(s,.0004,0,.28)
 if err!=nil||r.Damage!=old||!s.Cracked{t.Fatal("crack/damage loss",s,r,err)}
 s,r,err=law.Advance(s,.0004,0,.02)
 if err!=nil||r.Damage!=old||!r.Cracked{t.Fatal("spurious healing",s,r,err)}
}
func TestMixedModePeelShearAndEnergy(t *testing.T){
 l:=synthetic()
 _,shear,err:=l.Advance(State{},0,.0007,.05)
 if err!=nil{t.Fatal(err)}
 _,mixed,err:=l.Advance(State{},.001,.0007,.05)
 if err!=nil||mixed.EquivalentOpeningM<=shear.EquivalentOpeningM||mixed.NormalTractionPa<=0||mixed.ShearTractionPa<=0{t.Fatal(mixed,shear,err)}
 e,err:=l.FractureEnergyJPerM2();if err!=nil||math.Abs(e-2)>1e-12{t.Fatal("fracture-energy integration",e,err)}
}
func TestMalformedCoatingFailsClosed(t *testing.T){
 original:=synthetic();invalid:=[]Law{}
 l:=original;l.ThicknessM=0;invalid=append(invalid,l)
 l=original;l.DamageOnsetM=l.SeparationM;invalid=append(invalid,l)
 l=original;l.ShearWeight=math.NaN();invalid=append(invalid,l)
 l=original;l.MaxFilmStrain=0;invalid=append(invalid,l)
 for i,b:=range invalid{if b.Validate()==nil{t.Fatalf("bad coating law %d admitted",i)}}
 if _,_,e:=original.Advance(State{},-1,0,0);e==nil{t.Fatal("negative opening admitted")}
 if _,_,e:=original.Advance(State{Damage:1.2},0,0,0);e==nil{t.Fatal("over-one damage admitted")}
 if _,_,e:=original.Advance(State{},0,math.Inf(1),0);e==nil{t.Fatal("infinite shear admitted")}
}
