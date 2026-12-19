package regionalwarp

import (
 "encoding/json"
 "testing"
 "example.org/scp/anatomy-bakeoff/landmarks"
)

func TestNonfiniteJacobianReceipt(t *testing.T) {
 for _,tc:=range []struct{name string; a,b float64; first bool}{
  {"opposed_first",1e308,-1e308,true},
  {"opposed_late",1e308,-1e308,false},
  {"midpoint_overflow",1e308,1.1e308,false},
 } {
  t.Run(tc.name,func(t *testing.T){
   p,h:=testPack()
   a,b:=p.Pairs[0],p.Pairs[1]
   a.ID="extra-a"; b.ID="extra-b"
   a.Source=P{X:tc.a};a.Target=a.Source
   b.Source=P{X:tc.b};b.Target=b.Source
   if tc.first{p.Pairs=append([]landmarks.Pair{a,b},p.Pairs...)}else{p.Pairs=append(p.Pairs,a,b)}
   c,out,e:=Fit(p,h,Default())
   _,j:=json.Marshal(out)
   t.Logf("status=%s error=%v min=%g max=%g marshal=%v",out.Status,e,out.MinJacobianRatio,out.MaxJacobianRatio,j)
   if e==nil||e.Error()!="NONFINITE_NONRIGID_JACOBIAN"||out.Status!="HOLD_NONFINITE_NONRIGID_JACOBIAN"||j!=nil||len(c.centers)!=0||out.MinJacobianRatio!=0||out.MaxJacobianRatio!=0{t.Fatal("incomplete Jacobian measurement not safely refused")}
  })
 }
}
