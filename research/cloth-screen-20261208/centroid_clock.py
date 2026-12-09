import math,json
# Analytic free mass centroid under damped acceleration; exact continuous ODE x'=v, v'=a-gamma*v.
gamma=-60*math.log(.99)
T=.2
loads={'reference':[1.2,-.4,-3.0],'oblique':[-2.1,1.7,-1.3]}
def exact(a,t):
    return (a*(t/gamma+math.expm1(-gamma*t)/gamma**2),-a*math.expm1(-gamma*t)/gamma)
def simulation(a,hz):
    x=v=0.;dt=1/hz;r=math.exp(-gamma*dt)
    for _ in range(round(T*hz)):
        p=v+a*dt;x+=p*dt;v=p*r
    return x,v
rows=[]
for load,acc in loads.items():
    norm=math.hypot(*acc)
    for hz in [30,60,120,240,480,960]:
        x,v=simulation(norm,hz);xt,vt=exact(norm,T)
        rows.append(dict(load=load,hz=hz,position=x,velocity=v,position_error_m=x-xt,velocity_error_m_s=v-vt))
assert all(abs(simulation(0,h)[0])==0 for h in [30,60,120])
for load in loads:
    r=[a for a in rows if a['load']==load]
    assert all(abs(a['position_error_m'])>abs(b['position_error_m']) for a,b in zip(r,r[1:]))
    assert all(abs(a['velocity_error_m_s'])>abs(b['velocity_error_m_s']) for a,b in zip(r,r[1:]))
print(json.dumps({'gamma':gamma,'rows':rows,'zero_load_control':True,'monotone_clock_control':True},sort_keys=True))
