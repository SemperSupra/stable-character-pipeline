package regionalwarp

import (
 "encoding/json"
 "math"
 "strings"
 "testing"
)

func TestHeldoutSourceDisjoint(t *testing.T) {
 for _,name:=range []string{"training_alias","heldout_alias","signed_zero_alias"} {
  t.Run(name,func(t *testing.T){
   p,h:=testPack()
   switch name {
   case "training_alias":
    h[0].Source,h[0].Target=p.Pairs[0].Source,p.Pairs[0].Target
   case "heldout_alias":
    h[1].Source,h[1].Target=h[0].Source,h[0].Target
   case "signed_zero_alias":
    h[0].Source,h[0].Target=p.Pairs[0].Source,p.Pairs[0].Target
    h[0].Source.Y=math.Copysign(0,-1)
   }
   _,out,e:=Fit(p,h,Default())
   if e==nil||e.Error()!="INVALID_OR_NONINDEPENDENT_HELDOUT"||!strings.HasPrefix(out.Status,"HOLD_"){t.Errorf("alias not refused: status=%s error=%v",out.Status,e)}
  })
 }
}

func TestDerivedWarpReceipts(t *testing.T) {
 for _,name:=range []string{"heldout_target_overflow","heldout_source_overflow","upstream_residual_overflow"} {
  t.Run(name,func(t *testing.T){
   p,h:=testPack()
   want:="NONFINITE_NONRIGID_RESIDUAL"
   switch name {
   case "heldout_target_overflow": h[0].Target.X=1e200
   case "heldout_source_overflow": h[0].Source.X=1e200
   case "upstream_residual_overflow":
    p.Pairs[6].Source.X=1e200
    want="SOURCE_LANDMARK_GATE_FAILED"
   }
   _,out,e:=Fit(p,h,Default())
   if e==nil||e.Error()!=want||!strings.HasPrefix(out.Status,"HOLD_"){t.Errorf("expected %s: status=%s error=%v",want,out.Status,e)}
   if _,err:=json.Marshal(out);err!=nil{t.Errorf("unserializable HOLD: %v",err)}
  })
 }
}
