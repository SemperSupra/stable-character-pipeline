"""Original synthetic R26 layer-coupling controls. No native/material qualification.
Run: python3 run.py A|B|C (also -O). Units: normalized, unit width/area.
"""
from fractions import Fraction as F
from itertools import product, permutations
import json, sys


def require(ok, message):
    if not ok:
        raise ValueError(message)


def bending(layers):
    require(bool(layers) and all(t > 0 and e > 0 for t, e in layers), 'invalid layer')
    z = F(0)
    cells = []
    for t, e in layers:
        cells.append((z, z+t, e))
        z += t
    axis = sum(e*(b-a)*(a+b)/2 for a,b,e in cells)/sum(e*(b-a) for a,b,e in cells)
    d = sum(e*((b-a)**3/12+(b-a)*((a+b)/2-axis)**2) for a,b,e in cells)
    # Independent Simpson integral is exact for this quadratic stress-energy density.
    oracle = sum(e*(b-a)*((a-axis)**2+4*((a+b)/2-axis)**2+(b-axis)**2)/6 for a,b,e in cells)
    force = sum(e*((b-axis)**2-(a-axis)**2)/2 for a,b,e in cells)
    naive = sum(e*(b-a)**3/12 for a,b,e in cells)
    require(d == oracle and force == 0 and d > 0, 'bending equilibrium')
    return d, naive


def thermal(layers, contacts, hot, cold):
    require(bool(layers) and all(t > 0 and k > 0 for t,k in layers), 'invalid material')
    require(len(contacts) == len(layers)-1 and all(r >= 0 for r in contacts), 'invalid interface')
    resist = [t/k for t,k in layers]
    q = (hot-cold)/(sum(resist)+sum(contacts))
    temperature = hot
    flux_drop_sum = F(0)
    for i,(t,k) in enumerate(layers):
        end = temperature-q*resist[i]
        require(k*(temperature-end)/t == q, 'flux mismatch')
        flux_drop_sum += (temperature-end)*q
        temperature = end
        if i < len(contacts):
            end = temperature-q*contacts[i]
            require(temperature-end == q*contacts[i], 'interface mismatch')
            flux_drop_sum += (temperature-end)*q
            temperature = end
    require(temperature == cold and flux_drop_sum == q*(hot-cold), 'thermal balance')
    return q, (hot-cold)/sum(resist)


def opacity(layers, background):
    require(all(0 <= a <= 1 and 0 <= c <= 1 and m > 0 for a,c,m in layers), 'invalid optical layer')
    value = background
    for a,c,_ in reversed(layers):
        value = a*c+(1-a)*value
    # Independent front-to-back contribution weights.
    transmission, reference = F(1), F(0)
    for a,c,_ in layers:
        reference += transmission*a*c
        transmission *= 1-a
    require(value == reference+transmission*background, 'composite mismatch')
    return value, sum(m for _,_,m in layers), len(layers)


def rejects(fn):
    try:
        fn()
    except ValueError:
        return
    raise ValueError('negative control accepted')


def run(lane):
    count = false = 0
    ratios = []
    extra = 0
    if lane == 'A':
        for t,e in product(map(F,[1,2,4]), map(F,[1,3,9])):
            for layers in ([(F(1),F(1)),(t,e)], [(F(1),F(1)),(t,e),(F(2),F(3))]):
                d,n = bending(layers)
                require(d == bending(layers[::-1])[0], 'reversal mismatch')
                ratios.append(d/n); count += 1; false += d != n
        rejects(lambda: bending([(F(0),F(1))]))
        rejects(lambda: bending([(F(1),F(-1))]))
    elif lane == 'B':
        for t,k,r,delta in product(map(F,[1,2,4]),map(F,[1,3,9]),[F(0),F(1,2),F(2)],map(F,[-10,0,10])):
            layers = [(F(1),F(1)),(t,k)]
            q,n = thermal(layers,[r],delta,F(0))
            require(q == thermal(layers[::-1],[r],delta,F(0))[0], 'reversal mismatch')
            # Two side-by-side paths, each half the total area; not series layers.
            r1,r2 = F(1),t/k
            parallel = delta/(2*r1)+delta/(2*r2)
            require(parallel == delta/(2*r1*r2/(r1+r2)), 'parallel balance')
            require(delta == 0 or abs(parallel) > abs(q), 'series/parallel conflation')
            extra += 1
            if q: ratios.append(abs(n/q))
            count += 1; false += q != n
        rejects(lambda: thermal([(F(1),F(0))],[],F(1),F(0)))
        rejects(lambda: thermal([(F(1),F(1))]*2,[F(-1)],F(1),F(0)))
    elif lane == 'C':
        for alphas in product([F(0),F(1,2),F(1)],repeat=3):
            layers = list(zip(alphas,[F(0),F(1,2),F(1)],[F(1),F(2),F(3)]))
            base = opacity(layers,F(1,4))
            for ordered in permutations(layers):
                result = opacity(ordered,F(1,4))
                require(result[1:] == (F(6),3), 'mechanical census changed')
                count += 1; false += result[0] != base[0]
        require(opacity([(F(0),F(1),F(3))],F(1,4)) == (F(1,4),F(3),1), 'hidden layer')
        extra += 1
        rejects(lambda: opacity([(F(-1),F(1),F(1))],F(0)))
        rejects(lambda: opacity([(F(1),F(1),F(0))],F(0)))
    else:
        raise ValueError('unknown lane')
    return dict(lane=lane,cases=count,baseline_disagreements=false,negative_controls=2,
                extra_controls=extra,max_ratio=str(max(ratios)) if ratios else None)


if __name__ == '__main__':
    print(json.dumps(run(sys.argv[1]),sort_keys=True))
