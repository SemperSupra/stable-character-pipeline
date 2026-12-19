package landmarks

import (
 "encoding/json"
 "math"
 "strings"
 "testing"
)

func TestDerivedFinite(t *testing.T) {
 for _, tc := range []struct{name string; mutate func(*Pack)}{
  {"opposed_overflow",func(p *Pack){
   a:=4/math.Sqrt(2)
   p.Transform=[4][4]float64{{a,-a,0,0},{a,a,0,0},{0,0,4,0},{0,0,0,1}}
   for i:=range p.Pairs{p.Pairs[i].Target=apply(p.Transform,p.Pairs[i].Source)}
   q:=p.Pairs[0]; q.ID="extra"; q.Source=Point{math.MaxFloat64,math.MaxFloat64,0}; q.Target=Point{}; p.Pairs=append(p.Pairs,q)
  }},
  {"transformed_infinity",func(p *Pack){p.Pairs[6].Source.X=math.MaxFloat64}},
  {"squared_norm_overflow",func(p *Pack){p.Pairs[6].Target.X=1e200}},
  {"sigma_overflow",func(p *Pack){p.Pairs[6].Target.X+=.01;p.Pairs[6].SourceUncertaintyM=math.SmallestNonzeroFloat64;p.Pairs[6].TargetUncertaintyM=math.SmallestNonzeroFloat64}},
 } {
  t.Run(tc.name,func(t *testing.T){
   p:=fixture();tc.mutate(&p)
   r,e:=Evaluate(p)
   _,j:=json.Marshal(r)
   t.Logf("status=%s err=%v marshal=%v",r.Status,e,j)
   if e==nil||!strings.Contains(e.Error(),"NONFINITE_DERIVED_LANDMARK")||j!=nil||strings.HasPrefix(r.Status,"MECHANICAL"){t.Fatal("nonfinite derived receipt not safely refused")}
   if f,e:=Fingerprint(p);e==nil||f!=""{t.Fatal("malformed numeric pack fingerprinted",f,e)}
  })
 }
}

func TestFiniteDerivedBaseline(t *testing.T){
 p:=fixture();r,e:=Evaluate(p);if e!=nil||!strings.HasPrefix(r.Status,"MECHANICAL"){t.Fatal(r,e)}
 if _,e:=json.Marshal(r);e!=nil{t.Fatal(e)}
 p.Pairs[6].Target.X+=.04;r,e=Evaluate(p);if e!=nil||r.Status!="HOLD_LANDMARK_GEOMETRY_RESIDUAL"{t.Fatal(r,e)}
 if _,e:=json.Marshal(r);e!=nil{t.Fatal(e)}
}
