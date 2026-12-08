"""Native R03 + corrected scene_audio calibration cues; NOT Foley or physiological truth.

Only original public synthetic R02 video annotations are encoded as audible markers.
The video observer is a separate pinned process with no source or audio inputs.
"""
import argparse
import copy
import hashlib
import json
import struct
import subprocess
import wave
from pathlib import Path

RATE, TOTAL, CUE = 48000, 96000, 240
RIGHTS = "ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
PUBLIC = "PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL"

def need(ok, code):
    if not ok:
        raise ValueError(code)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def load(path):
    return json.loads(path.read_text())

def write(path, obj):
    with path.open("x") as f:
        json.dump(obj, f, indent=2)
        f.write("\n")

def anchors(fixture):
    need(fixture["schema"] == "scp.face_activity_evidence.v0"
         and fixture["rights"] == RIGHTS and fixture["audio_hz"] == RATE
         and fixture["duration_samples"] == TOTAL
         and fixture["source_sha256"] == hashlib.sha256(
             b"fictional-straw-sip-annotated-event-script-v1\n").hexdigest()
         and fixture["actor"] == "fictional_actor_a", "SOURCE_FIXTURE")
    rows = [{"id": a["id"], "sample": a["sample"]} for a in fixture["observations"]
            if a["modality"] == "video" and a["origin"] == "source_annotated"]
    need(len(rows) == 6 and len({a["id"] for a in rows}) == 6
         and all(type(a["sample"]) is int and 0 <= a["sample"] <= TOTAL-CUE
                 and a["sample"] % 2000 == 0 for a in rows), "SOURCE_ANCHORS")
    rows.sort(key=lambda a: a["sample"])
    need(all(y["sample"] >= x["sample"] + CUE for x,y in zip(rows, rows[1:])),
         "OVERLAPPING_ANCHORS")
    return rows

def native_check(fixture_path, fixture, native):
    need(native["schema"] == "scp.r03.original_native_facial_proxy.v1"
         and native["rights"] == RIGHTS
         and native["source_fixture_sha256"] == sha(fixture_path)
         and native["source_event_descriptor_sha256"] == fixture["source_sha256"]
         and native["actor"] == fixture["actor"] and native["activity"] == fixture["activity"]
         and native["frames"] == 48 and native["fps_num"] == 24
         and native["fps_den"] == 1 and native["audio_hz"] == RATE,
         "NATIVE_SOURCE_BINDING")
    need([(a["frame"], a["sample"]) for a in native["trace"]] ==
         [(i+1, 2000*i) for i in range(48)], "NATIVE_TRACE_CLOCK")

def support(pcm, rows):
    need(len(pcm) == TOTAL*2, "PCM_LENGTH")
    expected = bytearray(TOTAL)
    for row in rows:
        i = row["sample"]
        expected[i:i+CUE] = b"\x01"*CUE
    observed = bytearray(abs(x[0]) > 1000 for x in struct.iter_unpack("<h", pcm))
    need(observed == expected, "PCM_CUE_SUPPORT")

def video_check(observation, video_hash):
    need(observation["schema"] == "scp.r04.original_video_image_observation.v0"
         and observation["status"] == "IMAGE_VIDEO_DERIVED_UNCALIBRATED"
         and observation["rights"] == RIGHTS
         and observation["source_video_sha256"] == video_hash
         and observation["source_input_kind"] == "ACTUAL_H264_RGB_FRAMES_NOT_SOURCE_SCRIPT"
         and observation["frame_count"] == 48 and observation["fps_num"] == 24
         and observation["fps_den"] == 1 and observation["audio_clock_hz"] == RATE,
         "VIDEO_BINDING")
    need([(x["frame"],x["sample_48khz"]) for x in observation["observations"]]
         == [(i+1,2000*i) for i in range(48)], "VIDEO_CLOCK")

def rejected(fn, code):
    try:
        fn()
    except ValueError as e:
        need(str(e) == code, "WRONG_NEGATIVE_REASON")
    else:
        raise ValueError("NEGATIVE_FALSE_PASS:" + code)

def exact_manifest(rows, actor, cue_sha):
    # Explicit Go struct field order/defaults for this restricted ASCII fixture.
    # This is not a general cross-language canonical JSON implementation.
    return {"schema":"scene_audio.v2","id":"r03_calibration",
         "classification":PUBLIC,"duration_ms":2000,"sample_rate_hz":RATE,
         "channels":1,"tracks":[{"id":"calibration","category":"effects",
         "asset":"cue.wav","sha256":cue_sha,"start_ms":0,"offset_ms":0,
         "duration_ms":2000,"gain_db":0,"fade_in_ms":0,"fade_out_ms":0}],
         "events":[{"id":a["id"],"track_id":"calibration","entity_id":actor,
         "kind":"calibration","time_ms":a["sample"]//48,"time_sample":a["sample"],
         "position_m":[0,0,0]} for a in rows]}

def manifest_binding(manifest, receipt, rows, actor, cue_sha):
    expected = exact_manifest(rows, actor, cue_sha)
    # Strict integer types: bool and float must not alias an exact sample.
    need(manifest == expected and all(type(e["time_sample"]) is int
         and type(e["time_ms"]) is int for e in manifest["events"]),
         "EXACT_EVENT_METADATA")
    digest = hashlib.sha256(json.dumps(expected, separators=(",",":"),
         ensure_ascii=True).encode("ascii")).hexdigest()
    need(receipt["manifest_sha256"] == digest, "EXACT_MANIFEST_RECEIPT")

