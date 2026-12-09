package main

import (
 "bytes"
 "crypto/sha256"
 "encoding/binary"
 "encoding/hex"
 "encoding/json"
 "fmt"
 "strings"
 "sort"
 "testing"

 sa "example.invalid/vocal-sourceadapter-research"
 rd "example.invalid/vocal-sourceadapter-research/rationalrdte"
)

func syntheticEnvelope(samples int64, mode string, terminal bool) (sa.Envelope, []byte, sa.Expectation) {
 wav := make([]byte,44+2*samples)
 copy(wav[0:4],"RIFF"); copy(wav[8:16],"WAVEfmt "); copy(wav[36:40],"data")
 binary.LittleEndian.PutUint32(wav[4:],uint32(len(wav)-8))
 binary.LittleEndian.PutUint32(wav[16:],16)
 binary.LittleEndian.PutUint16(wav[20:],1)
 binary.LittleEndian.PutUint16(wav[22:],1)
 binary.LittleEndian.PutUint32(wav[24:],48000)
 binary.LittleEndian.PutUint32(wav[28:],96000)
 binary.LittleEndian.PutUint16(wav[32:],2)
 binary.LittleEndian.PutUint16(wav[34:],16)
 binary.LittleEndian.PutUint32(wav[40:],uint32(samples*2))
 h:=sha256.Sum256(wav)
 e:=sa.Envelope{Schema:sa.Schema,Classification:sa.Classification,ScienceStatus:sa.Unqualified,SourceID:"boundary_fixture",SourceVersion:"synthetic_v0",AudioSHA256:hex.EncodeToString(h[:]),SampleRateHz:48000,AudioSamples:samples,StateIntervalSamples:240,StateSemantics:mode}
 for i:=int64(0);i<samples;i+=240 { e.StateIndices=append(e.StateIndices,i) }
 if terminal { e.StateIndices=append(e.StateIndices,samples) }
 return e,wav,sa.Expectation{SourceID:e.SourceID,SourceVersion:e.SourceVersion,AudioSHA256:e.AudioSHA256}
}

func TestIndependentBoundaryMetamorphism(t *testing.T) {
 positives, negatives, frames:=0,0,0
 for _, samples:=range []int64{240,241,479,480,481,480000} {
  for _,mode:=range []string{sa.Start,sa.End} {
   for _,terminal:=range []bool{false,true} {
    e,wav,exp:=syntheticEnvelope(samples,mode,terminal)
    raw,err:=json.Marshal(e); if err!=nil {t.Fatal(err)}
    decoded,err:=decodeEnvelope(raw); if err!=nil {t.Fatal(err)}
    typed,te:=sa.Admit(e,wav,exp)
    got,ge:=sa.Admit(decoded,wav,exp)
    valid:=!terminal || (mode==sa.Start && samples%240==0)
    if (te==nil)!=valid || (ge==nil)!=valid { t.Fatalf("semantic divergence %d %s %t: %v / %v",samples,mode,terminal,te,ge) }
    if !valid { negatives++; continue }
    out,err:=rd.Run(decoded,wav,exp);if err!=nil {t.Fatal(err)}
    if len(out.Sweeps)!=10 {t.Fatal("rate count")}
    for _,cell:=range out.Sweeps {
     n,d:=cell.Rate.Numerator,cell.Rate.Denominator
     want:=(samples*n+48000*d-1)/(48000*d)
     if int64(len(cell.Frames))!=want {t.Fatal("frame count")}
     for i,f:=range cell.Frames {
      target:=int64(i)*48000*d/n
      if f.FrameStartSample!=target || target>=samples {t.Fatal("frame clock")}
      a,err:=typed.FrameAt(int64(i),n,d);if err!=nil {t.Fatal(err)}
      c,err:=got.FrameAt(int64(i),n,d);if err!=nil {t.Fatal(err)}
      aa,_:=json.Marshal(a); cc,_:=json.Marshal(c); ff,_:=json.Marshal(f)
      if !bytes.Equal(aa,cc)||!bytes.Equal(aa,ff) {t.Fatal("typed/raw/sweep disagreement")}
      offset:=int64(0);if mode==sa.End {offset=1}
      if target<offset {
       if f.Status!=sa.HoldNoInitial || f.StateSampleIndex!=nil || f.StateEffectiveSample!=nil || f.StateAgeSamples!=nil {t.Fatal("initial HOLD")}
      } else {
       index:=(target-offset)/240*240
       if f.Status!=sa.Ready || f.StateSampleIndex==nil || *f.StateSampleIndex!=index || f.StateEffectiveSample==nil || *f.StateEffectiveSample!=index+offset || f.StateAgeSamples==nil || *f.StateAgeSamples!=target-index-offset {t.Fatal("causal state")}
      }
      frames++
     }
     if _,err:=got.FrameAt(want,n,d);err==nil {t.Fatal("terminal frame accepted")}
    }
    positives++
   }
  }
 }
 if positives!=15 || negatives!=9 {t.Fatalf("boundary census %d %d",positives,negatives)}
 t.Logf("BOUNDARY_METAMORPHISM positive=%d negative=%d independently_checked_frames=%d",positives,negatives,frames)
}

