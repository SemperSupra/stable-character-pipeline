#!/usr/bin/env python3
"""Independent, standard-library high-precision contact-event audit.

Reads only original public synthetic fixtures from impact_clock.py.  Reports
float/Decimal/event-reference disagreements rather than accepting a global
contact velocity tolerance.  No physical cloth/contact/solver adoption claim.
"""
from decimal import Decimal as D, localcontext, getcontext
import json
import math

import impact_clock as target

# This research program intentionally relies on its adversarial assertions.
# Fail closed when Python is invoked with -O/PYTHONOPTIMIZE.
if not __debug__:
    raise RuntimeError("HARD_RED: optimized Python disables audit assertions")

EQ = D('0.06')
PREC = 65
STEPS = 126


def trig(x):
    """Independent Decimal Taylor sine/cosine; only |w*dt| <= .4 is admitted."""
    if abs(x) > D('.5'):
        raise ValueError('unbounded phase for Taylor oracle')
    x2 = x * x
    ss = term_s = x
    cc = term_c = D(1)
    for k in range(1, 61):
        term_s = -term_s*x2 / D((2*k)*(2*k+1))
        term_c = -term_c*x2 / D((2*k-1)*(2*k))
        ss += term_s
        cc += term_c
        if max(abs(term_s), abs(term_c)) < D(10) ** (-getcontext().prec-12):
            break
    return ss, cc


def exact(q, v, w, t):
    s, c = trig(w*t)
    return EQ+(q-EQ)*c+(v/w)*s, v*c-w*(q-EQ)*s


def midpoint(q, v, w, t):
    z = w*t/D(2)
    d = 1+z*z
    return EQ+((q-EQ)*(1-z*z)+t*v)/d, ((1-z*z)*v-t*w*w*(q-EQ))/d


def bisect(f, lo, hi, rising):
    """Require signed bracket. No tolerance-based event insertion."""
    a,b = f(lo),f(hi)
    assert (a<=0<=b if rising else a>=0>=b), (a,b)
    for _ in range(STEPS):
        t=(lo+hi)/2
        y=f(t)
        if (y<0)==rising:
            lo=t
        else:
            hi=t
    return (lo+hi)/2


def exact_hit(q, v, w, h):
    """Find first *descending* crossing, checking an interior minimum.

    Entire substep < .5 rad, so there is at most one velocity extremum.
    An exact tangent (q_min == 0) is not an impulsive crossing.
    """
    qh, vh=exact(q,v,w,h)
    if v<0:
        right = bisect(lambda t: exact(q,v,w,t)[1], D(0), h, True) if vh>=0 else h
        if exact(q,v,w,right)[0] < 0:
            return bisect(lambda t: exact(q,v,w,t)[0], D(0), right, False)
        return None
    if vh<0:
        start = bisect(lambda t: exact(q,v,w,t)[1], D(0), h, False)
        if qh<0:
            return bisect(lambda t: exact(q,v,w,t)[0], start, h, False)
    return None


def midpoint_hit(q,v,w,h):
    A=(D(2)*EQ-q)*w*w/D(4);B=v;C=q
    if A==0:
        roots=[-C/B] if B else []
    else:
        disc=B*B-D(4)*A*C
        if disc<=0:
            return None
        root=disc.sqrt()
        # Independent simple quadratic formula in high precision; deliberately
        # does not copy target's cancellation-avoiding implementation.
        roots=[(-B-root)/(D(2)*A),(-B+root)/(D(2)*A)]
    descend=[t for t in roots if 0<t<=h and B+D(2)*A*t<0]
    return min(descend) if descend else None


