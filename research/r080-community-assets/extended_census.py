"""Additional official clothing-pack census, reusing R080 ZIP and download controls."""
import hashlib,json,pathlib,re,sys,zipfile,io
import audit

PACKS={
 "dress01":{"url":"https://files.makehumancommunity.org/asset_packs/dress01/dress01_cc0.zip","catalog":"https://static.makehumancommunity.org/assets/assetpacks/dress01.html","license":"CC0","candidates":["mindfront_kimono","toigo_shift_dress"],"max_bytes":80000000},
 "skirts01":{"url":"https://files.makehumancommunity.org/asset_packs/skirts01/skirts01_cc0.zip","catalog":"https://static.makehumancommunity.org/assets/assetpacks/skirts01.html","license":"CC0","candidates":["toigo_long_full_skirt","toigo_tiered_skirt"],"max_bytes":60000000},
 "suits01":{"url":"https://files.makehumancommunity.org/asset_packs/suits01/suits01_cc0.zip","catalog":"https://static.makehumancommunity.org/assets/assetpacks/suits01.html","license":"CC0","candidates":["toigo_female_suit","toigo_male_suit_3"],"max_bytes":80000000},
}
def classify(headers):
    if any(re.search(r"(?i)\b(?:A?GPL|LGPL|CC[- ]?BY|copyright)\b",h) for h in headers):
        return "HOLD_CONFLICT_OR_OTHER"
    if any(re.search(r"(?i)\bCC\s*0\b",h) for h in headers):
        return "CC0_HEADER_ONLY"
    return "HOLD_UNKNOWN"
def census(data,pack):
    report=audit.validate_zip(data,pack)
    rows=[]
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names=sorted(n for n in z.namelist() if n.lower().endswith(".mhclo"))
        for n in names:
            blob=z.read(n)
            headers=[line.strip()[:180] for line in blob.decode("utf8","replace").splitlines()[:80] if "license" in line.lower()][:4]
            rows.append({"path":n,"sha256":hashlib.sha256(blob).hexdigest(),"license_headers":headers,"classification":classify(headers)})
    return {"pack":pack,"archive_url":PACKS[pack]["url"],"catalog_url":PACKS[pack]["catalog"],"catalog_license":"CC0",
        "archive_sha256":hashlib.sha256(data).hexdigest(),"archive_bytes":len(data),"rows":rows,
        "counts":{k:sum(r["classification"]==k for r in rows) for k in ("CC0_HEADER_ONLY","HOLD_CONFLICT_OR_OTHER","HOLD_UNKNOWN")},
        "r080_checks":report,"asset_use_admitted":False}
def main():
    pack=sys.argv[1]
    if pack=="controls":
        assert classify(["# license CC0"])=="CC0_HEADER_ONLY"
        assert classify(["# license AGPL3"])=="HOLD_CONFLICT_OR_OTHER"
        assert classify(["# license CC0","# license GPL"])=="HOLD_CONFLICT_OR_OTHER"
        assert classify(["# license CC-BY"])=="HOLD_CONFLICT_OR_OTHER"
        assert classify([])=="HOLD_UNKNOWN"
        audit.CATALOG.update(PACKS)
        f=io.BytesIO()
        with zipfile.ZipFile(f,"w") as z:
            z.writestr("a/thing.mhclo","# license CC0")
            z.writestr("b/thing.mhclo","# license AGPL")
            z.writestr("c/unknown.mhclo","name x")
        result=census(f.getvalue(),"dress01")
        assert len(result["rows"])==3 and len(set(r["path"] for r in result["rows"]))==3
        assert result["counts"]=={"CC0_HEADER_ONLY":1,"HOLD_CONFLICT_OR_OTHER":1,"HOLD_UNKNOWN":1}
        assert not result["asset_use_admitted"]
        print("CONTROL_PASS 7; original ZIP controls in separate unittest")
        return
    if pack not in PACKS:
        raise ValueError("unapproved pack")
    audit.CATALOG.update(PACKS)
    result=census(audit.download(pack),pack)
    print("RECEIPT_BEGIN")
    print(json.dumps(result,sort_keys=True))
    print("RECEIPT_END")
if __name__=="__main__":
    main()
