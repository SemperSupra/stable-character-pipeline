package closures

import ("math"; "testing")

// Linear point-load static balance: an original analytic load-path surrogate.
// Models neither zipper/teeth, bending cloth nor anisotropic fracture.
// Negative peel reaction means unilateral separation would occur and requires
// a different active-set solution; this model fails closed rather than clamps.
type Load struct{
 N int
 SpanM,ShearForceN,PeelForceN,PeelMomentNm float64
 PeelRatingPerPointN,ShearRatingPerPointN float64
}
type Result struct{
 MaxPeelN,MaxShearN float64
 ForceResidualN,MomentResidualNm float64
 Unilateral,CapacityOK bool
}
func finite(v float64)bool{return !math.IsNaN(v)&&!math.IsInf(v,0)}
func Balance(l Load)(Result,bool){
 vals:=[]float64{l.SpanM,l.ShearForceN,l.PeelForceN,l.PeelMomentNm,l.PeelRatingPerPointN,l.ShearRatingPerPointN}
 for _,v:=range vals{if !finite(v){return Result{},false}}
 if l.N<1||l.N>100||l.SpanM<=0||l.PeelForceN<0||l.PeelRatingPerPointN<=0||l.ShearRatingPerPointN<=0{return Result{},false}
 if l.N==1&&math.Abs(l.PeelMomentNm)>1e-12{return Result{},false}
 sumX2:=0.0;xs:=make([]float64,l.N)
 for i:=0;i<l.N;i++{
  if l.N>1{xs[i]=(float64(i)/float64(l.N-1)-.5)*l.SpanM}
  sumX2+=xs[i]*xs[i]
 }
 out:=Result{Unilateral:true,CapacityOK:true}
 sumForce,sumMoment:=0.0,0.0
 for _,x:=range xs{
  peel:=l.PeelForceN/float64(l.N)
  if sumX2>0{peel+=l.PeelMomentNm*x/sumX2}
  shear:=math.Abs(l.ShearForceN)/float64(l.N)
  sumForce+=peel;sumMoment+=x*peel
  out.MaxPeelN=math.Max(out.MaxPeelN,peel)
  out.MaxShearN=math.Max(out.MaxShearN,shear)
  if peel<0{out.Unilateral=false}
  if peel>l.PeelRatingPerPointN||shear>l.ShearRatingPerPointN||peel<0{out.CapacityOK=false}
 }
 out.ForceResidualN=math.Abs(sumForce-l.PeelForceN)
 out.MomentResidualNm=math.Abs(sumMoment-l.PeelMomentNm)
 return out,finite(out.ForceResidualN)&&finite(out.MomentResidualNm)
}
func TestConservationAndDiscretePeakAmplification(t *testing.T){
 one:=Load{N:2,SpanM:.1,PeelForceN:16,PeelMomentNm:.3,ShearForceN:8,PeelRatingPerPointN:20,ShearRatingPerPointN:10}
 two:=one;two.N=8
 a,ok:=Balance(one);if !ok{t.Fatal("two points")}
 b,ok:=Balance(two);if !ok{t.Fatal("eight points")}
 if !a.Unilateral||!b.Unilateral||a.MaxPeelN<=b.MaxPeelN||a.MaxShearN<=b.MaxShearN{t.Fatal(a,b)}
 for _,r:=range []Result{a,b}{if r.ForceResidualN>1e-10||r.MomentResidualNm>1e-10{t.Fatal("moment residual",r)}}
}
func TestIndependentShearPeelMomentDOE(t *testing.T){
 nValid,nUnilateral,nOverload:=0,0,0
 for _,n:=range []int{1,2,4,8}{
  for _,peel:=range []float64{0,8,16}{
   for _,moment:=range []float64{0,.05,.2}{
    for _,shear:=range []float64{0,12}{
     l:=Load{N:n,SpanM:.1,PeelForceN:peel,PeelMomentNm:moment,ShearForceN:shear,PeelRatingPerPointN:6,ShearRatingPerPointN:3}
     r,ok:=Balance(l)
     if n==1&&moment!=0{if ok{t.Fatal("one point supports nonzero moment")};continue}
     if !ok||r.ForceResidualN>1e-10||r.MomentResidualNm>1e-10{t.Fatal(l,r,ok)}
     nValid++;if !r.Unilateral{nUnilateral++};if !r.CapacityOK{nOverload++}
    }
   }
  }
 }
 if nValid!=60||nUnilateral==0||nOverload==0{t.Fatalf("coverage=%d negativeReaction=%d exceeded=%d",nValid,nUnilateral,nOverload)}
 t.Logf("PASS_NARROW 60 static point-closure cells, nonphysical negative-reaction=%d, capacity failures=%d",nUnilateral,nOverload)
}
func TestHostileTopologyAndForceInputs(t *testing.T){
 base:=Load{N:4,SpanM:.1,PeelForceN:12,PeelMomentNm:.1,ShearForceN:5,PeelRatingPerPointN:10,ShearRatingPerPointN:10}
 if _,ok:=Balance(base);!ok{t.Fatal("baseline")}
 mutants:=[]Load{}
 x:=base;x.N=0;mutants=append(mutants,x)
 x=base;x.SpanM=0;mutants=append(mutants,x)
 x=base;x.PeelForceN=-1;mutants=append(mutants,x)
 x=base;x.PeelMomentNm=math.NaN();mutants=append(mutants,x)
 x=base;x.ShearRatingPerPointN=math.Inf(1);mutants=append(mutants,x)
 for i,m:=range mutants{if _,ok:=Balance(m);ok{t.Fatalf("invalid %d accepted",i)}}
}
