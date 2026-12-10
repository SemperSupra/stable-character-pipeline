package contracts

import ("errors";"testing")

// Workcell-local material capability checks only. The canonical character
// identity, wardrobe architecture and CPE authority remain elsewhere.
// Fictional scene overrides MUST be marked, never promoted as measured physics.
type Claim struct {
 Property,Value,Band,View,Reality,ExceptionID,Mechanism string
 StartFrame,EndFrame int
}
type Result struct{RealityClasses map[string]int;ExceptionCount int}
func known(c Claim)bool{
 switch c.Property{
 case "opacity":return c.Value=="transparent"||c.Value=="opaque"||c.Value=="translucent"
 case "mass":return c.Value=="zero"||c.Value=="positive"
 case "stiffness":return c.Value=="zero"||c.Value=="positive"
 case "healing":return c.Value=="resource_bound"||c.Value=="instant"
 case "cloaking":return c.Value=="none"||c.Value=="view_limited"||c.Value=="universal"
 default:return false
 }
}
func intersects(a,b Claim)bool{
 band:=a.Band==b.Band||a.Band=="all"||b.Band=="all"
 view:=a.View==b.View||a.View=="all"||b.View=="all"
 time:=a.StartFrame<=b.EndFrame&&b.StartFrame<=a.EndFrame
 return band&&view&&time
}
func Validate(claims []Claim)(Result,error){
 if len(claims)==0||len(claims)>100{return Result{},errors.New("bad number of source claims")}
 res:=Result{RealityClasses:map[string]int{}}
 for _,c:=range claims{
  if !known(c)||c.Band==""||c.View==""||c.StartFrame<0||c.EndFrame<c.StartFrame||c.Mechanism==""{
   return Result{},errors.New("invalid or unidentifiable material property")
  }
  if c.Reality!="bounded_proxy"&&c.Reality!="extrapolative_proxy"&&c.Reality!="fictional"{
   return Result{},errors.New("unknown reality")
  }
  if c.Reality=="fictional"{
   if c.ExceptionID==""{return Result{},errors.New("fictional property has no exception authority")}
   res.ExceptionCount++
  }else{
   if c.ExceptionID!=""{return Result{},errors.New("false physical reality with fictional override")}
   if c.Property=="cloaking"&&c.Value=="universal"{
    return Result{},errors.New("all-band all-view invisibility not physically qualified")
   }
   if c.Property=="healing"&&c.Value=="instant"{
    return Result{},errors.New("instant energy-free healing not physically qualified")
   }
  }
  res.RealityClasses[c.Reality]++
 }
 for i:=range claims{
  a:=claims[i]
  for j:=i+1;j<len(claims);j++{
   b:=claims[j]
   if !intersects(a,b){continue}
   if a.Property=="opacity"&&b.Property=="opacity"&&a.Value!=b.Value{
    // One world-pixel in the same band/view/time cannot simultaneously
    // have two incompatible base optical states without compositing rules.
    if a.Reality!="fictional"&&b.Reality!="fictional"{
     return Result{},errors.New("overlapping incompatible opacity")
    }
   }
   if (a.Property=="mass"&&a.Value=="zero"&&b.Property=="stiffness"&&b.Value=="positive")||
      (b.Property=="mass"&&b.Value=="zero"&&a.Property=="stiffness"&&a.Value=="positive"){
    if a.Reality!="fictional"&&b.Reality!="fictional"{
     return Result{},errors.New("finite mechanical stiffness with zero mass has no grounded model")
    }
   }
  }
 }
 return res,nil
}
func bounded(prop,value,band,view string,start,end int)Claim{
 return Claim{Property:prop,Value:value,Band:band,View:view,Reality:"bounded_proxy",Mechanism:"original_synthetic_reference",StartFrame:start,EndFrame:end}
}
func TestOpticalOppositesAcrossBandViewAndTime(t *testing.T){
 a:=bounded("opacity","transparent","visible","front",0,35)
 b:=bounded("opacity","opaque","visible","front",36,71)
 if _,e:=Validate([]Claim{a,b});e!=nil{t.Fatal("state switching rejected",e)}
 c:=bounded("opacity","opaque","thermal_ir","front",0,35)
 if _,e:=Validate([]Claim{a,c});e!=nil{t.Fatal("wavelength-dependent response rejected",e)}
 d:=bounded("opacity","opaque","visible","back",0,35)
 if _,e:=Validate([]Claim{a,d});e!=nil{t.Fatal("different side/view rejected",e)}
 e:=bounded("opacity","opaque","visible","front",35,71)
 if _,err:=Validate([]Claim{a,e});err==nil{t.Fatal("overlap at shared frame ignored")}
}
func TestMixedGroundedAndExplicitFictionalMaterial(t *testing.T){
 mechanicallyGrounded:=bounded("stiffness","positive","all","all",0,71)
 optical:=bounded("cloaking","universal","all","all",0,71)
 if _,e:=Validate([]Claim{mechanicallyGrounded,optical});e==nil{t.Fatal("physics-based universal invisibility accepted")}
 optical.Reality="fictional";optical.ExceptionID="scene-fiction-rule-001";optical.Mechanism="world-space art direction"
 got,e:=Validate([]Claim{mechanicallyGrounded,optical})
 if e!=nil||got.ExceptionCount!=1||got.RealityClasses["bounded_proxy"]!=1{t.Fatal(got,e)}
 if _,e:=Validate([]Claim{mechanicallyGrounded,optical, bounded("opacity","opaque","visible","front",0,71)});e!=nil{
  t.Fatal("fictional visual override blocked mechanically legitimate garment",e)
 }
}
func TestPhysicalMassStiffnessContradiction(t *testing.T){
 zero:=bounded("mass","zero","all","all",0,71)
 stiff:=bounded("stiffness","positive","all","all",0,71)
 if _,e:=Validate([]Claim{zero,stiff});e==nil{t.Fatal("massless structure mechanically accepted")}
 zero.Reality="fictional";zero.ExceptionID="scene-fiction-massless-001";zero.Mechanism="explicit fictional constraint"
 if _,e:=Validate([]Claim{zero,stiff});e!=nil{t.Fatal("documented fictional mass exception rejected",e)}
}
func Test72FrameTransparentOpaqueControllerProjection(t *testing.T){
 transparent,opaque:=0,0
 for frame:=0;frame<72;frame++{
  value:="transparent";if frame>=36{value="opaque"}
  c:=bounded("opacity",value,"visible","front",frame,frame)
  if _,e:=Validate([]Claim{c});e!=nil{t.Fatal(frame,e)}
  if value=="transparent"{transparent++}else{opaque++}
 }
 if transparent!=36||opaque!=36{t.Fatal("wrong transition frame")}
 t.Log("PASS_NARROW 72 original material-state frame classifications, two mutually exclusive phases")
}
func TestMalformedAndUndeclaredRealityFailsClosed(t *testing.T){
 cases:=[]Claim{
  {Property:"opacity",Value:"opaque",Band:"visible",View:"front",Reality:"fictional",Mechanism:"unknown"},
  {Property:"healing",Value:"instant",Band:"all",View:"all",Reality:"bounded_proxy",Mechanism:"chemical"},
  {Property:"mass",Value:"zero",Band:"all",View:"all",Reality:"unverified",Mechanism:"magical"},
  {Property:"unknown",Value:"invisible",Band:"all",View:"all",Reality:"fictional",ExceptionID:"x",Mechanism:"unknown"},
  {Property:"opacity",Value:"opaque",Band:"visible",View:"front",Reality:"bounded_proxy",Mechanism:"x",StartFrame:10,EndFrame:2},
 }
 for i,c:=range cases{if _,e:=Validate([]Claim{c});e==nil{t.Fatalf("invalid material %d accepted",i)}}
}