func TestIndependentRawKeyMetamorphism(t *testing.T) {
 e,wav,exp:=syntheticEnvelope(240,sa.Start,true)
 raw,err:=json.Marshal(e);if err!=nil {t.Fatal(err)}
 var fields map[string]json.RawMessage
 if err=json.Unmarshal(raw,&fields);err!=nil {t.Fatal(err)}
 if len(fields)!=12 {t.Fatal("source key census")}
 rejects:=0
 reject:=func(label string, data []byte) {
  t.Helper()
  if _,err:=decodeEnvelope(data);err==nil {t.Fatalf("raw false accept: %s",label)}
  rejects++
 }
 keys:=make([]string,0,len(fields));for key:=range fields {keys=append(keys,key)};sort.Strings(keys)
 for _,key:=range keys {
  value:=fields[key]
  delete(fields,key); missing,_:=json.Marshal(fields);reject("missing "+key,missing)
  alias:=strings.ToUpper(key);fields[alias]=value; changed,_:=json.Marshal(fields);reject("alias "+key,changed);delete(fields,alias)
  fields[key]=value
  reject("duplicate "+key,append([]byte(fmt.Sprintf("{%q:%s,",key,value)),raw[1:]...))
  escaped:=fmt.Sprintf("\\u%04x%s",key[0],key[1:])
  reject("escaped duplicate "+key,append([]byte(fmt.Sprintf("{\"%s\":%s,",escaped,value)),raw[1:]...))
  fields[key]=json.RawMessage("null"); null,_:=json.Marshal(fields);reject("null "+key,null);fields[key]=value
 }
 for _,bad:=range []string{"[null,240]","[false,240]","[0.0,240]","[0,240e0]","[0,9223372036854775808]"} {
  fields["state_indices"]=json.RawMessage(bad);mutant,_:=json.Marshal(fields);reject(bad,mutant)
 }
 reject("trailing object",append(append([]byte{},raw...),[]byte("{}")...))
 reject("nonobject",[]byte("[]"))
 reject("invalid UTF8",append(append([]byte{},raw[:len(raw)-1]...),0xff,'}'))
 escaped:=bytes.Replace(raw,[]byte("\"schema\""),[]byte("\"\\u0073chema\""),1)
 for _,positive:=range [][]byte{raw,escaped,append([]byte(" \n\t"),raw...)} {
  decoded,err:=decodeEnvelope(positive);if err!=nil {t.Fatal(err)}
  if _,err=sa.Admit(decoded,wav,exp);err!=nil {t.Fatal(err)}
 }
 if rejects!=68 {t.Fatalf("raw census %d",rejects)}
 t.Logf("RAW_KEY_METAMORPHISM rejected=%d positive=3",rejects)
}
