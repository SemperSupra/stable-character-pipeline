package materials

import ("errors";"math";"strings";"testing")

// Original orthotropic nonlinear 2D membrane energy with explicit SI inputs.
// Not calibrated to latex, spandex, shapewear, skin, rubber or any particular
// physical material; compression/wrinkling, fabric damage and hysteresis absent.
type Law struct {
 WarpNPerM,WeftNPerM,CouplingNPerM float64
 WarpCubicNPerM,WeftCubicNPerM float64
 ThicknessM,MassKgPerM2 float64
}
type Stress struct{WarpNPerM,WeftNPerM float64}
func finite(v float64)bool{return !math.IsNaN(v)&&!math.IsInf(v,0)}
func (l Law) Validate()error{
 for _,v:=range []float64{l.WarpNPerM,l.WeftNPerM,l.CouplingNPerM,l.WarpCubicNPerM,l.WeftCubicNPerM,l.ThicknessM,l.MassKgPerM2}{if !finite(v){return errors.New("nonfinite material parameter")}}
 if l.WarpNPerM<=0||l.WeftNPerM<=0||l.WarpCubicNPerM<0||l.WeftCubicNPerM<0||l.ThicknessM<=0||l.MassKgPerM2<=0{return errors.New("invalid material domain")}
 if l.CouplingNPerM*l.CouplingNPerM>=l.WarpNPerM*l.WeftNPerM{return errors.New("non-SPD strain energy")}
 return nil
}
func (l Law) Response(warpStrain,weftStrain float64)(Stress,error){
 if e:=l.Validate();e!=nil{return Stress{},e}
 if !finite(warpStrain)||!finite(weftStrain)||warpStrain<0||weftStrain<0||warpStrain>1||weftStrain>1{return Stress{},errors.New("unsupported strain/compression")}
 warp:=l.WarpNPerM*warpStrain+l.CouplingNPerM*weftStrain+l.WarpCubicNPerM*math.Pow(warpStrain,3)
 weft:=l.WeftNPerM*weftStrain+l.CouplingNPerM*warpStrain+l.WeftCubicNPerM*math.Pow(weftStrain,3)
 if !finite(warp)||!finite(weft){return Stress{},errors.New("nonfinite stress")}
 return Stress{warp,weft},nil
}
func (l Law) Energy(warpStrain,weftStrain float64)(float64,error){
 if _,e:=l.Response(warpStrain,weftStrain);e!=nil{return 0,e}
 return .5*l.WarpNPerM*warpStrain*warpStrain+.5*l.WeftNPerM*weftStrain*weftStrain+l.CouplingNPerM*warpStrain*weftStrain+.25*l.WarpCubicNPerM*math.Pow(warpStrain,4)+.25*l.WeftCubicNPerM*math.Pow(weftStrain,4),nil
}
type Specimen struct{WarpStrain,WeftStrain float64;Tension Stress}
// Original linear three-treatment inverse: warp-only, weft-only, crossed.
// Cross-gradient must be reciprocal or the model is rejected.
func FitLinear(a,b,c Specimen,thicknessM,massKgPerM2 float64)(Law,error){
 if a.WarpStrain<=0||a.WeftStrain!=0||b.WarpStrain!=0||b.WeftStrain<=0||c.WarpStrain!=a.WarpStrain||c.WeftStrain!=b.WeftStrain{return Law{},errors.New("rank-deficient design")}
 for _,s:=range []Specimen{a,b,c}{
  for _,v:=range []float64{s.WarpStrain,s.WeftStrain,s.Tension.WarpNPerM,s.Tension.WeftNPerM}{if !finite(v){return Law{},errors.New("nonfinite source specimen")}}
 }
 kw:=a.Tension.WarpNPerM/a.WarpStrain
 kf:=b.Tension.WeftNPerM/b.WeftStrain
 c1:=(c.Tension.WarpNPerM-a.Tension.WarpNPerM)/b.WeftStrain
 c2:=(c.Tension.WeftNPerM-b.Tension.WeftNPerM)/a.WarpStrain
 if math.Abs(c1-c2)>1e-8*math.Max(1,math.Max(math.Abs(c1),math.Abs(c2))){return Law{},errors.New("cross coupling fails reciprocity")}
 law:=Law{kw,kf,.5*(c1+c2),0,0,thicknessM,massKgPerM2}
 return law,law.Validate()
}
type MaterialRecord struct{Name,SourceSHA,SourceClass,Units,MeasurementMethod string;Law Law}
func (r MaterialRecord) ValidateProductionPreset()error{
 if r.Name==""||r.SourceClass!="measured"||len(r.SourceSHA)!=64||r.Units!="N/m"||r.MeasurementMethod==""{return errors.New("named physical fabric lacks measured, source-pinned provenance")}
 for _,c:=range r.SourceSHA{if (c<'0'||c>'9')&&(c<'a'||c>'f'){return errors.New("bad source sha256")}}
 return r.Law.Validate()
}
func synthetic()Law{return Law{WarpNPerM:180,WeftNPerM:70,CouplingNPerM:25,ThicknessM:.001,MassKgPerM2:.2}}
func TestIndependentLinearInverseAndHeldout(t *testing.T){
 law:=synthetic();a,b:=.13,.19
 wa,_:=law.Response(a,0);wb,_:=law.Response(0,b);cross,_:=law.Response(a,b)
 fitted,e:=FitLinear(Specimen{a,0,wa},Specimen{0,b,wb},Specimen{a,b,cross},law.ThicknessM,law.MassKgPerM2)
 if e!=nil{t.Fatal(e)}
 expected,_:=law.Response(.21,.08);out,_:=fitted.Response(.21,.08)
 if math.Abs(out.WarpNPerM-expected.WarpNPerM)>1e-9||math.Abs(out.WeftNPerM-expected.WeftNPerM)>1e-9{t.Fatal("heldout wrong",out,expected)}
 energy,_:=law.Energy(.21,.08);if energy<=0{t.Fatal("nonpositive energy")}
}
func Test36OriginalAnisotropicDOECases(t *testing.T){
 count:=0
 for _,kw:=range []float64{50,150,300}{
  for _,kf:=range []float64{40,100,250}{
   for _,w:=range []float64{.02,.08,.2,.4}{
    l:=synthetic();l.WarpNPerM=kw;l.WeftNPerM=kf;l.CouplingNPerM=20
    r,e:=l.Response(w,.1);if e!=nil||r.WarpNPerM<=0||r.WeftNPerM<=0{t.Fatal(l,r,e)}
    count++
   }
  }
 }
 if count!=36{t.Fatal("DOE mismatch",count)}
 t.Log("PASS_NARROW 36 original coupled warp/weft membrane responses")
}
func TestNamedFabricRequiresRealMeasuredProvenance(t *testing.T){
 record:=MaterialRecord{Name:"spandex-synthetic-only",SourceClass:"synthetic",SourceSHA:strings.Repeat("a",64),Units:"N/m",MeasurementMethod:"fictional",Law:synthetic()}
 if e:=record.ValidateProductionPreset();e==nil{t.Fatal("fabric name inferred physical properties from synthetic") }
 record.SourceClass="measured";record.SourceSHA="fake"
 if e:=record.ValidateProductionPreset();e==nil{t.Fatal("invalid source admitted")}
 record.SourceSHA=strings.Repeat("b",64)
 if e:=record.ValidateProductionPreset();e!=nil{t.Fatal("valid format rejected, does not verify physical provenance",e)}
 invalid:=synthetic();invalid.CouplingNPerM=math.Sqrt(invalid.WarpNPerM*invalid.WeftNPerM)
 if e:=invalid.Validate();e==nil{t.Fatal("non-positive-definite membrane accepted")}
}
func TestCorruptedCrossDataAndNonlinearHoldout(t *testing.T){
 l:=synthetic();a,b:=.2,.1
 wa,_:=l.Response(a,0);wb,_:=l.Response(0,b);cross,_:=l.Response(a,b);cross.WeftNPerM+=2
 if _,e:=FitLinear(Specimen{a,0,wa},Specimen{0,b,wb},Specimen{a,b,cross},l.ThicknessM,l.MassKgPerM2);e==nil{t.Fatal("nonreciprocal sample admitted")}
 curved:=synthetic();curved.WarpCubicNPerM=500
 wa,_=curved.Response(a,0);wb,_=curved.Response(0,b);cross,_=curved.Response(a,b)
 fit,e:=FitLinear(Specimen{a,0,wa},Specimen{0,b,wb},Specimen{a,b,cross},l.ThicknessM,l.MassKgPerM2)
 if e!=nil{t.Fatal(e)}
 trueHold,_:=curved.Response(.5,.2);linearHold,_:=fit.Response(.5,.2)
 if math.Abs(trueHold.WarpNPerM-linearHold.WarpNPerM)<20{t.Fatal("nonlinear extrapolation not caught",trueHold,linearHold)}
}
