package fasteners

import (
 "math"
 "testing"
)

// Scalar surrogate for one closure load path, NOT a resolved cloth FEM or hardware calibration.
// Load is distributed uniformly to engaged points; peel, shear and load concentrations
// are intentionally out of scope and must be measured by the native challenger.
type Closure struct {
 Kind string
 Enabled bool
 Points int
 Engagement float64 // zipper: proportion of tooth-pairs closed, others: ignored
 OpeningM, StiffnessNPerM, RatedForceN, GapM, MagneticScaleM float64
}
type Result struct {
 Active int
 AppliedN, CapacityN, PerPointN float64
 Latched bool
}
func finite(v float64) bool { return !math.IsNaN(v) && !math.IsInf(v, 0) }
func Evaluate(c Closure) (Result, bool) {
 vals:=[]float64{c.Engagement,c.OpeningM,c.StiffnessNPerM,c.RatedForceN,c.GapM,c.MagneticScaleM}
 for _,v:=range vals { if !finite(v)||v<0 {return Result{},false} }
 if c.Points<1||c.OpeningM<0||c.StiffnessNPerM<=0||c.RatedForceN<=0 {return Result{},false}
 if c.Kind!="zipper"&&c.Kind!="button"&&c.Kind!="snap"&&c.Kind!="magnet"&&c.Kind!="hookloop"&&c.Kind!="adhesive" {return Result{},false}
 if c.Engagement>1 {return Result{},false}
 if c.Kind=="magnet"&&c.MagneticScaleM<=0{return Result{},false}
 n:=c.Points
 if c.Kind=="zipper" {n=int(math.Round(float64(c.Points)*c.Engagement))}
 if !c.Enabled || n==0 {return Result{Active:0,Latched:false},true}
 cap:=float64(n)*c.RatedForceN
 if c.Kind=="magnet" {
  ratio:=c.GapM/c.MagneticScaleM
  cap/=1+ratio*ratio // Illustrative monotone attenuation, NOT a dipole force law.
 }
 applied:=c.StiffnessNPerM*c.OpeningM
 r:=Result{Active:n,AppliedN:applied,CapacityN:cap,PerPointN:applied/float64(n),Latched:applied<=cap}
 return r,finite(r.AppliedN)&&finite(r.CapacityN)&&finite(r.PerPointN)
}
func TestZipperProgressAndPointLoads(t *testing.T) {
 c:=Closure{Kind:"zipper",Enabled:true,Points:10,Engagement:1,OpeningM:.020,StiffnessNPerM:600,RatedForceN:1.5}
 full,ok:=Evaluate(c);if !ok||!full.Latched||full.Active!=10||math.Abs(full.AppliedN-12)>1e-12 {t.Fatalf("full: %+v %v",full,ok)}
 c.Engagement=.5
 half,ok:=Evaluate(c);if !ok||half.Latched||half.Active!=5||half.PerPointN<=full.PerPointN {t.Fatalf("half: %+v %v",half,ok)}
 c.Engagement=0
 open,ok:=Evaluate(c);if !ok||open.Active!=0||open.Latched {t.Fatalf("open: %+v %v",open,ok)}
}
func TestSnapsButtonsMagnets(t *testing.T) {
 c:=Closure{Kind:"button",Enabled:true,Points:2,OpeningM:.020,StiffnessNPerM:400,RatedForceN:5}
 b,ok:=Evaluate(c);if !ok||!b.Latched {t.Fatal(b,ok)}
 c.Kind="snap";c.Points=1
 s,ok:=Evaluate(c);if !ok||s.Latched {t.Fatal(s,ok)}
 c.Kind="magnet";c.Points=2;c.MagneticScaleM=.002
 m0,ok:=Evaluate(c);if !ok||!m0.Latched {t.Fatal(m0,ok)}
 c.GapM=.002
 m1,ok:=Evaluate(c);if !ok||m1.Latched||m1.CapacityN>=m0.CapacityN {t.Fatal(m1,ok)}
 c.Enabled=false
 m2,ok:=Evaluate(c);if !ok||m2.Latched||m2.Active!=0 {t.Fatal(m2,ok)}
}
func TestFastenerBlockedDOE(t *testing.T) {
 count,failed:=0,0
 for _,kind:=range []string{"button","snap","magnet","zipper"} {
  for _,opening:=range []float64{0,.008,.016,.024} {
   for _,points:=range []int{1,2,4,8} {
    c:=Closure{Kind:kind,Enabled:true,Points:points,Engagement:1,OpeningM:opening,StiffnessNPerM:350,RatedForceN:2,MagneticScaleM:.002}
    r,ok:=Evaluate(c);if !ok {t.Fatalf("%+v",c)}
    count++;if !r.Latched {failed++}
   }
  }
 }
 if count!=64||failed<1||failed>=64 {t.Fatalf("coverage %d failed %d",count,failed)}
 t.Logf("PASS_NARROW original fastener analytical DOE cells=%d overloaded=%d",count,failed)
}
func TestHostileFastenerFields(t *testing.T) {
 base:=Closure{Kind:"button",Enabled:true,Points:2,Engagement:1,OpeningM:.01,StiffnessNPerM:300,RatedForceN:4}
 cases:=[]Closure{
  {Kind:"unsupported",Enabled:true,Points:2,Engagement:1,OpeningM:.01,StiffnessNPerM:300,RatedForceN:4},
  {Kind:"button",Enabled:true,Points:0,Engagement:1,OpeningM:.01,StiffnessNPerM:300,RatedForceN:4},
  {Kind:"button",Enabled:true,Points:2,Engagement:math.NaN(),OpeningM:.01,StiffnessNPerM:300,RatedForceN:4},
  {Kind:"button",Enabled:true,Points:2,Engagement:1.1,OpeningM:.01,StiffnessNPerM:300,RatedForceN:4},
  {Kind:"button",Enabled:true,Points:2,Engagement:1,OpeningM:-.01,StiffnessNPerM:300,RatedForceN:4},
  {Kind:"button",Enabled:true,Points:2,Engagement:1,OpeningM:.01,StiffnessNPerM:math.Inf(1),RatedForceN:4},
  {Kind:"magnet",Enabled:true,Points:2,Engagement:1,OpeningM:.01,StiffnessNPerM:300,RatedForceN:4},
 }
 for i,c:=range cases {if _,ok:=Evaluate(c);ok {t.Fatalf("invalid fixture %d accepted",i)}}
 if _,ok:=Evaluate(base);!ok {t.Fatal("valid baseline rejected")}
}
