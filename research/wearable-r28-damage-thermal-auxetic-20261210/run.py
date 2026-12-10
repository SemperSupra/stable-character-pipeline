"""R28 original normalized analytic controls; not calibrated or native simulation."""
from fractions import Fraction as F
from itertools import product
import json, sys


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def reject(fn):
    try:
        fn()
    except ValueError:
        return
    raise RuntimeError('invalid input accepted')


def cohesive(a,b,p,path):
    need(0<a<b and p>0 and all(x>=0 for x in path),'invalid opening law')
    def traction(x):
        return p*x/a if x<=a else p*max(F(0),b-x)/(b-a)
    def area(x,y):
        cuts=[x]+[z for z in (a,b) if x<z<y]+[y]
        return sum((v-u)*(traction(u)+traction(v))/2 for u,v in zip(cuts,cuts[1:]))
    # Closed-form envelope primitive, independent of trapezoidal segmentation.
    def primitive(x):
        if x<=a: return p*x*x/(2*a)
        z=min(x,b)-a
        return p*a/2+p*z-p*z*z/(2*(b-a))
    m=x=work=diss=F(0); mismatch=0
    for y in path:
        k=traction(m)/m if m else p/a
        z=min(y,m)
        inc=k*(z*z-x*x)/2
        if y>m:
            need(area(m,y)==primitive(y)-primitive(m),'envelope area')
            inc+=area(m,y)
        work+=inc; m=max(m,y); x=y
        stiffness=traction(m)/m if m else p/a
        stored=stiffness*x*x/2
        expected=primitive(m)-traction(m)*m/2
        need(work-stored==expected>=diss,'damage energy')
        diss=expected
        mismatch+=stiffness*x!=traction(x)
    return work,diss,mismatch


def temp(h,c,l):
    return h/c if h<0 else max(F(0),h-l)/c


def implicit(h,c,l,g,dt,ambient):
    need(c>0 and l>0 and g>0 and dt>0,'invalid thermal coefficients')
    r=g*dt; q=h+r*ambient
    # Solve h_next+r*T(h_next)=q in its three monotone branches.
    out=q/(1+r/c) if q<0 else q if q<=l else (q+r*l/c)/(1+r/c)
    t0,t1=temp(h,c,l),temp(out,c,l)
    need(out-h==r*(ambient-t1),'energy residual')
    need(min(t0,ambient)<=t1<=max(t0,ambient),'implicit overshoot')
    # Independent monotone residual signs around candidate certify unique root.
    for dx in (F(-1,32),F(1,32)):
        v=out+dx
        need((v-h-r*(ambient-temp(v,c,l)))*dx>0,'root bracket')
    return out


def act(lo,hi,capacity,cost,delivered,stimuli):
    need(lo<hi and capacity>=0 and 0<=delivered<=cost and cost>0,'invalid actuator')
    state=False; energy=capacity; work=loss=F(0); blocked=transitions=memory=0
    for x in stimuli:
        target=True if x>=hi else False if x<=lo else state
        if target!=state:
            if energy>=cost:
                energy-=cost; work+=delivered; loss+=cost-delivered
                state=target; transitions+=1
            else: blocked+=1
        need(0<=energy<=capacity and energy+work+loss==capacity,'energy accounting')
        memory+=state!=(x>=hi)
    return transitions,blocked,memory,energy


def geom(t,h,l):
    need(abs(t)<1 and h>l>0,'invalid hinge geometry')
    s=2*t/(1+t*t); c=(1-t*t)/(1+t*t)
    need(s*s+c*c==1,'hinge length')
    return 2*l*c,2*(h+l*s)


def run(lane):
    n=diff=extra=0
    if lane=='A':
        for a,b,p in product(map(F,[1,2]),map(F,[3,5]),map(F,[1,2,4])):
            # Unload/reload inside damaged branch; reach complete failure; reopen.
            q=(a+b)/2
            path=[a,q,q/2,q,0,q,b,0,b,0]
            w,d,m=cohesive(a,b,p,path)
            need(w==d==p*b/2,'fracture energy')
            n+=len(path); diff+=m; extra+=1
        reject(lambda:cohesive(F(2),F(1),F(1),[F(1)]))
        reject(lambda:cohesive(F(1),F(2),F(1),[F(-1)]))
    elif lane=='B':
        for c,l,g,dt in product(map(F,[1,2]),map(F,[2,6]),map(F,[1,3]),[F(1,4),F(1),F(4)]):
            h=F(-2); total=F(0); phases=set()
            for ambient in map(F,[3,3,3,3,-3,-3,-3,-3]):
                out=implicit(h,c,l,g,dt,ambient)
                explicit=h+g*dt*(ambient-temp(h,c,l))
                diff+=not(min(temp(h,c,l),ambient)<=temp(explicit,c,l)<=max(temp(h,c,l),ambient))
                total+=g*dt*(ambient-temp(out,c,l)); h=out
                phases.add('solid' if h<0 else 'liquid' if h>l else 'plateau')
                n+=1
            need(h-F(-2)==total,'trajectory energy')
            extra+=len(phases)==3
        reject(lambda:implicit(F(0),F(0),F(1),F(1),F(1),F(1)))
        reject(lambda:implicit(F(0),F(1),F(1),F(1),F(-1),F(1)))
    elif lane=='C':
        for lo,hi,cap,cost in product(map(F,[0,1]),map(F,[3,4]),map(F,[0,2,8]),map(F,[1,2])):
            mid=(lo+hi)/2
            path=[lo,hi,mid,lo,mid,hi,mid,lo,hi,lo]
            t,b,m,e=act(lo,hi,cap,cost,cost/2,path)
            need(t==min(6,int(cap/cost)) and b>=0 and e==cap-t*cost,'transition count')
            n+=len(path); diff+=m; extra+=b
        reject(lambda:act(F(2),F(1),F(1),F(1),F(1),[]))
        reject(lambda:act(F(0),F(1),F(1),F(1),F(2),[]))
    elif lane=='D':
        for h,l,sign,i in product(map(F,[3,4,5]),map(F,[1,2]),[-1,1],range(1,4)):
            a,b=sorted((F(sign*i,8),F(sign*(i+1),8)))
            w0,y0=geom(a,h,l); w1,y1=geom(b,h,l)
            nu=-(w1-w0)*y0/((y1-y0)*w0)
            need(y1>y0 and nu*sign>0,'Poisson sign')
            n+=1; diff+=nu<0
        reject(lambda:geom(F(1),F(3),F(1)))
        reject(lambda:geom(F(1,4),F(1),F(2)))
    else: raise ValueError('unknown lane')
    print(json.dumps(dict(lane=lane,cases=n,contrast=diff,extra=extra,negative_controls=2),sort_keys=True))


if __name__=='__main__':
    run(sys.argv[1])