def prepare(fixture_path, native_path, video, root):
    fixture, native = load(fixture_path), load(native_path)
    rows = anchors(fixture)
    native_check(fixture_path, fixture, native)
    root.mkdir(exist_ok=False)
    cue_file = root / "cue.wav"
    pcm = bytearray(TOTAL*2)
    for row in rows:
        for i in range(CUE):
            struct.pack_into("<h", pcm, (row["sample"]+i)*2,
                             12000 if i%12 < 6 else -12000)
    with wave.open(str(cue_file), "wb") as w:
        w.setparams((1,2,RATE,TOTAL,"NONE","not compressed"))
        w.writeframes(pcm)
    support(pcm, rows)
    write(root/"manifest.json", exact_manifest(rows, fixture["actor"], sha(cue_file)))
    write(root/"plan.json", {"fixture_sha256":sha(fixture_path),
         "native_manifest_sha256":sha(native_path),"video_sha256":sha(video),
         "cue_sha256":sha(cue_file),"anchors":rows,
         "unrepresentable_integer_ms":[a for a in rows if a["sample"]%48],
         "semantic_status":"CALIBRATION_MARKERS_NOT_MEASURED_ACTIVITY"})

def verify(fixture_path, native_path, video, root):
    fixture,native=load(fixture_path),load(native_path)
    rows=anchors(fixture)
    native_check(fixture_path,fixture,native)
    plan=load(root/"plan.json")
    need(plan["anchors"]==rows and plan["fixture_sha256"]==sha(fixture_path)
         and plan["native_manifest_sha256"]==sha(native_path)
         and plan["video_sha256"]==sha(video) and plan["cue_sha256"]==sha(root/"cue.wav"),
         "PLAN_BINDING")
    receipt=load(root/"mix_receipt.json")
    need(receipt["schema"]=="scene_audio.receipt.v1" and receipt["scene_id"]=="r03_calibration"
         and receipt["classification"]==PUBLIC and receipt["output_sha256"]==sha(root/"mixed.wav")
         and receipt["assets"][0]["sha256"]==plan["cue_sha256"],"MIX_BINDING")
    manifest=load(root/"manifest.json")
    manifest_binding(manifest,receipt,rows,fixture["actor"],plan["cue_sha256"])
    # The old v1 metadata omits the nonintegral millisecond anchors.
    old=copy.deepcopy(manifest)
    old["schema"]="scene_audio.v1"
    old["events"]=[e for e in old["events"] if e["time_sample"]%48==0]
    for e in old["events"]:
        del e["time_sample"]
    rejected(lambda:manifest_binding(old,receipt,rows,fixture["actor"],plan["cue_sha256"]),
             "EXACT_EVENT_METADATA")
    shifted=copy.deepcopy(manifest)
    shifted["events"][0]["time_sample"]+=1
    rejected(lambda:manifest_binding(shifted,receipt,rows,fixture["actor"],plan["cue_sha256"]),
             "EXACT_EVENT_METADATA")
    wrong_receipt=copy.deepcopy(receipt);wrong_receipt["manifest_sha256"]="0"*64
    rejected(lambda:manifest_binding(manifest,wrong_receipt,rows,fixture["actor"],plan["cue_sha256"]),
             "EXACT_MANIFEST_RECEIPT")
    observation=load(root/"observation.json")
    video_check(observation,plan["video_sha256"])
    pcm=subprocess.check_output(["ffmpeg","-nostdin","-v","error","-i",
         str(root/"mixed.wav"),"-map","0:a:0","-c:a","pcm_s16le","-f","s16le","-"],timeout=30)
    support(pcm,rows)
    rejected(lambda:support(b"\x00\x00"+pcm[:-2],rows),"PCM_CUE_SUPPORT")
    muted=bytearray(pcm);i=rows[1]["sample"]*2;muted[i:i+2*CUE]=bytes(2*CUE)
    rejected(lambda:support(muted,rows),"PCM_CUE_SUPPORT")
    bad=copy.deepcopy(observation);bad["observations"][1]["sample_48khz"]+=1
    rejected(lambda:video_check(bad,plan["video_sha256"]),"VIDEO_CLOCK")
    rejected(lambda:video_check(observation,"0"*64),"VIDEO_BINDING")
    print(json.dumps({"status":"PASS_NATIVE_VIDEO_AND_MIXED_CALIBRATION_CLOCK",
         "video_sha256":plan["video_sha256"],"mixed_sha256":receipt["output_sha256"],
         "observer_sha256":sha(root/"observation.json"),"anchors":rows,
         "unrepresentable_integer_ms":plan["unrepresentable_integer_ms"],
         "independent_pixel_flags_at_anchors":[{"sample":a["sample"],
         "flags":observation["observations"][a["sample"]//2000]["observation_flags"]}
         for a in rows],"negative_controls":7,
         "exact_event_metadata_count":len(manifest["events"]),
         "manifest_sha256":receipt["manifest_sha256"],
         "physical_or_activity_acceptance":False,"independent_actor_admission":False}))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=("prepare","verify"))
    for name in ("fixture","native","video","root"):
        p.add_argument("--"+name,required=True,type=Path)
    a=p.parse_args()
    (prepare if a.mode=="prepare" else verify)(a.fixture,a.native,a.video,a.root)

if __name__=="__main__":
    main()
