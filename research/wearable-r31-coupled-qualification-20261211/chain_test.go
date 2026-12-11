package integration

import (
 "bytes"
 "crypto/sha256"
 "encoding/hex"
 "encoding/json"
 "fmt"
 "io"
 "testing"
 "scp.local/garment-anatomy-boundary-r11/boundary"
)

// Research-only custody protocol: trusted fixture manifest is separate from delivered
// records. Hashes bind bytes; they do not prove physical truth or issuer authority.
type Record struct {
 Revision string
 Predecessor string
 Snapshot Snapshot
 Surface boundary.Surface
 Anchors map[string]boundary.Anchor
}
func recordDigest(raw []byte)string{
 h:=sha256.New();h.Write([]byte("scp.material.record.v1\x00"));h.Write(raw)
 return hex.EncodeToString(h.Sum(nil))
}
func encodeRecord(r Record)[]byte{
 raw,e:=json.Marshal(r);if e!=nil{panic(e)};return raw
}
func decodeRecord(raw []byte)(Record,error){
 var r Record
 d:=json.NewDecoder(bytes.NewReader(raw));d.DisallowUnknownFields()
 if e:=d.Decode(&r);e!=nil{return r,e}
 var tail any
 if d.Decode(&tail)!=io.EOF{return r,fmt.Errorf("extra JSON")}
 canonical,e:=json.Marshal(r)
 if e!=nil||!bytes.Equal(canonical,raw){return r,fmt.Errorf("noncanonical payload")}
 return r,nil
}
func consume(p Plan,revision string,expected []string,delivered [][]byte)error{
 if len(expected)!=len(delivered)||len(expected)==0{return fmt.Errorf("incomplete chain")}
 prevDigest:=""
 var prev *Snapshot
 for i,raw:=range delivered{
  if recordDigest(raw)!=expected[i]{return fmt.Errorf("unapproved observation %d",i)}
  r,e:=decodeRecord(raw);if e!=nil{return e}
  if r.Revision!=revision||r.Predecessor!=prevDigest||r.Snapshot.Frame!=i{return fmt.Errorf("chain identity")}
  if e=validate(p,r.Snapshot,prev,r.Surface,r.Anchors);e!=nil{return e}
  prevDigest=expected[i];s:=r.Snapshot;prev=&s
 }
 return nil
}
func authored(revision string,offset float64)(Plan,[]string,[][]byte){
 p,s,skin,a:=fixture()
 var manifest []string;var payload [][]byte;prev:=""
 for i:=0;i<9;i++{
  q:=clone(s);q.Frame=i;skin.Source.Frame=i;skin.Vertices[2].Y=1+offset+float64(i)/100
  st:=&q.States[1];st.Layer.VisualOpacity=float64(i%2);st.Damage=float64(i)/10
  st.StoredJ=4+float64(i);st.SupplyJ=2*float64(i);st.WorkJ=float64(i)
  raw:=encodeRecord(Record{revision,prev,q,skin,a})
  prev=recordDigest(raw);manifest=append(manifest,prev);payload=append(payload,raw)
 }
 return p,manifest,payload
}
func copyRows(in [][]byte)[][]byte{out:=make([][]byte,len(in));for i,row:=range in{out[i]=append([]byte(nil),row...)};return out}
func TestR31ChainRoundtrip(t *testing.T){
 p,m,rows:=authored("current-capture",0)
 if e:=consume(p,"current-capture",m,rows);e!=nil{t.Fatal(e)}
 _,again,raw:=authored("current-capture",0)
 for i:=range rows{if m[i]!=again[i]||!bytes.Equal(rows[i],raw[i]){t.Fatal("not deterministic")}}
 t.Log("R31_CHAIN 9 canonical producer/consumer records, replay identical")
}
func TestR31ChainNegatives(t *testing.T){
 p,m,rows:=authored("current-capture",0)
 _,_,stale:=authored("stale-capture",.02)
 _,other,alternate:=authored("current-capture",.01)
 edit:=func(in []byte,fn func(*Record))[]byte{r,e:=decodeRecord(in);if e!=nil{panic(e)};fn(&r);return encodeRecord(r)}
 negatives:=map[string][][]byte{}
 q:=copyRows(rows);q[3]=stale[3];negatives["stale-observation"]=q
 q=copyRows(rows);q[3]=alternate[3];negatives["same-identity-changed-capture"]=q
 q=copyRows(rows);q[3]=edit(q[3],func(r *Record){r.Predecessor=m[1]});negatives["wrong-predecessor"]=q
 q=copyRows(rows);q[3]=edit(q[3],func(r *Record){r.Snapshot.States[1].StoredJ++});negatives["changed-energy"]=q
 q=copyRows(rows);q[3]=edit(q[3],func(r *Record){r.Surface.Vertices[2].Y+=.02});negatives["changed-geometry-same-topology"]=q
 q=copyRows(rows);q[3],q[4]=q[4],q[3];negatives["reorder"]=q
 q=copyRows(rows);q[4]=q[3];negatives["duplicate"]=q
 q=copyRows(rows);negatives["missing"]=append(q[:3],q[4:]...)
 q=copyRows(rows);q[3]=append(q[3],byte(' '));negatives["noncanonical"]=q
 q=copyRows(rows);q[3]=append(q[3],[]byte("{}")...);negatives["trailing-json"]=q
 q=copyRows(rows);q[3]=bytes.Replace(q[3],[]byte("{\"Revision\":"),[]byte("{\"Revision\":\"wrong\",\"Revision\":"),1);negatives["duplicate-field"]=q
 negatives["whole-rehashed-alternate"]=alternate
 for name,bad:=range negatives{
  t.Run(name,func(t *testing.T){if consume(p,"current-capture",m,bad)==nil{t.Fatal("false accept")}})
 }
 // An independently admitted alternate manifest is intentionally a different scope.
 if e:=consume(p,"current-capture",other,alternate);e!=nil{t.Fatal(e)}
 // Even if a manifest pins malformed bytes, strict decoding and semantic checks still apply.
 for _,name:=range []string{"noncanonical","trailing-json","duplicate-field","wrong-predecessor","changed-energy"}{
  bad:=negatives[name]; pins:=append([]string(nil),m...);pins[3]=recordDigest(bad[3])
  // Direct record decode or consumer's semantic check must reject.
  if consume(p,"current-capture",pins,bad)==nil{t.Fatal("malformed pinned record",name)}
 }
 t.Log("R31_CHAIN 12 independently pinned adverse deliveries rejected; 5 additional malformed pinned controls held")
}
