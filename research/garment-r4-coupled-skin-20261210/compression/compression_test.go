package compression

import ("errors";"math";"testing")

// Reduced-order 1D static radial garment/tissue force balance. NOT actual
// biomechanical tissue, full 3D FEM, measured body pressure or safe garment fit.
// Body morphology is immutable; VisibleRadius is a reversible derived state.
type Body struct{CanonicalRadiusM,FixedCoreRadiusM,TissueStiffnessPaPerM float64}
type Garment struct{RestRadiusM,LinearNPerM,CubicNPerM float64}
type Result struct{
 CanonicalRadiusM,VisibleRadiusM,RadialDisplacementM float64
 EngineeringStrain,LineTensionNPerM,PressureProxyPa float64
 AxialLengthRatioForVolumeProxy,ForceResidualPa float64
 Slack bool
}
func finite(v float64)bool{return !math.IsNaN(v)&&!math.IsInf(v,0)}
func (b Body) Validate()error{
 for _,v:=range []float64{b.CanonicalRadiusM,b.FixedCoreRadiusM,b.TissueStiffnessPaPerM}{if !finite(v){return errors.New("nonfinite body")}}
 if b.CanonicalRadiusM<=b.FixedCoreRadiusM||b.FixedCoreRadiusM<=0||b.TissueStiffnessPaPerM<=0{return errors.New("invalid morphology/tissue")}
 return nil
}
func (g Garment) Validate()error{
 for _,v:=range []float64{g.RestRadiusM,g.LinearNPerM,g.CubicNPerM}{if !finite(v){return errors.New("nonfinite garment")}}
 if g.RestRadiusM<=0||g.LinearNPerM<=0||g.CubicNPerM<0{return errors.New("invalid textile law")}
 return nil
}
func (g Garment) tension(r float64)float64{
 e:=r/g.RestRadiusM-1
 if e<=0{return 0}
 return g.LinearNPerM*e+g.CubicNPerM*e*e*e
}
func (b Body) Solve(g Garment)(Result,error){
 if e:=b.Validate();e!=nil{return Result{},e}
 if e:=g.Validate();e!=nil{return Result{},e}
 out:=Result{CanonicalRadiusM:b.CanonicalRadiusM}
 if g.RestRadiusM>=b.CanonicalRadiusM{
  out.VisibleRadiusM=b.CanonicalRadiusM;out.AxialLengthRatioForVolumeProxy=1;out.Slack=true
  return out,nil
 }
 low:=math.Max(g.RestRadiusM,b.FixedCoreRadiusM);high:=b.CanonicalRadiusM
 residual:=func(r float64)float64{return b.TissueStiffnessPaPerM*(b.CanonicalRadiusM-r)-g.tension(r)/r}
 if residual(low)<0{return Result{},errors.New("impossible compression through rigid core")}
 for i:=0;i<100;i++{
  mid:=.5*(low+high)
  if residual(mid)>0{low=mid}else{high=mid}
 }
 r:=.5*(low+high)
 if !(r>b.FixedCoreRadiusM){return Result{},errors.New("tissue collapsed into skeleton")}
 p:=g.tension(r)/r
 out.VisibleRadiusM=r;out.RadialDisplacementM=b.CanonicalRadiusM-r
 out.EngineeringStrain=math.Max(0,r/g.RestRadiusM-1)
 out.LineTensionNPerM=g.tension(r);out.PressureProxyPa=p
 out.ForceResidualPa=math.Abs(p-b.TissueStiffnessPaPerM*(b.CanonicalRadiusM-r))
 out.AxialLengthRatioForVolumeProxy=(b.CanonicalRadiusM*b.CanonicalRadiusM-b.FixedCoreRadiusM*b.FixedCoreRadiusM)/(r*r-b.FixedCoreRadiusM*b.FixedCoreRadiusM)
 for _,v:=range []float64{r,p,out.LineTensionNPerM,out.ForceResidualPa,out.AxialLengthRatioForVolumeProxy}{if !finite(v){return Result{},errors.New("nonfinite equilibrium")}}
 if out.ForceResidualPa>1e-7*math.Max(1,p){return Result{},errors.New("failed traction equilibrium")}
 return out,nil
}
func body(stiffness float64)Body{return Body{CanonicalRadiusM:.155,FixedCoreRadiusM:.08,TissueStiffnessPaPerM:stiffness}}
func garment(rest float64)Garment{return Garment{RestRadiusM:rest,LinearNPerM:120,CubicNPerM:30}}
func TestSoftVsRigidAndReversibleRemoval(t *testing.T){
 b:=body(12000);soft,e:=b.Solve(garment(.14));if e!=nil{t.Fatal(e)}
 rigid,e:=body(600000).Solve(garment(.14));if e!=nil{t.Fatal(e)}
 if soft.VisibleRadiusM>=rigid.VisibleRadiusM||soft.RadialDisplacementM<=rigid.RadialDisplacementM||soft.PressureProxyPa>=rigid.PressureProxyPa{t.Fatal("two-way response lost",soft,rigid)}
 if soft.VisibleRadiusM<=b.FixedCoreRadiusM||soft.CanonicalRadiusM!=b.CanonicalRadiusM||soft.AxialLengthRatioForVolumeProxy<=1{t.Fatal("volume/core",soft)}
 removed,e:=b.Solve(garment(.18))
 if e!=nil||!removed.Slack||removed.VisibleRadiusM!=b.CanonicalRadiusM||removed.PressureProxyPa!=0||removed.RadialDisplacementM!=0{t.Fatal("temporary reshaping contaminated canonical body",removed,e)}
}
func TestIndependentLinearClosedFormForceBalance(t *testing.T){
 b:=body(22000);g:=garment(.13);g.CubicNPerM=0
 got,e:=b.Solve(g);if e!=nil{t.Fatal(e)}
 stiffness:=b.TissueStiffnessPaPerM
 z:=stiffness*b.CanonicalRadiusM-g.LinearNPerM/g.RestRadiusM
 expected:=(z+math.Sqrt(z*z+4*stiffness*g.LinearNPerM))/(2*stiffness)
 if math.Abs(got.VisibleRadiusM-expected)>1e-12||got.ForceResidualPa>1e-8{t.Fatal("independent quadratic root mismatch",got,expected)}
}
func TestOriginalCrossed96SoftTissueDOE(t *testing.T){
 checked,loose,volumeWarning:=0,0,0
 for _,radius:=range []float64{.12,.14,.16,.18}{
  for _,ratio:=range []float64{.75,.85,.95,1.05}{
   for _,tissue:=range []float64{5000,20000,100000}{
    for _,k1:=range []float64{40,160}{
     b:=Body{CanonicalRadiusM:radius,FixedCoreRadiusM:.06,TissueStiffnessPaPerM:tissue}
     g:=Garment{RestRadiusM:radius*ratio,LinearNPerM:k1,CubicNPerM:80}
     out,e:=b.Solve(g);if e!=nil{t.Fatal(radius,ratio,tissue,k1,e)}
     if out.CanonicalRadiusM!=radius||out.VisibleRadiusM>radius||out.VisibleRadiusM<=b.FixedCoreRadiusM||out.ForceResidualPa>1e-7{t.Fatal("invalid coupled solution",out)}
     checked++;if out.Slack{loose++}
     if out.AxialLengthRatioForVolumeProxy>1.3{volumeWarning++}
    }
   }
  }
 }
 if checked!=96||loose!=24||volumeWarning==0{t.Fatalf("DOE census cells=%d slack=%d axial-warning=%d",checked,loose,volumeWarning)}
 t.Logf("PASS_NARROW 96 original coupled tissue/ease/stiffness cells, slack=%d, synthetic volume-warning=%d",loose,volumeWarning)
}
func Test72FrameCharacterIdentityNeverOverwritten(t *testing.T){
 changed:=0;g:=garment(.13)
 for frame:=0;frame<72;frame++{
  canon:=.15+.01*math.Sin(2*math.Pi*float64(frame)/72)
  b:=Body{CanonicalRadiusM:canon,FixedCoreRadiusM:.07,TissueStiffnessPaPerM:12000}
  out,e:=b.Solve(g);if e!=nil||out.CanonicalRadiusM!=canon{t.Fatal("canonical morphology mutated",frame,e)}
  if out.VisibleRadiusM<canon{changed++}
  free,e:=b.Solve(garment(.18));if e!=nil||free.VisibleRadiusM!=canon{t.Fatal("removed garment failed restoration",frame,e)}
 }
 if changed!=72{t.Fatal("visible compression missed",changed)}
}
func TestImpossibleCoreAndNonfiniteFailClosed(t *testing.T){
 b:=body(12000);g:=garment(.14)
 mutations:=[]Body{}
 x:=b;x.CanonicalRadiusM=math.NaN();mutations=append(mutations,x)
 x=b;x.FixedCoreRadiusM=x.CanonicalRadiusM;mutations=append(mutations,x)
 x=b;x.TissueStiffnessPaPerM=0;mutations=append(mutations,x)
 for i,c:=range mutations{if _,e:=c.Solve(g);e==nil{t.Fatalf("bad body %d accepted",i)}}
 h:=g;h.CubicNPerM=-1;if _,e:=b.Solve(h);e==nil{t.Fatal("negative cubic stiffness accepted")}
 h=g;h.RestRadiusM=.01;h.LinearNPerM=100000
 if _,e:=b.Solve(h);e==nil{t.Fatal("garment compressed through fixed bone core")}
}
