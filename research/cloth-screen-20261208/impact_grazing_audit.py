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

if __name__=='__main__':main()
