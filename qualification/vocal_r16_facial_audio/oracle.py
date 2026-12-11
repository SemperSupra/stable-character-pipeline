#!/usr/bin/env python3
"""Independent actual R03 Blender geometry+R04 decoded RGB+Go scene audio AVC/AAC witness.
Only original public synthetic proxy; physiology, contact, sipping and speech NOT QUALIFIED.
"""
if not __debug__: raise RuntimeError('optimized Python disabled R16 facial A/V verifier')
import array,hashlib,json,math,subprocess,sys
from pathlib import Path
RATE=48000; FPS=24; FRAMES=48; PIXELS=256*256*3

def need(ok,reason):
    if not ok: raise AssertionError('R16_FACIAL_AV_HOLD:'+reason)

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def obj(path):return json.loads(Path(path).read_text())

def run(cmd,timeout=150):
    result=subprocess.run(cmd,capture_output=True,timeout=timeout)
    need(result.returncode==0,'decoder:'+result.stderr.decode(errors='replace')[-250:])
    return result.stdout

def verify_source(root,fixture):
    root=Path(root);n=root/'native';c=root/'cues'
    fixture_path=Path(fixture);source=obj(fixture_path); native=obj(n/'source_native_manifest.json');readback=obj(n/'native_readback.json');observation=obj(c/'observation.json');
    cue_manifest=obj(c/'manifest.json');mix=obj(c/'mix_receipt.json')
    expected_sha=hashlib.sha256(b'fictional-straw-sip-annotated-event-script-v1\n').hexdigest()
    need(source['schema']=='scp.face_activity_evidence.v0' and source['rights']=='ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC' and source['source_sha256']==expected_sha,'source_rights')
    need(source['actor']=='fictional_actor_a' and (source['audio_hz'],source['duration_samples'])==(RATE,96000),'source_identity_clock')
    need(native['schema']=='scp.r03.original_native_facial_proxy.v1' and native['source_fixture_sha256']==sha(fixture_path) and native['actor']==source['actor'],'native_source_fingerprint')
    need((native['frames'],native['fps_num'],native['audio_hz'])==(FRAMES,FPS,RATE),'native_frame_clock')
    need(readback['schema']=='scp.r03.independent_native_readback.v1' and readback['status']=='MECHANICAL_PROXY_ONLY','readback_native')
    need(readback['anatomical_validity']=='UNVERIFIED' and readback['physics_contact']=='UNVERIFIED','anatomical_hold')
    geometry=readback['lip_phase_measurements'];need(len(geometry)==FRAMES,'evaluated_lip_frames')
    need([v['sample'] for v in geometry]==list(range(0,96000,2000)),'evaluated_lip_pcm_clock')
    for i,rec in enumerate(geometry):
        need(rec['contact']=='UNKNOWN' and rec['sample']==i*2000,'contact_not_assumed')
        need(math.isfinite(rec['observed_purse']) and 0<=rec['observed_purse']<=1.00001,'purse_finite')
        need(all(math.isfinite(z) and z>=0 for z in rec['tip_nearest_proxy_vertex_m'].values()),'actual_evaluated_mesh_finite')
    at={r['sample']:r['observed_purse'] for r in geometry}
    need(abs(at[0])<0.00001 and at[30000]>0.99 and at[42000]>0.99 and at[52000]<0.00001,'lip_evaluated_3d_state_transition')
    need(observation['schema']=='scp.r04.original_video_image_observation.v0' and observation['status']=='IMAGE_VIDEO_DERIVED_UNCALIBRATED','independent_pixel_critic_status')
    need(observation['source_video_sha256']==sha(n/'face_proxy_48f.mp4'),'independent_video_sha')
    pix=observation['observations'];need(len(pix)==FRAMES and [x['sample_48khz'] for x in pix]==list(range(0,96000,2000)),'pixel_critic_clock')
    # This is visible *color-region variation*, not a claim of lip seal or contact.
    need(any('RED_LIP_REGION_APPEARS_NARROWER' in x.get('observation_flags',[]) for x in pix if 22000<=x['sample_48khz']<=52000),'no_observed_lip_chroma_change')
    need(any('CHROMA_PROP_MOVED_TOWARD_IMAGE_CENTER' in x.get('observation_flags',[]) for x in pix if 12000<=x['sample_48khz']<=52000),'no_observed_prop_chroma_change')
    anchors=sorted((r['sample'],r['id']) for r in source['observations'] if r['modality']=='video' and r['origin']=='source_annotated')
    need([i for i,_ in anchors]==[0,12000,24000,42000,52000,70000],'exact_six_source_anchors')
    need(cue_manifest['schema']=='scene_audio.v2' and cue_manifest['classification']=='PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL','scene_version_custody')
    need(len(cue_manifest['events'])==6 and [e['time_sample'] for e in cue_manifest['events']]==[i for i,_ in anchors],'scene_exact_events')
    need([e['entity_id'] for e in cue_manifest['events']]==[source['actor']]*6,'scene_actor_ownership')
    need(mix['output_sha256']==sha(c/'mixed.wav') and mix['scene_id']=='r03_calibration','actual_native_go_mix')
    plan=obj(c/'plan.json');need(plan['native_manifest_sha256']==sha(n/'source_native_manifest.json') and plan['video_sha256']==sha(n/'face_proxy_48f.mp4') and plan['cue_sha256']==sha(c/'cue.wav'),'source_scene_visual_binding')
    return {'anchor_samples':[i for i,_ in anchors],'actor':source['actor'],'native_geometry_frames':len(geometry),'source_video_sha256':sha(n/'face_proxy_48f.mp4'), 'native_mix_sha256':sha(c/'mixed.wav'),'native_lip_peak':max(at.values()),'native_lip_nearest_proxy_contact':'UNKNOWN'}