def simulate(q0,v0,w0,e0,hz,method):
    q,v,w,e=map(D.from_float,(q0,v0,w0,e0))
    dt=D(1)/D(hz)
    advance,hit=(exact,exact_hit) if method=='exact' else (midpoint,midpoint_hit)
    events=[]
    # Deliberately include exact zero initial velocities, no arbitrary impact
    # velocity cutoff and no time epsilon that would conceal a solver event.
    for step in range(round(target.T*hz)):
        # An e=0 first contact resets (q,v)=(0,0). Thereafter the exact
        # trajectory is EQ*(1-cos(w*t)) >= 0, so no second true impact.
        # Stop at this *analytic certificate*, not a velocity threshold.
        if method=='exact' and e==0 and events:
            break
        rem=dt; elapsed=D(0)
        for _ in range(12):
            if rem<=D('1e-56'): break
            t=hit(q,v,w,rem)
            if t is None:
                q,v=advance(q,v,w,rem)
                break
            contact,pre=advance(q,v,w,t)
            assert abs(contact)<D('1e-35'), ('contact root',contact)
            assert pre<0, ('non-descending impact',pre)
            events.append(dict(step=step,t=float(D(step)*dt+elapsed+t),pre=float(pre)))
            q=D(0);v=-e*pre
            elapsed+=t;rem-=t
        else:
            raise AssertionError('unbounded contacts in step')
        assert q>=-D('1e-35'),('negative position',q)
    return events


def adversaries():
    """Three synthetic solver-root controls, including deliberate ambiguity."""
    w=D(24);h=D(1)/D(240)
    # q(s) numerator = q + v*s + a*s^2. Choose a=0.5*w^2*(EQ-q/2).
    q=D('.0001')
    A=(D(2)*EQ-q)*w*w/D(4)
    t0=D(1)/D(800)
    # Degenerate tangent in exact Decimal arithmetic: discriminant=0.
    # Use q=A*t0^2 so the numerator is A*(s-t0)^2 and v=-2*A*t0.
    q=(D(2)*EQ*w*w*t0*t0/D(4))/(1+w*w*t0*t0/D(4))
    A=(D(2)*EQ-q)*w*w/D(4)
    v=-D(2)*A*t0
    assert v*v-D(4)*A*q==0
    assert midpoint_hit(q,v,w,h) is None
    assert midpoint_hit(q,v-D('1e-20'),w,h) is not None
    assert midpoint_hit(q,v+D('1e-20'),w,h) is None
    assert midpoint_hit(D('.1'),D('-.3'),w,h) is None
    assert midpoint_hit(D('.001'),D('-1'),w,h) is not None
    # High-precision cosine/sine check against independent platform math.
    for phase in ('0','.01','.1','.4'):
        x=D(phase);s,c=trig(x)
        assert abs(float(s)-math.sin(float(x)))<2e-15
        assert abs(float(c)-math.cos(float(x)))<2e-15
    return dict(tangent_no_impulse=True,transverse_impact=True,near_tangent_one_sided=True,
                trigonometric_cross_check=True)


