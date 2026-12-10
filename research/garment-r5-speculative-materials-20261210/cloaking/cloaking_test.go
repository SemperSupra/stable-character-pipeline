package cloaking

import ("errors";"math";"testing")

// An original toy appearance/view-parallax model; not a waveguide,
// optical cloaking demonstration, camera reconstruction or native rendering.
type Material struct{
 Mode,Reality,ExceptionID string
 MaxViewDelta,EnergyPerFrameJ float64
 AffectShadows,AffectThermal,AffectRadar bool
}
type Result struct{
 AppearanceError float64
 VisualHidden,ShadowHidden,ThermalHidden,RadarHidden bool
 GeometrySolid,PhysicsException,WithinViewEnvelope bool
 EnergySpentJ float64
}
func finite(v float64)bool{return !math.IsNaN(v)&&!math.IsInf(v,0)}
func (m Material) Validate()error{
 if m.Mode=="universal_fiction"{
  if m.Reality!="fictional"||m.ExceptionID==""{return errors.New("undocumented impossible world effect")}
  return nil
 }
 if m.Mode!="active_screen"||m.Reality!="bounded_proxy"{return errors.New("invalid or unadmitted cloak")}
 if !finite(m.MaxViewDelta)||m.MaxViewDelta<=0||!finite(m.EnergyPerFrameJ)||m.EnergyPerFrameJ<=0{return errors.New("unbounded active system")}
 if m.AffectThermal||m.AffectRadar||m.AffectShadows{return errors.New("visible display cannot erase other signatures")}
 return nil
}
func background(cameraX float64)(float64,error){
 if !finite(cameraX)||cameraX< -1||cameraX>1{return 0,errors.New("camera out of range")}
 return .5+.3*cameraX,nil
}
// For active screen, the source display is calibrated at referenceViewX.
// A different viewer sees a potentially wrong scene background and the
// physical cloth still occludes/shadows and emits thermally.
func Evaluate(m Material,referenceViewX,observerViewX,energyAvailableJ float64)(Result,error){
 if e:=m.Validate();e!=nil{return Result{},e}
 if !finite(energyAvailableJ)||energyAvailableJ<0{return Result{},errors.New("invalid supply")}
 actual,e:=background(observerViewX);if e!=nil{return Result{},e}
 sampled,e:=background(referenceViewX);if e!=nil{return Result{},e}
 if m.Mode=="universal_fiction"{
  return Result{VisualHidden:true,ShadowHidden:m.AffectShadows,ThermalHidden:m.AffectThermal,
   RadarHidden:m.AffectRadar,GeometrySolid:true,PhysicsException:true,WithinViewEnvelope:true},nil
 }
 // Repeated floating-point metering may leave an ulp-scale difference at
 // an exact zero-budget boundary. Spend the actual available residual rather
 // than invent energy or silently denying one last paid simulation frame.
 if energyAvailableJ<m.EnergyPerFrameJ &&
    m.EnergyPerFrameJ-energyAvailableJ>1e-12*math.Max(1,m.EnergyPerFrameJ){
  return Result{VisualHidden:false,GeometrySolid:true},errors.New("display unavailable without power")
 }
 spent:=math.Min(energyAvailableJ,m.EnergyPerFrameJ)
 delta:=math.Abs(observerViewX-referenceViewX)
 errVal:=math.Abs(actual-sampled)
 return Result{AppearanceError:errVal,VisualHidden:errVal<1e-8,ShadowHidden:false,ThermalHidden:false,
  RadarHidden:false,GeometrySolid:true,PhysicsException:false,WithinViewEnvelope:delta<=m.MaxViewDelta,
  EnergySpentJ:spent},nil
}
func screen()Material{return Material{Mode:"active_screen",Reality:"bounded_proxy",MaxViewDelta:.03,EnergyPerFrameJ:.2}}
func TestOneCameraCamoFailsMultiCameraParallax(t *testing.T){
 m:=screen()
 center,e:=Evaluate(m,0,0,1);if e!=nil||!center.VisualHidden||!center.WithinViewEnvelope||!center.GeometrySolid{t.Fatal(center,e)}
 side,e:=Evaluate(m,0,.4,1)
 if e!=nil||side.VisualHidden||side.WithinViewEnvelope||side.AppearanceError<.1{t.Fatal("multi-camera falsifier lost",side,e)}
 if side.ShadowHidden||side.ThermalHidden||side.RadarHidden{t.Fatal("camouflage removed other signatures")}
}
func Test72FrameCostedCamoAndViewSweep(t *testing.T){
 m:=screen();energy:=7.2;active,failures,outOfView:=0,0,0
 for frame:=0;frame<72;frame++{
  viewer:=-.3+.6*float64(frame)/71
  // Active screen is source-calibrated to the head-on camera, not all viewers.
  r,e:=Evaluate(m,0,viewer,energy)
  if e!=nil{failures++;continue}
  active++;energy-=r.EnergySpentJ
  if !r.WithinViewEnvelope{outOfView++}
  if r.PhysicsException||!r.GeometrySolid{t.Fatal("physical camouflage misclassified")}
 }
 if active!=36||failures!=36||outOfView<25||math.Abs(energy)>1e-8{t.Fatalf("DOE census active=%d blocked=%d out-of-view=%d residualEnergy=%g",active,failures,outOfView,energy)}
 t.Logf("PASS_NARROW 72 source-original view/power controls, active=%d blocked=%d outOfView=%d",active,failures,outOfView)
}
func TestOpticalCloakIsNotUniversalSensorCloak(t *testing.T){
 m:=screen()
 m.AffectThermal=true
 if _,e:=Evaluate(m,0,0,2);e==nil{t.Fatal("single-band camouflage hid IR")}
 m=Material{Mode:"universal_fiction",Reality:"bounded_proxy"}
 if _,e:=Evaluate(m,0,0,0);e==nil{t.Fatal("physical universal cloak admitted")}
 m.Reality="fictional"
 if _,e:=Evaluate(m,0,0,0);e==nil{t.Fatal("unexplained science fiction admitted")}
 m.ExceptionID="original-fictional-world-override-1"
 m.AffectThermal=true;m.AffectRadar=true;m.AffectShadows=true
 for _,observer:=range []float64{-.9,0,.9}{
  r,e:=Evaluate(m,0,observer,0)
  if e!=nil||!r.PhysicsException||!r.VisualHidden||!r.ShadowHidden||!r.ThermalHidden||!r.RadarHidden||!r.GeometrySolid{t.Fatal("fiction semantics",r,e)}
 }
}
func TestMalformedAndNoPowerFailClosed(t *testing.T){
 m:=screen()
 if _,e:=Evaluate(m,0,0,0);e==nil{t.Fatal("unpowered active camouflage passed")}
 if _,e:=Evaluate(m,0,math.NaN(),1);e==nil{t.Fatal("NaN view accepted")}
 if _,e:=Evaluate(m,0,2,1);e==nil{t.Fatal("invalid camera range accepted")}
 m.EnergyPerFrameJ=-1
 if _,e:=Evaluate(m,0,0,1);e==nil{t.Fatal("negative power admitted")}
}
