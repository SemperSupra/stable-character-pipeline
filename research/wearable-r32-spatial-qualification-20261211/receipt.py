"""Independent consumer of the exact public R31 synthetic native receipt."""
import copy, hashlib, json
from decimal import Decimal as D, localcontext
from itertools import product
from pathlib import Path

SHA="e35c499820f50cca907d05898cae045c1ec2ec970b1eb91af0af4298043ec20b"

def need(ok,msg):
    if not ok: raise ValueError(msg)

def dec(x):
    need(type(x) in (D,int),"numeric representation")
    d=D(x);need(d.is_finite(),"nonfinite");return d

def read(raw):
    need(hashlib.sha256(raw).hexdigest()==SHA,"observation bytes")
    return json.loads(raw,parse_float=D,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))

def validate(r):
    need(set(r)=={"cases","core_limited","lane","max_free_force_residual_n","rows","slack"},"summary schema")
    need(r["lane"]=="solve" and r["cases"]==24 and len(r["rows"])==24,"scope/census")
    expected=list(product(map(D,("40","160")),map(D,("30","300")),map(D,(".04",".12",".24")),map(D,("0","5000"))))
    fields={"axis","beta","body_force_inferred","case","core_limited","core_reaction_inferred","gap","garment_force_inferred","kb","kg","rest","slack","volume"}
    free=[];core_count=slack_count=0;worst=D(0)
    with localcontext() as ctx:
        ctx.prec=50
        for i,(row,(kb,kg,rest,beta)) in enumerate(zip(r["rows"],expected),1):
            need(set(row)==fields and type(row["case"]) is int and row["case"]==i,"row schema/order")
            need(tuple(dec(row[k]) for k in ("kb","kg","rest","beta"))==(kb,kg,rest,beta),"frozen treatment identity")
            a=dec(row["axis"]);gap=dec(row["gap"]);v=dec(row["volume"])
            fb=dec(row["body_force_inferred"]);fg=dec(row["garment_force_inferred"]);reaction=dec(row["core_reaction_inferred"])
            need(type(row["slack"]) is bool and type(row["core_limited"]) is bool,"boolean flags")
            need(abs(v-D(".08"))<=D("1e-8") and D(".07999999")<=a<=D(".20000001"),"native geometry")
            # Independent inference from recorded rounded coordinates; no native force claim.
            delta=D(".2")-a
            predicted_b=kb*delta+beta*delta**3
            predicted_g=kg*max(D(0),a+gap-rest)
            e=max(abs(predicted_b-fb),abs(predicted_g-fg))
            need(e<=D("1e-6"),"constitutive observation mismatch")
            worst=max(worst,e)
            slack=rest>=D(".2");need(row["slack"]==slack,"slack semantics")
            if slack:
                need(abs(gap-(rest-D(".2")))<=D("3e-8") and abs(fb)<=D("1e-6") and abs(fg)<=D("1e-6"),"slack geometry")
            else:
                need(abs(gap)<=D("3e-8") and fg>0,"loaded geometry")
            if row["core_limited"]:
                need(abs(a-D(".08"))<=D("1e-8") and reaction>0 and abs(reaction-(fg-fb))<=D("2e-6"),"core reaction")
                core_count+=1
            else:
                need(reaction==0 and abs(fg-fb)<=D("1e-4"),"free force residual")
                free.append(abs(fg-fb))
            slack_count+=slack
        need(r["slack"]==slack_count==8 and r["core_limited"]==core_count==1,"summary counts")
        need(abs(dec(r["max_free_force_residual_n"])-max(free))<=D("1e-12"),"summary residual")
    return dict(cases=24,slack=slack_count,core_limited=core_count,max_inference_reconstruction_error_n=str(worst),max_free_residual_n=str(max(free)))

def main():
    raw=Path(__file__).with_name("r31-native-solve.json").read_bytes()
    receipt=read(raw);result=validate(receipt)
    mutations=[
        lambda r:r["rows"].pop(),
        lambda r:r["rows"].__setitem__(2,copy.deepcopy(r["rows"][1])),
        lambda r:r["rows"][0].__setitem__("axis",D(".15")),
        lambda r:r["rows"][0].__setitem__("body_force_inferred",D("3")),
        lambda r:r["rows"][0].__setitem__("rest",D(".12")),
        lambda r:r["rows"][6].__setitem__("core_reaction_inferred",D(0)),
        lambda r:r["rows"][0].__setitem__("volume",D(".0808")),
        lambda r:r.__setitem__("native_contact_force_measured",True),
        lambda r:r.__setitem__("max_free_force_residual_n",D(0)),
        lambda r:r["rows"][4].__setitem__("slack",False),
    ]
    for mutate in mutations:
        bad=copy.deepcopy(receipt);mutate(bad)
        try:validate(bad)
        except ValueError:pass
        else:raise RuntimeError("semantic negative accepted")
    try:read(raw+b" ")
    except ValueError:pass
    else:raise RuntimeError("changed bytes accepted")
    print(json.dumps(dict(lane="receipt_consumer",source_sha256=SHA,negative_controls=len(mutations)+1,**result),sort_keys=True))

if __name__=="__main__":main()