def main():
    with localcontext() as c:
        c.prec=PREC
        checks=adversaries()
        cases=[]
        for case in ('impact','grazing'):
            q,v=target.fixture(24.,case)
            for m in (.5,2.):
                f=target.simulate(q,v,24.,m,0.,240,'event_midpoint')['events']
                analytic=target.simulate(q,v,24.,m,0.,240,'reference')['events']
                hi_mid=simulate(q,v,24.,0.,240,'midpoint')
                hi_exact=simulate(q,v,24.,0.,240,'exact')
                assert len(analytic)==len(hi_exact)==1,('analytic oracle disagree',case,m,len(analytic),len(hi_exact))
                cases.append(dict(fixture=case,mass=m,frequency_hz=240,restitution=0,
                                  double_midpoint_events=len(f),decimal_midpoint_events=len(hi_mid),
                                  double_analytic_events=len(analytic),decimal_exact_events=len(hi_exact),
                                  double_extra=len(f)-len(analytic),
                                  decimal_extra=len(hi_mid)-len(hi_exact),
                                  float_near_micro_impacts=[x['pre'] for x in f if abs(x['pre'])<1e-5],
                                  decimal_near_micro_impacts=[x['pre'] for x in hi_mid if abs(x['pre'])<1e-5]))
        assert len(cases)==4 and all(c['double_extra']>0 for c in cases),cases
        assert all(c['double_midpoint_events']>c['decimal_exact_events'] for c in cases),cases
        assert all(c['decimal_exact_events']==c['double_analytic_events'] for c in cases),cases
        precision_sweep=[]
        for digits in (40,65,90):
            with localcontext() as c2:
                c2.prec=digits
                for fixture_name in ('impact','grazing'):
                    q,v=target.fixture(24.,fixture_name)
                    ev=simulate(q,v,24.,0.,240,'midpoint')
                    # No post-contact impulse can be justified analytically for
                    # zero restitution: q(t)=EQ*(1-cos(wt))>=0 thereafter.
                    extra=[abs(x['pre']) for x in ev[1:]]
                    precision_sweep.append(dict(decimal_digits=digits,fixture=fixture_name,
                                                raw_events=len(ev),extra_events=len(extra),
                                                max_spurious_approach_mps=max(extra,default=0)))
        for fixture_name in ('impact','grazing'):
            vals=[x['max_spurious_approach_mps'] for x in precision_sweep if x['fixture']==fixture_name]
            assert vals[0]>vals[1]>=vals[2],(fixture_name,vals)
            if vals[1] and vals[2]:
                assert vals[1]>1e6*vals[2]
        print('GRAZING_AUDIT_BEGIN')
        print(json.dumps(dict(scope='isolated original synthetic oscillator, high precision independent reference',precision_digits=PREC,
                              controls=checks,cases=cases,precision_sweep=precision_sweep,disposition='HARD_RED: extra post-restitution impacts violate exact rest-orbit nonnegative-height invariant; decimal precision DOE identifies numerical recontact; no tolerance or solver promotion',
                              physical_contact_accepted=False),sort_keys=True,allow_nan=False))
        print('GRAZING_AUDIT_END')