def decode_rgb(path):
    return run(['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-i',str(path),'-map','0:v:0','-pix_fmt','rgb24','-f','rawvideo','-an','pipe:1'])

def measure(path,baseline_video,truth):
    p=Path(path)
    stream=json.loads(run(['ffprobe','-v','error','-show_streams','-of','json',str(p)]))['streams']
    vid=next((x for x in stream if x['codec_type']=='video'),None);aud=next((x for x in stream if x['codec_type']=='audio'),None)
    need(vid and aud and (vid['codec_name'],vid['width'],vid['height'],vid['r_frame_rate'])==('h264',256,256,'24/1'),'AV_video_format')
    need(aud['codec_name']=='aac' and aud['sample_rate']=='48000','AV_audio_format')
    need(abs(float(vid.get('start_time','0'))-float(aud.get('start_time','0')))<0.008,'AV_start_pts')
    pts=json.loads(run(['ffprobe','-v','error','-select_streams','v:0','-show_frames','-show_entries','frame=best_effort_timestamp_time','-of','json',str(p)]))['frames']
    need(len(pts)==FRAMES,'frame_count')
    for i,row in enumerate(pts):need(abs(float(row['best_effort_timestamp_time'])-i/FPS)<=0.00006,'frame_pts_'+str(i))
    rgb=decode_rgb(p);orig=decode_rgb(baseline_video)
    need(len(rgb)==len(orig)==FRAMES*PIXELS,'decoded_rgb_frames')
    need(rgb==orig,'native_blender_frame_content_changed_or_shifted')
    blob=run(['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-i',str(p),'-map','0:a:0','-f','s16le','-ac','1','-ar','48000','pipe:1'])
    a=array.array('h');a.frombytes(blob)
    if sys.byteorder!='little':a.byteswap()
    need(95000<=len(a)<=98000,'AAC_audio_duration')
    regions=[];beg=last=None;peak=0
    for i,s in enumerate(a):
        if abs(s)>1800:
            if beg is None:beg=i;peak=0
            elif i-last>550:
                regions.append((beg,last+1,peak));beg=i;peak=0
            peak=max(peak,abs(s));last=i
    if beg is not None:regions.append((beg,last+1,peak))
    need(len(regions)==6,'decoded_six_PCM_markers:'+str(regions))
    offsets=[start-want for (start,end,amp),want in zip(regions,truth['anchor_samples'])]
    need(all(abs(x)<=300 for x in offsets),'AAC_event_sample_shift:'+str(offsets))
    need(all((end-start)>120 for start,end,_ in regions),'AAC_marker_support')
    return {'schema':'vocal_r16_original_r03_facial_pcm_av.v0','status':'PASS_NATIVE_3D_GEOMETRY_PROXY_AND_ENCODED_AV_CLOCK_ONLY','frames':FRAMES,'actual_source_anchored_cues':truth['anchor_samples'],'aac_offsets':offsets,'decoded_pulse_regions':regions,'native_source':truth['actor'],'actual_3d_geometry_frames':truth['native_geometry_frames'],'source_blender_frame_sha256':truth['source_video_sha256'],'mp4_sha256':sha(p),'contact_or_physiology':'NOT_QUALIFIED'}

def main():
    if len(sys.argv)<5:raise SystemExit('usage: oracle.py <root> <original_R02_fixture.json> <good.mp4> <mutants...>')
    root=Path(sys.argv[1]);truth=verify_source(root,sys.argv[2])
    good=measure(sys.argv[3],root/'native'/'face_proxy_48f.mp4',truth)
    neg=0
    for path in sys.argv[4:]:
        try:measure(path,root/'native'/'face_proxy_48f.mp4',truth)
        except AssertionError:neg+=1
        else:raise AssertionError('R16_FACIAL_AV_MUTANT_FALSE_ACCEPT:'+path)
    need(neg>=3,'missing_mutations')
    good['encoded_mutants_rejected']=neg
    (root/'r16-geometry-av-receipt.json').write_text(json.dumps(good,sort_keys=True)+'\n')
    print('PASS_R16_SOURCE_OWNED_NATIVE_BLENDER_GEOMETRY_AND_AAC',json.dumps(good,sort_keys=True))

if __name__=='__main__':main()
