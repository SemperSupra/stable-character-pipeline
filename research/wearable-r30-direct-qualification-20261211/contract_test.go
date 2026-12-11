package integration

import (
 "fmt"
 "math"
 "strings"
 "testing"
 "scp.local/garment-anatomy-boundary-r11/boundary"
)

// This is a reduced research contract, not a physical solver or rights issuer.
// The expected manifest is independently supplied by the caller.
type Spec struct {
 ID, Material, Role, Mode, Anchor string
 AreaM2, ThicknessM, DensityKgM3 float64
}
type Joint struct {
 Inner, Outer, Mode string
 ShearNPerM, ResistanceKPerW float64
}
type Plan struct {
 BodyRevision, GarmentRevision, Units string
 Specs []Spec
 Joints []Joint
}
type State struct {
 Layer boundary.MaterialLayer
 Damage, StoredJ, SupplyJ, WorkJ, LossJ, SpillJ float64 // cumulative ledgers except stored
}
type Snapshot struct {
 BodyRevision, GarmentRevision, Units string
 Frame int
 States []State
 Joints []Joint
}
func finite(x float64)bool{return !math.IsNaN(x)&&!math.IsInf(x,0)}
func nonnegative(xs ...float64)bool{for _,x:=range xs{if !finite(x)||x<0{return false}};return true}
func close(a,b float64)bool{return finite(a)&&finite(b)&&math.Abs(a-b)<=1e-10*math.Max(1,math.Max(math.Abs(a),math.Abs(b)))}
func validate(p Plan, s Snapshot, prev *Snapshot, skin boundary.Surface, anchors map[string]boundary.Anchor)error{
 bad:=func(reason string)error{return fmt.Errorf("%s",reason)}
 if e:=skin.Validate();e!=nil{return e}
 if p.Units!="SI-v1"||p.BodyRevision==""||p.GarmentRevision==""||s.Units!=p.Units||s.BodyRevision!=p.BodyRevision||s.GarmentRevision!=p.GarmentRevision||s.Frame!=skin.Source.Frame||s.Frame<0{return bad("source/units/clock")}
 if len(s.States)!=len(p.Specs)||len(s.Joints)!=len(p.Joints)||len(p.Specs)==0{return bad("incomplete assembly")}
 if prev==nil {if s.Frame!=0{return bad("missing predecessor")}} else {
  if prev.Frame+1!=s.Frame||prev.BodyRevision!=p.BodyRevision||prev.GarmentRevision!=p.GarmentRevision||prev.Units!=p.Units||len(prev.States)!=len(s.States){return bad("predecessor mismatch")}
 }
 seen:=map[string]bool{}
 physical:=[]string{}
 for i,sp:=range p.Specs{
  st:=s.States[i];l:=st.Layer
  if e:=l.Validate();e!=nil{return e}
  if seen[sp.ID]||l.ID!=sp.ID||l.MaterialID!=sp.Material||l.Role!=sp.Role||l.Mode!=sp.Mode{return bad("layer identity/order")}
  seen[sp.ID]=true
  if !nonnegative(sp.AreaM2,sp.ThicknessM,sp.DensityKgM3,st.Damage,st.StoredJ,st.SupplyJ,st.WorkJ,st.LossJ,st.SpillJ)||sp.AreaM2<=0||st.Damage>1{return bad("nonfinite or invalid state")}
  if !close(l.PhysicalMassKg,sp.AreaM2*sp.ThicknessM*sp.DensityKgM3){return bad("mass/unit mismatch")}
  if sp.Mode=="pigment" {
   if sp.ThicknessM!=0||l.MechanicallyActive||len(l.AnchorIDs)!=0||st.Damage+st.StoredJ+st.SupplyJ+st.WorkJ+st.LossJ+st.SpillJ!=0{return bad("pigment mechanics")}
  }else{
   if sp.ThicknessM<=0||sp.DensityKgM3<=0||!l.MechanicallyActive||len(l.AnchorIDs)!=1||l.AnchorIDs[0]!=sp.Anchor{return bad("physical presence or anchor")}
   a,ok:=anchors[sp.Anchor];if !ok||a.ID!=sp.Anchor{return bad("unbound anchor")}
   if e:=a.Validate(skin);e!=nil{return e}
   physical=append(physical,l.ID)
  }
  if prev==nil {
   if st.SupplyJ!=0||st.WorkJ!=0||st.LossJ!=0||st.SpillJ!=0{return bad("initial ledger")}
  }else{
   old:=prev.States[i]
   if old.Layer.ID!=l.ID||st.Damage<old.Damage||st.SupplyJ<old.SupplyJ||st.WorkJ<old.WorkJ||st.LossJ<old.LossJ||st.SpillJ<old.SpillJ{return bad("history regression")}
   if !close(old.StoredJ+(st.SupplyJ-old.SupplyJ),st.StoredJ+(st.WorkJ-old.WorkJ)+(st.LossJ-old.LossJ)+(st.SpillJ-old.SpillJ)){return bad("energy imbalance")}
  }
 }
 if len(physical)<1||len(p.Joints)!=len(physical)-1{return bad("missing physical adjacency")}
 for i,j:=range s.Joints{
  if j!=p.Joints[i]||j.Inner!=physical[i]||j.Outer!=physical[i+1]||!nonnegative(j.ShearNPerM,j.ResistanceKPerW){return bad("joint identity/order/parameters")}
  if (j.Mode=="free"&&j.ShearNPerM!=0)||(j.Mode=="elastic"&&j.ShearNPerM<=0)||(j.Mode!="free"&&j.Mode!="elastic"){return bad("joint law")}
 }
 return nil
}
func fixture()(Plan,Snapshot,boundary.Surface,map[string]boundary.Anchor){
 skin:=boundary.Surface{Source:boundary.Source{CanonicalID:"synthetic-body",Coordinate:boundary.CoordinateFrame,Units:boundary.Unit,Coverage:"external_skin",Rights:"original_synthetic"},Vertices:[]boundary.Vec3{{X:0,Y:0,Z:0},{X:1,Y:0,Z:0},{X:0,Y:1,Z:0}},Triangles:[]boundary.Triangle{{0,1,2}},TriangleRegions:[]string{"synthetic-patch"}}
 h,e:=skin.TopologyDigest();if e!=nil{panic(e)};skin.Source.TopologySHA256=h
 a:=boundary.Anchor{ID:"a",Region:"synthetic-patch",CanonicalID:skin.Source.CanonicalID,TopologySHA256:h,Triangle:0,Barycentric:[3]float64{.5,.25,.25}}
 p:=Plan{BodyRevision:strings.Repeat("a",64),GarmentRevision:strings.Repeat("b",64),Units:"SI-v1",
 Specs:[]Spec{{"pigment","rgb","paint","pigment","",1,0,0},{"hidden","elastic","restraint","soft_garment","a",2,.001,150},{"plate","rigid","shell","rigid_plate","a",1,.002,500}},
 Joints:[]Joint{{"hidden","plate","elastic",25,0.2}}}
 s:=Snapshot{BodyRevision:p.BodyRevision,GarmentRevision:p.GarmentRevision,Units:p.Units,Joints:append([]Joint(nil),p.Joints...)}
 for _,sp:=range p.Specs{
  l:=boundary.MaterialLayer{ID:sp.ID,MaterialID:sp.Material,Role:sp.Role,Mode:sp.Mode,VisualOpacity:1,PhysicalMassKg:sp.AreaM2*sp.ThicknessM*sp.DensityKgM3,MechanicallyActive:sp.Mode!="pigment"}
  if l.MechanicallyActive{l.AnchorIDs=[]string{sp.Anchor}}
  s.States=append(s.States,State{Layer:l})
 }
 s.States[1].Layer.VisualOpacity=0;s.States[1].StoredJ=4
 return p,s,skin,map[string]boundary.Anchor{"a":a}
}
func clone(s Snapshot)Snapshot{q:=s;q.States=append([]State(nil),s.States...);q.Joints=append([]Joint(nil),s.Joints...);for i:=range q.States{q.States[i].Layer.AnchorIDs=append([]string(nil),q.States[i].Layer.AnchorIDs...)};return q}
func TestBoundOrderedMaterialTimeline(t *testing.T){
 p,s,skin,a:=fixture()
 if e:=validate(p,s,nil,skin,a);e!=nil{t.Fatal(e)}
 old:=s
 for i:=1;i<=72;i++{
  q:=clone(old);q.Frame=i;skin.Source.Frame=i;skin.Vertices[2].Y=1+float64(i)/1000
  z:=&q.States[1];z.Layer.VisualOpacity=float64(i%9)/8;z.Damage=float64(i)/100;z.SupplyJ+=.5;z.WorkJ+=.2;z.LossJ+=.1;z.SpillJ+=.1;z.StoredJ+=.1
  if e:=validate(p,q,&old,skin,a);e!=nil{t.Fatal(i,e)}
  old=q
 }
 t.Log("R30_ABI 73 snapshots with fixed independently declared layer/anchor order, changing geometry and visual state")
}
func TestFailClosedBoundaries(t *testing.T){
 p,prev,skin,a:=fixture();prev.States[1].Damage=.3
 q:=clone(prev);q.Frame=1;skin.Source.Frame=1
 if e:=validate(p,q,&prev,skin,a);e!=nil{t.Fatal(e)}
 negatives:=map[string]func(*Snapshot){
  "stale-source":func(s *Snapshot){s.BodyRevision=strings.Repeat("c",64)},
  "wrong-unit":func(s *Snapshot){s.Units="mm"},
  "wrong-clock":func(s *Snapshot){s.Frame=2},
  "layer-reorder":func(s *Snapshot){s.States[1],s.States[2]=s.States[2],s.States[1]},
  "duplicate-layer":func(s *Snapshot){s.States[2]=s.States[1]},
  "missing-joint":func(s *Snapshot){s.Joints=nil},
  "joint-reversal":func(s *Snapshot){s.Joints[0].Inner,s.Joints[0].Outer=s.Joints[0].Outer,s.Joints[0].Inner},
  "joint-NaN":func(s *Snapshot){s.Joints[0].ResistanceKPerW=math.NaN()},
  "hidden-disabled":func(s *Snapshot){s.States[1].Layer.MechanicallyActive=false},
  "mass-drift":func(s *Snapshot){s.States[1].Layer.PhysicalMassKg*=2},
  "foreign-anchor":func(s *Snapshot){s.States[1].Layer.AnchorIDs[0]="foreign"},
  "damage-reset":func(s *Snapshot){s.States[1].Damage=0},
  "energy-created":func(s *Snapshot){s.States[1].StoredJ++},
  "energy-NaN":func(s *Snapshot){s.States[1].SupplyJ=math.NaN()},
  "paint-force":func(s *Snapshot){s.States[0].Layer.MechanicallyActive=true},
 }
 for name,mutate:=range negatives{t.Run(name,func(t *testing.T){bad:=clone(q);mutate(&bad);if e:=validate(p,bad,&prev,skin,a);e==nil{t.Fatal("false accept")}})}
 skin.TriangleRegions[0]="other"
 if e:=validate(p,q,&prev,skin,a);e==nil{t.Fatal("stale surface accepted")}
 t.Log("R30_ABI 16 negative controls rejected")
}