def certified_reset_orbit(q0,v0,w,m,e,hz):
    """Narrow candidate for the original autonomous linear oscillator only.
    After an actual zero-restitution impact, the rest orbit has nonnegative
    q=2*EQ*sin(phase/2)^2 for all phase; midpoint advances by Cayley phase.
    No epsilon-based event filtering. Nonzero restitution is not certified.
    The original first-crossing finder is deliberately retained.
    """
    if e!=0:
        return target.simulate(q0,v0,w,m,e,hz,'event_midpoint')
    q,v=q0,v0
    dt=1/hz
    samples=[];events=[];phase=None;loss=0.;balance=0.;minimum=q;root_res=0.
    E0=target.energy(q,v,w,m)
    for n in range(round(target.T*hz)):
        rem=dt
        if phase is None:
            t=target.midpoint_hit(q,v,w,rem)
            if t is None:
                q,v=target.midpoint(q,v,w,rem)
                rem=0.
            else:
                t=min(t,rem)
                contact,pre=target.midpoint(q,v,w,t)
                root_res=max(root_res,abs(contact))
                if not(abs(contact)<1e-10 and pre<0):raise RuntimeError('invalid first crossing')
                events.append(dict(t=n*dt+t,pre=pre,post=0.,impulse=-m*pre))
                loss=.5*m*pre*pre
                phase=0.;rem-=t;q=v=0.
        if phase is not None:
            phase=math.remainder(phase+2*math.atan(w*rem/2),2*math.pi)
            q=2*target.EQ*math.sin(phase/2)**2
            v=target.EQ*w*math.sin(phase)
        minimum=min(minimum,q)
        if not(q>=-1e-10 and math.isfinite(q) and math.isfinite(v)):raise RuntimeError('infeasible state')
        balance=max(balance,abs(target.energy(q,v,w,m)+loss-E0))
        if (n+1)%(hz//30)==0:samples.append((q,v))
    return dict(samples=samples,events=events,balance=balance,root_residual=root_res,min_position=minimum,impact_loss=loss)

def orbit_controls():
    # Independently advance exact rational Cayley factors in Decimal without
    # angle accumulation; compare phase representation for a split first step.
    rows=[]
    for w in (8.,24.,36.):
        for hz in (90,240,720,1440):
            with localcontext() as ctx:
                ctx.prec=65
                c,s=D(1),D(0);phase=0.;maxq=maxv=0.
                for n in range(1,541):
                    h=(D(1)/D(hz))*(D(3)/D(7) if n==1 else D(1))
                    z=D.from_float(w)*h/2
                    ca,sa=(1-z*z)/(1+z*z),2*z/(1+z*z)
                    c,s=c*ca-s*sa,s*ca+c*sa
                    phase=math.remainder(phase+2*math.atan(w*float(h)/2),2*math.pi)
                    q=2*target.EQ*math.sin(phase/2)**2
                    v=target.EQ*w*math.sin(phase)
                    maxq=max(maxq,abs(q-float(EQ*(1-c))))
                    maxv=max(maxv,abs(v-float(EQ*D.from_float(w)*s)))
                    assert q>=0
                assert maxq<1e-12 and maxv<1e-11
                rows.append(dict(w=w,hz=hz,max_q_error=maxq,max_v_error=maxv))
    return rows

def orbit_doe():
    controls=orbit_controls()
    rows=[]
    for w,clocks in ((8.,target.CLOCKS),(24.,target.CLOCKS),(12.,(90,360,720)),(36.,(90,360,720))):
        for mass in (.5,2.):
            for e in (0.,.35,1.):
                for name in ('impact','grazing','free'):
                    q,v=target.fixture(w,name)
                    ref=target.simulate(q,v,w,mass,e,960,'reference')
                    for hz in clocks:
                        old=target.simulate(q,v,w,mass,e,hz,'event_midpoint')
                        new=certified_reset_orbit(q,v,w,mass,e,hz)
                        if e!=0 or name=='free':
                            assert new==old,('unqualified state changed',w,e,name,hz)
                        else:
                            assert new['events']==old['events'][:1]
                            assert len(new['events'])==len(ref['events'])==1
                            assert new['min_position']>=0
                        assert new['balance']<1e-8
                        rows.append(dict(w=w,mass=mass,e=e,fixture=name,hz=hz,old_count=len(old['events']),
                            candidate_count=len(new['events']),reference_count=len(ref['events']),
                            candidate_balance=new['balance'],old_error=target.error(old,ref),candidate_error=target.error(new,ref),
                            candidate_first_event=new['events'][0] if new['events'] else None))
    # A true nonzero restitution orbit is outside the certificate even if
    # its velocity is tiny. No magnitude cutoff enters certificate selection.
    q,v=target.fixture(24.,'impact')
    tiny=1e-8
    assert certified_reset_orbit(q,v,24.,.5,tiny,240)==target.simulate(q,v,24.,.5,tiny,240,'event_midpoint')
    assert len(rows)==288
    fixed=[r for r in rows if r['old_count']!=r['reference_count'] and r['candidate_count']==r['reference_count']]
    assert len(fixed)>=4
    print('ORBIT_CERTIFICATE_BEGIN')
    print(json.dumps(dict(scope='post-zero-restitution autonomous linear midpoint rest-orbit certificate only; no generic first-crossing or physical acceptance',
        cases=len(rows),fixed_count=len(fixed),candidate_mismatches=sum(r['candidate_count']!=r['reference_count'] for r in rows),
        phase_controls=controls,rows=rows,physical_contact_accepted=False),sort_keys=True,allow_nan=False))
    print('ORBIT_CERTIFICATE_END')

def crossing_certificate(q,v,w,h,eq):
    """Exact rational signs for the midpoint position numerator.
    For constant applied acceleration the equilibrium shifts to eq; this
    branch admits only eq>0. Not a continuous physical trajectory oracle.
    Exact rational input defines the model, not uncertain measured values.
    """
    from fractions import Fraction as F
    if not all(isinstance(z,F) for z in (q,v,w,h,eq)):
        raise ValueError('exact rational input required')
    if q<0 or w<=0 or h<=0 or eq<=0:
        raise ValueError('outside admitted equilibrium/state')
    A=(2*eq-q)*w*w/4
    def p(t):return q+v*t+A*t*t
    def slope(t):return v+2*A*t
    if q==0 and v<0:
        return 'INITIAL_IMPACT',F(0),F(0)
    # Determine the only descending portion of the quadratic on [0,h].
    left,right=F(0),h
    if A>0:
        if v>=0:return 'CLEAR',None,None
        right=min(h,-v/(2*A))
    elif A<0:
        left=max(F(0),-v/(2*A))
        if left>=h:return 'CLEAR',None,None
    elif v>=0:return 'CLEAR',None,None
    if p(right)>0:return 'CLEAR',None,None
    if p(right)==0:
        if slope(right)==0:return 'TANGENT',None,None
        assert slope(right)<0
        return 'IMPACT',right,right
    assert p(left)>0 and p(right)<0
    for _ in range(96):
        mid=(left+right)/2
        y=p(mid)
        if y==0:return 'IMPACT',mid,mid
        if y>0:left=mid
        else:right=mid
    assert p(left)>0>p(right) and slope(right)<=0
    return 'IMPACT',left,right


def crossing_doe():
    from fractions import Fraction as F
    rows=[]
    def record(label,q,v,w,h,eq,want,known=None):
        state,lo,hi=crossing_certificate(q,v,w,h,eq)
        assert state==want,(label,state,want)
        A=(2*eq-q)*w*w/4
        def p(t):return q+v*t+A*t*t
        if lo is not None:
            assert 0<=lo<=hi<=h and p(lo)>=0>=p(hi)
            assert hi-lo<=h/F(2**96)
            if known is not None:assert lo<=known<=hi
        # The independent oracle uses the quadratic discriminant and both
        # algebraic roots in Decimal, rather than a monotonic interval search.
        with localcontext() as ctx:
            ctx.prec=100
            d=lambda x:D(x.numerator)/D(x.denominator)
            a,b,c=d(A),d(v),d(q)
            disc=v*v-4*A*q
            roots=[]
            if A==0 and v:roots=[-c/b]
            elif A and disc>0:
                sqrt=d(disc).sqrt()
                roots=[(-b-sqrt)/(2*a),(-b+sqrt)/(2*a)]
            if state=='INITIAL_IMPACT':assert q==0 and v<0
            elif state=='IMPACT':
                valid=[r for r in roots if b+2*a*r<0 and r>=0 and r<=d(h)+D('1e-95')]
                assert valid,(label,roots)
                r=min(valid)
                assert d(lo)-D('1e-90')<=r<=d(hi)+D('1e-90'),(label,r,lo,hi)
            elif state=='TANGENT':assert disc==0
        # Only the unforced reference equilibrium is comparable to old code.
        legacy=None
        if eq==F(3,50):
            old=target.midpoint_hit(float(q),float(v),float(w),float(h))
            legacy=old
        rows.append(dict(label=label,q=str(q),v=str(v),w=str(w),h=str(h),equilibrium=str(eq),
            classification=state,lo=str(lo) if lo is not None else None,hi=str(hi) if hi is not None else None,
            bracket_width_s=float(hi-lo) if lo is not None else None,legacy_event_s=legacy,
            legacy_compared=eq==F(3,50)))
    for eq in (F(3,50),F(1,40),F(1,10)):
        for w in (F(8),F(24),F(36)):
            for hz in (90,360,1440):
                h=1/F(hz);t0=h/2
                # Construct exact tangent q=A*t0^2. A nonzero rational
                # perturbation of v distinguishes arbitrarily shallow roots.
                z=w*w*t0*t0/4
                q=2*eq*z/(1+z);A=(2*eq-q)*w*w/4;v=-2*A*t0
                record('tangent',q,v,w,h,eq,'TANGENT')
                for eps in (F(1,10**12),F(1,10**20)):
                    record('shallow_transverse',q,v-eps,w,h,eq,'IMPACT')
                    record('shallow_clear',q,v+eps,w,h,eq,'CLEAR')
                # Exact right endpoint, exact initial boundary and early root.
                for t,label in ((h,'right_endpoint'),(h/F(10**12),'early_transverse')):
                    q=eq*w*w*t*t/4
                    A=(2*eq-q)*w*w/4
                    vel=-q/t-A*t
                    # Choose q above A*t^2 so the root is descending.
                    q=eq*w*w*t*t
                    A=(2*eq-q)*w*w/4;vel=-q/t-A*t
                    record(label,q,vel,w,h,eq,'IMPACT',t)
                record('initial_inward',F(0),-F(1,100),w,h,eq,'INITIAL_IMPACT',F(0))
                record('initial_rest',F(0),F(0),w,h,eq,'CLEAR')
                record('initial_outward',F(0),F(1,100),w,h,eq,'CLEAR')
    # Concave and linear polynomial branches; no early endpoint heuristic.
    record('linear',F(3,25),-F(24),F(24),F(1,100),F(3,50),'IMPACT',F(1,200))
    record('concave',F(1,5),-F(30),F(24),F(1,100),F(3,50),'IMPACT')
    rejected=0
    for bad in ((F(-1),F(0),F(1),F(1),F(1)),(F(0),F(0),F(0),F(1),F(1)),
                (F(0),F(0),F(1),F(0),F(1)),(F(0),F(0),F(1),F(1),F(0)),(0.,F(0),F(1),F(1),F(1))):
        try:crossing_certificate(*bad)
        except ValueError:rejected+=1
    assert rejected==5 and len(rows)==272
    print('CROSSING_CERTIFICATE_BEGIN')
    print(json.dumps(dict(scope='exact-input rational midpoint numerator first-crossing certificate; constant force represented by positive shifted equilibrium; no physical continuous-time or uncertain input claim',
        cases=len(rows),invalid_controls=rejected,rows=rows,physical_contact_accepted=False),sort_keys=True,allow_nan=False))
    print('CROSSING_CERTIFICATE_END')


def interval_crossing(box,h):
    """Sufficient, not necessary, robust event certificate on a rational box."""
    from fractions import Fraction as F
    from itertools import product
    if not isinstance(h,F) or h<=0 or len(box)!=4:
        raise ValueError('invalid clock/box')
    if any(len(r)!=2 or not all(isinstance(z,F) for z in r) or r[0]>r[1] for r in box):
        raise ValueError('invalid interval')
    Q,V,W,E=box
    if Q[0]<0 or W[0]<=0 or E[0]<=0:
        raise ValueError('outside admitted box')
    A=[(2*e-q)*w*w/4 for q,w,e in product(Q,W,E)]
    lower=(Q[0],V[0],min(A));upper=(Q[1],V[1],max(A))
    def minimum(c,t):
        q,v,a=c
        points=[F(0),t]
        if a>0 and 0<-v/(2*a)<t:points.append(-v/(2*a))
        return min(q+v*x+a*x*x for x in points)
    lo_min,hi_min=minimum(lower,h),minimum(upper,h)
    state='UNKNOWN';lo=hi=None
    if Q[1]==0 and V[1]<0:
        state='ALL_INITIAL_IMPACT';lo=hi=F(0)
    elif lo_min>0:
        state='ALL_CLEAR'
    elif Q[0]>0 and hi_min<0:
        # First loss of strict positivity of lower envelope bounds earliest
        # possible event; first negative upper prefix bounds latest event.
        def bracket(c):
            a,b=F(0),h
            for _ in range(80):
                m=(a+b)/2
                if minimum(c,m)>0:a=m
                else:b=m
            return a,b
        lo=bracket(lower)[0];hi=bracket(upper)[1]
        assert lo<=hi and minimum(lower,lo)>0 and minimum(upper,hi)<=0
        state='ALL_TRANSVERSE_IMPACT'
    return state,lo,hi,lo_min,hi_min

def interval_doe():
    from fractions import Fraction as F
    from itertools import product
    rows=[]
    def record(label,box,h):
        state,lo,hi,lm,um=interval_crossing(box,h)
        # Exhaustive endpoint combinations AND midpoint combinations are
        # diagnostic falsifiers; the envelope proof covers the whole box.
        axes=[sorted(set((a,(a+b)/2,b))) for a,b in box]
        outcomes={};checks=0
        for q,v,w,e in product(*axes):
            got,a,b=crossing_certificate(q,v,w,h,e)
            outcomes[got]=outcomes.get(got,0)+1;checks+=1
            if state=='ALL_CLEAR':assert got=='CLEAR'
            if state=='ALL_INITIAL_IMPACT':assert got=='INITIAL_IMPACT'
            if state=='ALL_TRANSVERSE_IMPACT':
                assert got=='IMPACT' and lo<=a<=b<=hi
        rows.append(dict(label=label,box=[[str(x) for x in r] for r in box],h=str(h),classification=state,
            lo=str(lo) if lo is not None else None,hi=str(hi) if hi is not None else None,
            min_lower=str(lm),min_upper=str(um),sampled_outcomes=outcomes,checks=checks))
    for eq,w,hz in product((F(1,40),F(3,50)),(F(8),F(36)),(90,360)):
        h=1/F(hz);t=h/2;z=w*w*t*t/4;q=2*eq*z/(1+z);a=(2*eq-q)*w*w/4;v=-2*a*t
        for eps in (F(1,10**8),F(1,10**14)):
            # Use a fixed position and width-scaled speed uncertainty.
            for label,center in (('clear',v+4*eps),('impact',v-4*eps),('ambiguous',v)):
                record(label,[(q,q),(center-eps,center+eps),(w,w),(eq,eq)],h)
            # Cross all four uncertain parameters near the tangent.
            d=eps/100
            record('crossed_uncertainty',[(q*(1-d),q*(1+d)),(v-eps,v+eps),(w*(1-d),w*(1+d)),(eq*(1-d),eq*(1+d))],h)
        record('initial_inward',[(F(0),F(0)),(-F(1,10),-F(1,100)),(w,w),(eq,eq)],h)
        record('initial_mixed',[(F(0),F(0)),(-F(1,100),F(1,100)),(w,w),(eq,eq)],h)
    from collections import Counter
    counts=Counter(r['classification'] for r in rows)
    assert len(rows)==80 and counts['ALL_CLEAR']>=16 and counts['ALL_TRANSVERSE_IMPACT']>=16 and counts['UNKNOWN']>=16 and counts['ALL_INITIAL_IMPACT']==8
    for r in rows:
        expected={'clear':'ALL_CLEAR','impact':'ALL_TRANSVERSE_IMPACT','ambiguous':'UNKNOWN','initial_inward':'ALL_INITIAL_IMPACT','initial_mixed':'UNKNOWN'}.get(r['label'])
        if expected:assert r['classification']==expected,r
    invalid=0
    for box,h in (([(F(0),F(0))]*4,F(1)),([(F(1),F(0))]*4,F(1)),([(F(1),F(1))]*4,F(0)),([(1.,F(1))]*4,F(1))):
        try:interval_crossing(box,h)
        except ValueError:invalid+=1
    assert invalid==4
    print('INTERVAL_CERTIFICATE_BEGIN')
    print(json.dumps(dict(scope='exact rational interval coefficient envelope, sufficient robust event classification only',cases=len(rows),counts=dict(counts),invalid_controls=invalid,rows=rows,physical_contact_accepted=False),sort_keys=True,allow_nan=False))
    print('INTERVAL_CERTIFICATE_END')


if __name__=='__main__':
    main()
    orbit_doe()
    crossing_doe()
    interval_doe()

