package assembly

import (
 "math"
 "strings"
 "testing"
 "scp.local/garment-anatomy-boundary-r11/boundary"
)
func originalLayers()[]boundary.MaterialLayer{return []boundary.MaterialLayer{
 {ID:"skin-pigment",Role:"body_paint",MaterialID:"original-rgb",Mode:"pigment",VisualOpacity:.7,PhysicalMassKg:0,MechanicallyActive:false},
 {ID:"invisible-restraint",Role:"hidden_support",MaterialID:"original-anisotropic-elastic",
  Mode:"soft_garment",VisualOpacity:0,PhysicalMassKg:.3,MechanicallyActive:true,AnchorIDs:[]string{"original-skin-anchor"}},
 {ID:"soft-underlay",Role:"underlay",MaterialID:"original-foam",
  Mode:"soft_garment",VisualOpacity:.5,PhysicalMassKg:.2,MechanicallyActive:true},
 {ID:"rigid-plate",Role:"hard-shell",MaterialID:"original-rigid",
  Mode:"rigid_plate",VisualOpacity:1,PhysicalMassKg:1.5,MechanicallyActive:true},
 {ID:"bonded-film",Role:"surface-coating",MaterialID:"original-latex",
  Mode:"bonded_coating",VisualOpacity:.25,PhysicalMassKg:.08,MechanicallyActive:true},
 }}
func TestHybridCostumeArmorPressureLayerResponsibilities(t *testing.T){
 layers:=originalLayers()
 seen:=map[string]bool{}
 for _,l:=range layers{
  if e:=l.Validate();e!=nil{t.Fatal(l.ID,e)}
  if seen[l.ID]{t.Fatal("duplicate layer")}
  seen[l.ID]=true
 }
 hidden:=layers[1];if hidden.VisualOpacity!=0||!hidden.MechanicallyActive||hidden.PhysicalMassKg<=0{t.Fatal("design-invisible restraint lost physics")}
 if layers[0].MechanicallyActive||layers[0].PhysicalMassKg!=0{t.Fatal("body paint incorrectly treated as compressive elastic")}
 if layers[3].Mode!="rigid_plate"||layers[2].Mode!="soft_garment"{t.Fatal("hybrid wearable material conflation")}
 t.Log("PASS_NARROW original multi-material soft-rigid-pigment-coating roles separated")
}
func Test72FrameVisibilityNoImpactOnPhysicalAttachment(t *testing.T){
 l:=originalLayers()[1]
 frozenMass:=l.PhysicalMassKg
 frozenAnchors:=strings.Join(l.AnchorIDs,",")
 for f:=0;f<72;f++{
  l.VisualOpacity=.5+.5*math.Sin(float64(f)*math.Pi/36)
  if e:=l.Validate();e!=nil{t.Fatal(f,e)}
  if !l.MechanicallyActive||l.PhysicalMassKg!=frozenMass||strings.Join(l.AnchorIDs,",")!=frozenAnchors{
   t.Fatal("visibility changed physical attachment")
  }
 }
}
func TestInvalidMaterialModesAndPigmentPhysicsRefused(t *testing.T){
 layers:=originalLayers()
 broken:=[]boundary.MaterialLayer{}
 q:=layers[0];q.MechanicallyActive=true;broken=append(broken,q)
 q=layers[0];q.PhysicalMassKg=.001;broken=append(broken,q)
 q=layers[1];q.PhysicalMassKg=0;broken=append(broken,q)
 q=layers[1];q.VisualOpacity=math.NaN();broken=append(broken,q)
 q=layers[1];q.VisualOpacity=1.5;broken=append(broken,q)
 q=layers[1];q.Mode="unknown_mystery";broken=append(broken,q)
 q=layers[1];q.MaterialID="";broken=append(broken,q)
 for i,b:=range broken{if e:=b.Validate();e==nil{t.Fatalf("invalid material %d accepted",i)}}
}
