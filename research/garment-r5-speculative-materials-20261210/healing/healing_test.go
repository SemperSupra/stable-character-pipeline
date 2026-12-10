package healing

import ("errors";"math";"testing")

// Original damage/reconstitution model. Dimensionless damage fraction,
// joule energy ledger, kilogram repair-reagent ledger; NOT measured chemistry,
// topology restoration, microstructure or actual fabric strength recovery.
type Mechanism struct {
 Reality,Kind,ExceptionID string
 MaxRepairFractionPerSecond,EnergyJPerFraction,ReagentKgPerFraction float64
}
type State struct {
 Damage,EnergyJ,ReagentKg float64
 CumulativeDamage,CumulativeRepaired float64
}
type Receipt struct {
 Repaired,EnergySpentJ,ReagentSpentKg float64
 Reality string
}
func finite(v float64)bool{return !math.IsNaN(v)&&!math.IsInf(v,0)}
func (s State) Valid()bool{
 for _,v:=range []float64{s.Damage,s.EnergyJ,s.ReagentKg,s.CumulativeDamage,s.CumulativeRepaired}{
  if !finite(v)||v<0{return false}
 }
 return s.Damage<=1
}
func (m Mechanism) Validate()error{
 if m.Reality=="fictional"{
  if m.Kind!="instant_regrowth"||m.ExceptionID==""{return errors.New("undocumented fictional override")}
  return nil
 }
 if m.Reality!="bounded_proxy"{return errors.New("unknown or unqualified reality")}
 if m.Kind!="intrinsic"&&m.Kind!="microcapsule"{return errors.New("unknown healing mechanism")}
 for _,v:=range []float64{m.MaxRepairFractionPerSecond,m.EnergyJPerFraction,m.ReagentKgPerFraction}{
  if !finite(v)||v<0{return errors.New("invalid material/energy rate")}
 }
 if m.MaxRepairFractionPerSecond<=0||m.EnergyJPerFraction<=0{return errors.New("free or unbounded healing")}
 if m.Kind=="microcapsule"&&m.ReagentKgPerFraction<=0{return errors.New("capsule without finite reserve")}
 if m.Kind=="intrinsic"&&m.ReagentKgPerFraction!=0{return errors.New("intrinsic proxy reagent ambiguity")}
 return nil
}
func Damage(s State,fraction float64)(State,error){
 if !s.Valid()||!finite(fraction)||fraction<0{return State{},errors.New("invalid new damage")}
 delta:=math.Min(fraction,1-s.Damage)
 s.Damage+=delta;s.CumulativeDamage+=delta
 return s,nil
}
func Step(m Mechanism,s State,dtSeconds float64,activated bool)(State,Receipt,error){
 if e:=m.Validate();e!=nil{return State{},Receipt{},e}
 if !s.Valid()||!finite(dtSeconds)||dtSeconds<=0{return State{},Receipt{},errors.New("invalid state or clock")}
 if m.Reality=="fictional"{
  // Authorized art-directed exception: explicitly not physical chemistry.
  healed:=s.Damage;s.Damage=0;s.CumulativeRepaired+=healed
  return s,Receipt{Repaired:healed,Reality:"fictional_exemption"},nil
 }
 r:=Receipt{Reality:"bounded_proxy"}
 if !activated||s.Damage==0{return s,r,nil}
 amount:=math.Min(s.Damage,m.MaxRepairFractionPerSecond*dtSeconds)
 amount=math.Min(amount,s.EnergyJ/m.EnergyJPerFraction)
 if m.ReagentKgPerFraction>0{amount=math.Min(amount,s.ReagentKg/m.ReagentKgPerFraction)}
 if !finite(amount)||amount<0{return State{},Receipt{},errors.New("invalid repair")}
 r.Repaired=amount;r.EnergySpentJ=amount*m.EnergyJPerFraction
 r.ReagentSpentKg=amount*m.ReagentKgPerFraction
 s.Damage-=amount;s.EnergyJ-=r.EnergySpentJ;s.ReagentKg-=r.ReagentSpentKg;s.CumulativeRepaired+=amount
 for _,v:=range []float64{s.Damage,s.EnergyJ,s.ReagentKg}{
  if v < -1e-10||!finite(v){return State{},Receipt{},errors.New("negative remaining budget")}
 }
 s.Damage=math.Max(0,s.Damage);s.EnergyJ=math.Max(0,s.EnergyJ);s.ReagentKg=math.Max(0,s.ReagentKg)
 return s,r,nil
}
func TestMicrocapsuleFiniteReserveAndFatigue(t *testing.T){
 m:=Mechanism{Reality:"bounded_proxy",Kind:"microcapsule",MaxRepairFractionPerSecond:.8,EnergyJPerFraction:10,ReagentKgPerFraction:.02}
 s:=State{Damage:.6,EnergyJ:10,ReagentKg:.006}
 last:=s
 for i:=0;i<24;i++{
  next,r,e:=Step(m,s,1./24,true);if e!=nil{t.Fatal(e)}
  if next.Damage>s.Damage+1e-10||next.EnergyJ>s.EnergyJ+1e-10||next.ReagentKg>s.ReagentKg+1e-10{t.Fatal("resource creation")}
  if math.Abs((s.Damage-next.Damage)-r.Repaired)>1e-10{t.Fatal("unaccounted healing")}
  s=next
 }
 if math.Abs(s.ReagentKg)>1e-10||math.Abs(s.CumulativeRepaired-.3)>1e-10||math.Abs(s.Damage-.3)>1e-10{t.Fatal("unbounded microcapsule repair",s)}
 repaired,e:=Damage(s,.25);if e!=nil{t.Fatal(e)}
 last=repaired
 for i:=0;i<24;i++{last,_,e=Step(m,last,1./24,true);if e!=nil{t.Fatal(e)}}
 if last.Damage!=repaired.Damage||last.CumulativeRepaired!=repaired.CumulativeRepaired{t.Fatal("microcapsule regenerated stock",last,repaired)}
}
func TestStimulusEnergyAndTimeDOE(t *testing.T){
 cases,blocked:=0,0
 for _,kind:=range []string{"intrinsic","microcapsule"}{
  for _,energy:=range []float64{0,.4,4}{
   for _,dt:=range []float64{1./120,1./24,.5}{
    for _,activated:=range []bool{false,true}{
     m:=Mechanism{Reality:"bounded_proxy",Kind:kind,MaxRepairFractionPerSecond:.6,EnergyJPerFraction:2}
     if kind=="microcapsule"{m.ReagentKgPerFraction=.01}
     s:=State{Damage:.6,EnergyJ:energy,ReagentKg:.01}
     next,receipt,e:=Step(m,s,dt,activated);if e!=nil{t.Fatal(kind,energy,dt,activated,e)}
     cases++
     if energy==0||!activated{blocked++;if next.Damage!=s.Damage||receipt.Repaired!=0{t.Fatal("spontaneous free healing")}}
    }
   }
  }
 }
 if cases!=36||blocked!=24{t.Fatalf("DOE census cases=%d no-heal controls=%d",cases,blocked)}
 t.Logf("PASS_NARROW 36 original healing energy/stimulus/clock cases, %d expected no-healing",cases,blocked)
}
func Test72FrameDamageRecoveryLedger(t *testing.T){
 m:=Mechanism{Reality:"bounded_proxy",Kind:"intrinsic",MaxRepairFractionPerSecond:.1,EnergyJPerFraction:4}
 s:=State{Damage:.2,EnergyJ:2}
 totalRepair:=0.0;damageAdded:=0.0
 for frame:=0;frame<72;frame++{
  if frame==18||frame==42{var e error;s,e=Damage(s,.15);if e!=nil{t.Fatal(e)};damageAdded+=.15}
  next,r,e:=Step(m,s,1./24,true);if e!=nil{t.Fatal(e)}
  totalRepair+=r.Repaired;s=next
 }
 if math.Abs(s.Damage-(.2+damageAdded-totalRepair))>1e-9{t.Fatal("loss ledger drift",s,totalRepair)}
 if math.Abs(s.EnergyJ-(2-totalRepair*4))>1e-9{t.Fatal("energy ledger drift",s)}
 t.Logf("PASS_NARROW 72 time steps: bounded repaired fraction %.6f, residual %.6f",totalRepair,s.Damage)
}
func TestFictionRequiresExplicitWorldException(t *testing.T){
 s:=State{Damage:.9}
 m:=Mechanism{Reality:"bounded_proxy",Kind:"instant_regrowth"}
 if _,_,e:=Step(m,s,1,true);e==nil{t.Fatal("real-world instantaneous restoration accepted")}
 m=Mechanism{Reality:"fictional",Kind:"instant_regrowth"}
 if _,_,e:=Step(m,s,1,true);e==nil{t.Fatal("unexplained fictional exception accepted")}
 m.ExceptionID="original-fictional-world-rule-1"
 x,r,e:=Step(m,s,1,false);if e!=nil||x.Damage!=0||r.Reality!="fictional_exemption"||r.EnergySpentJ!=0{t.Fatal("fictional state not explicit",x,r,e)}
}
func TestInvalidDamageAndNonfiniteBudget(t *testing.T){
 m:=Mechanism{Reality:"bounded_proxy",Kind:"intrinsic",MaxRepairFractionPerSecond:.4,EnergyJPerFraction:2}
 if _,_,e:=Step(m,State{Damage:.3,EnergyJ:math.Inf(1)},1,true);e==nil{t.Fatal("infinite energy allowed")}
 if _,_,e:=Step(m,State{Damage:-.1},1,true);e==nil{t.Fatal("negative wound allowed")}
 if _,_,e:=Step(m,State{Damage:.3,EnergyJ:2},0,true);e==nil{t.Fatal("zero dt allowed")}
 if _,e:=Damage(State{Damage:.4},math.NaN());e==nil{t.Fatal("NaN injury allowed")}
}
