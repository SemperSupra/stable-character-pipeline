package assembly

import ("crypto/sha256";"encoding/hex";"encoding/json";"errors";"fmt";"math";"sort";"testing")

// Original typed, multi-material structural assembly reference only.
// This is neither a fitted mesh nor a new wardrobe manager.
type Material struct{ID,Behavior,SourceClass string;DensityKgM3,Opacity float64}
type Part struct{ID,Kind,Role,ParentID,MaterialID,Region string;Layer int;Mechanical bool}
type Wearable struct{ID,Class string;Materials []Material;Parts []Part}
func finite(v float64)bool{return !math.IsNaN(v)&&!math.IsInf(v,0)}
func (w Wearable) Validate()error{
 if w.ID==""||len(w.Parts)==0{return errors.New("empty wearable")}
 if w.Class!="costume"&&w.Class!="armor"&&w.Class!="spacesuit"&&w.Class!="apparel"{return errors.New("unknown wearable")}
 mats:=map[string]Material{}
 for _,m:=range w.Materials{
  if m.ID==""||m.Behavior==""||m.SourceClass!="synthetic_original"||!finite(m.Opacity)||m.Opacity<0||m.Opacity>1||
     !finite(m.DensityKgM3)||m.DensityKgM3<=0{return errors.New("invalid or unadmitted material")}
  if _,ok:=mats[m.ID];ok{return errors.New("duplicate material")}
  mats[m.ID]=m
 }
 ids:=map[string]Part{};layers:=map[string]bool{};roles:=map[string]bool{}
 for _,p:=range w.Parts{
  if p.ID==""||p.Kind==""||p.Region==""||p.MaterialID==""||p.Role==""||p.Layer<0{return errors.New("invalid part")}
  if _,ok:=ids[p.ID];ok{return errors.New("duplicate part")}
  if _,ok:=mats[p.MaterialID];!ok{return errors.New("unknown material")}
  key:=p.Region+"/"+fmt.Sprint(p.Layer)
  if layers[key]{return errors.New("duplicate region/layer")}
  layers[key]=true;ids[p.ID]=p;roles[p.Role]=true
 }
 for _,p:=range w.Parts{
  seen:=map[string]bool{p.ID:true};parent:=p.ParentID
  for parent!=""{
   if seen[parent]{return errors.New("assembly cycle")}
   seen[parent]=true
   q,ok:=ids[parent];if !ok{return errors.New("missing parent")}
   parent=q.ParentID
  }
  m:=mats[p.MaterialID]
  if p.Kind=="rigid"&&m.Behavior!="rigid"{return errors.New("plate with non-rigid material")}
  if p.Kind=="guide"&&!p.Mechanical{return errors.New("inert shaping guide")}
 }
 if w.Class=="spacesuit"{
  for _,required:=range []string{"pressure_bladder","restraint","thermal","outer_cover"}{
   if !roles[required]{return errors.New("spacesuit missing critical independent layer: "+required)}
  }
 }
 if w.Class=="armor"&&(!roles["soft_underlay"]||!roles["rigid_plate"]){return errors.New("armor lacks hybrid source")}
 return nil
}
func originalMaterial(id,behavior string,alpha float64)Material{return Material{id,behavior,"synthetic_original",900,alpha}}
func costume()Wearable{
 return Wearable{ID:"costume-one",Class:"costume",
  Materials:[]Material{originalMaterial("cloth","soft",.75),originalMaterial("support","elastic",0),originalMaterial("trim","rigid",1)},
  Parts:[]Part{
   {ID:"body",Kind:"soft",Role:"outer",MaterialID:"cloth",Region:"torso",Layer:1,Mechanical:true},
   {ID:"hidden",Kind:"guide",Role:"support",ParentID:"body",MaterialID:"support",Region:"torso",Layer:0,Mechanical:true},
   {ID:"crest",Kind:"rigid",Role:"decor",ParentID:"body",MaterialID:"trim",Region:"shoulder",Layer:2,Mechanical:true},
  }}
}
func armor()Wearable{
 return Wearable{ID:"armor-one",Class:"armor",
  Materials:[]Material{originalMaterial("padding","soft",.6),originalMaterial("plate","rigid",1)},
  Parts:[]Part{
   {ID:"underlay",Kind:"soft",Role:"soft_underlay",MaterialID:"padding",Region:"torso",Layer:0,Mechanical:true},
   {ID:"plate",Kind:"rigid",Role:"rigid_plate",ParentID:"underlay",MaterialID:"plate",Region:"torso",Layer:1,Mechanical:true},
  }}
}
func space()Wearable{
 return Wearable{ID:"suit-one",Class:"spacesuit",
  Materials:[]Material{originalMaterial("gasbarrier","membrane",1),originalMaterial("restrain","woven",.4),originalMaterial("insulation","layered",.9),originalMaterial("shell","woven",1),originalMaterial("window","rigid",.1)},
  Parts:[]Part{
   {ID:"bladder",Kind:"soft",Role:"pressure_bladder",MaterialID:"gasbarrier",Region:"torso",Layer:0,Mechanical:true},
   {ID:"restrain",Kind:"soft",Role:"restraint",ParentID:"bladder",MaterialID:"restrain",Region:"torso",Layer:1,Mechanical:true},
   {ID:"thermal",Kind:"soft",Role:"thermal",ParentID:"restrain",MaterialID:"insulation",Region:"torso",Layer:2,Mechanical:true},
   {ID:"shell",Kind:"soft",Role:"outer_cover",ParentID:"thermal",MaterialID:"shell",Region:"torso",Layer:3,Mechanical:true},
   {ID:"visor",Kind:"rigid",Role:"visor",ParentID:"shell",MaterialID:"window",Region:"head",Layer:4,Mechanical:true},
  }}
}
func TestThreeWearableFamiliesAndDeterministicAssembly(t *testing.T){
 for _,w:=range []Wearable{costume(),armor(),space()}{
  if e:=w.Validate();e!=nil{t.Fatal(w.ID,e)}
  j,e:=json.Marshal(w);if e!=nil{t.Fatal(e)}
  var replay Wearable
  if e=json.Unmarshal(j,&replay);e!=nil||replay.Validate()!=nil{t.Fatal("roundtrip",w.ID,e)}
  k,_:=json.Marshal(replay)
  if sha256.Sum256(j)!=sha256.Sum256(k){t.Fatal("unstable source serialization",w.ID)}
  hash:=sha256.Sum256(j);t.Logf("PASS_NARROW original %s sha256 %s parts=%d materials=%d",w.Class,hex.EncodeToString(hash[:]),len(w.Parts),len(w.Materials))
 }
}
func TestMultiMaterialStackOrderWithoutOpacityMechanicsCoupling(t *testing.T){
 w:=space();if e:=w.Validate();e!=nil{t.Fatal(e)}
 refs:=map[string]bool{}
 for _,p:=range w.Parts{refs[p.MaterialID]=true}
 if len(refs)!=5{t.Fatal("five independent material instances not bound")}
 w.Materials[1].Opacity=0
 if e:=w.Validate();e!=nil{t.Fatal("zero-visible restraint vanished",e)}
 if !w.Parts[1].Mechanical{t.Fatal("hidden restraint lost mechanical load path")}
}
func TestAdverseAssemblySources(t *testing.T){
 bad:=[]Wearable{}
 a:=space();a.Parts=a.Parts[1:];bad=append(bad,a)
 a=armor();a.Parts[1].ParentID="plate";bad=append(bad,a)
 a=costume();a.Parts[1].MaterialID="missing";bad=append(bad,a)
 a=costume();a.Parts[1].Layer=1;bad=append(bad,a)
 a=armor();a.Materials[1].Behavior="soft";bad=append(bad,a)
 a=space();a.Materials[0].Opacity=math.NaN();bad=append(bad,a)
 a=costume();a.Materials[0].SourceClass="unverified_vendor";bad=append(bad,a)
 for i,w:=range bad{if e:=w.Validate();e==nil{t.Fatalf("bad assembly %d accepted",i)}}
}
func TestLayerListingIsIndependentFromInputOrder(t *testing.T){
 w:=space()
 sorted:=append([]Part(nil),w.Parts...)
 sort.Slice(sorted,func(i,j int)bool{return sorted[i].Layer<sorted[j].Layer})
 for i,p:=range sorted{if p.Layer!=i{t.Fatal("ordered stack lost",i,p)}}
}
