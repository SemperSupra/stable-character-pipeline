#!/usr/bin/env python3
"""Independent actual decoded 3-actor RGB/AAC cue verifier, not physical voice or 3D anatomy."""
if not __debug__: raise RuntimeError('optimized Python disabled R16 multi-actor AV assertions')
import array,hashlib,json,math,subprocess,sys,wave
from pathlib import Path
RATE=48000; FPS=20; FRAMES=60; VW=1280; VH=900
FRAME_PIXELS=96*24*3

def need(ok,why):
    if not ok: raise AssertionError('R16_MULTI_AV_REJECTED:'+why)

def command(parts,timeout=100):
    r=subprocess.run(parts,capture_output=True,timeout=timeout)
    if r.returncode:raise AssertionError('R16_MULTI_AV_REJECTED:decoder:'+str(r.returncode)+':'+r.stderr.decode(errors='replace')[-280:])
    return r.stdout

def verify_source(root):
    r=Path(root); f=json.loads((r/'frozen_sources.json').read_text()); witness=json.loads((r/'witness.json').read_text()); manifest=json.loads((r/'scene.json').read_text()); plan=json.loads((r/'scene.plan.json').read_text()); render=json.loads((r/'scene.render.json').read_text())
    need(f['schema']=='vocal_r16_three_actor_source.v0' and f['rights']=='ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC','custody')
    need(witness['frozen_sha256']==hashlib.sha256((r/'frozen_sources.json').read_bytes()).hexdigest(),'frozen_sha')
    need([v['actor'] for v in f['sources']]==['alpha','beta','gamma'],'actors')
    need(manifest['id']=='r16_three_actor_audio_video' and manifest['schema']=='scene_audio.v1' and manifest['classification']=='PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL','scene')
    need((manifest['duration_ms'],manifest['sample_rate_hz'],manifest['channels'])==(3000,48000,1),'scene_clock')
    need(len(plan['assets'])==len(render['assets'])==3,'real_scene_plan')
    need(plan['manifest_sha256']==render['manifest_sha256'] and plan['scene_id']==render['scene_id']==manifest['id'],'scene_replay')
    for i,src in enumerate(f['sources']):
        actor=src['actor'];p=r/(actor+'.wav'); b=p.read_bytes();sha=hashlib.sha256(b).hexdigest()
        need(src['sha256']==sha==manifest['tracks'][i]['sha256']==plan['assets'][i]['sha256']==render['assets'][i]['sha256'],'source_sha_'+actor)
        need(manifest['tracks'][i]['id']==manifest['events'][i]['entity_id']==actor,'actor_track_'+actor)
        need(manifest['events'][i]['track_id']==actor,'event_parent_'+actor)
        cue=src['global_start_sample']+src['cue_local_sample']
        need(manifest['events'][i]['time_ms']*48==cue and manifest['tracks'][i]['start_ms']*48==src['global_start_sample'],'clock_'+actor)
        need(witness['sources'][i]['sha256']==sha and witness['sources'][i]['global_cue_sample']==cue,'witness_'+actor)
        with wave.open(str(p),'rb') as wav:
            need((wav.getframerate(),wav.getnframes(),wav.getnchannels(),wav.getsampwidth())==(RATE,src['samples'],1,2),'wav_format_'+actor)
            pcm=wav.readframes(src['samples'])
        arr=array.array('h');arr.frombytes(pcm)
        if sys.byteorder!='little':arr.byteswap()
        local=src['cue_local_sample'];amp=src['amplitude']
        need(all(z==amp for z in arr[local:local+480]) and all(z==0 for z in arr[:local]) and all(z==0 for z in arr[local+480:]),'original_pulse_'+actor)
    with wave.open(str(r/'mixed.wav'),'rb') as wav:
        need((wav.getframerate(),wav.getnframes(),wav.getnchannels(),wav.getsampwidth())==(RATE,144000,1,2),'mix_format')
    need(render['output_sha256']==hashlib.sha256((r/'mixed.wav').read_bytes()).hexdigest(),'real_mix')
    return f

def measure(path,fixture):
    p=Path(path)
    meta=json.loads(command(['ffprobe','-v','error','-show_streams','-of','json',str(p)]))['streams']
    vid=next((x for x in meta if x['codec_type']=='video'),None);aud=next((x for x in meta if x['codec_type']=='audio'),None)
    need(vid and aud and (vid['codec_name'],vid['width'],vid['height'],vid['r_frame_rate'])==('h264',VW,VH,'20/1'),'video_codecs')
    need(aud['codec_name']=='aac' and aud['sample_rate']=='48000','audio_codecs')
    need(abs(float(vid.get('start_time','0'))-float(aud.get('start_time','0')))<0.008,'AV_start')
    pts=json.loads(command(['ffprobe','-v','error','-select_streams','v:0','-show_frames','-show_entries','frame=best_effort_timestamp_time','-of','json',str(p)]))['frames']
    need(len(pts)==FRAMES,'video_frames')
    for i,frame in enumerate(pts):need(abs(float(frame['best_effort_timestamp_time'])-i/FPS)<=0.00006,'pts_'+str(i))
    pixels=command(['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-i',str(p),'-map','0:v:0','-vf','crop=96:24:0:0','-pix_fmt','rgb24','-an','-f','rawvideo','pipe:1'])
    need(len(pixels)==FRAMES*FRAME_PIXELS,'decoded_pixel_count')
    hits=[]
    for i in range(FRAMES):
        raw=memoryview(pixels)[i*FRAME_PIXELS:(i+1)*FRAME_PIXELS]
        for actor,src in zip(('alpha','beta','gamma'),fixture['sources']):
            x=src['visual_lane_x'];off=(10*96+x)*3
            rr,gg,bb=raw[off:off+3]
            on=(rr>125 and gg<90 and bb<90) if actor=='alpha' else ((gg>80 and rr<90 and bb<90) if actor=='beta' else (bb>125 and rr<90 and gg<90))
            if on:hits.append((i,actor))
    expected=[((src['global_start_sample']+src['cue_local_sample'])//2400,src['actor']) for src in fixture['sources']]
    need(hits==expected,'actor_lane_visual_'+str(hits))
    blob=command(['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-i',str(p),'-map','0:a:0','-f','s16le','-ac','1','-ar','48000','pipe:1'])
    arr=array.array('h');arr.frombytes(blob)
    if sys.byteorder!='little':arr.byteswap()
    need(142000<=len(arr)<=146000,'decoded_aac_duration')
    regions=[];beg=last=None;peak=0
    for i,v in enumerate(arr):
        if abs(v)>1200:
            if beg is None:beg=i;peak=0
            elif i-last>800:
                regions.append((beg,last+1,peak));beg=i;peak=0
            peak=max(peak,abs(v));last=i
    if beg is not None:regions.append((beg,last+1,peak))
    need(len(regions)==3,'actor_event_count_'+str(regions))
    offsets=[start-(src['global_start_sample']+src['cue_local_sample']) for (start,end,amp),src in zip(regions,fixture['sources'])]
    need(all(abs(x)<=300 for x in offsets),'AAC_onset_offsets_'+str(offsets))
    need(all(end-start>=200 for start,end,_ in regions),'AAC_pulse_support')
    peaks=[p for _,_,p in regions]
    need(peaks[0]>peaks[1]*1.18 and peaks[1]>peaks[2]*1.20,'actor_amplitude_signature_'+str(peaks))
    return {'status':'PASS_SYNTHETIC_MULTI_ACTOR_DECODED_AV_ONLY','schema':'vocal_r16_multi_actor_av_witness.v0','actors':[src['actor'] for src in fixture['sources']], 'video_cues':hits,'actual_audio_regions':regions,'audio_sample_offsets':offsets,'all_video_frame_pts':FRAMES,'video_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'science':'NOT_QUALIFIED'}

def main():
    if len(sys.argv)<4:raise SystemExit('usage: oracle.py <root> <good.mp4> <mutant.mp4>...')
    root=Path(sys.argv[1]);sources=verify_source(root)
    receipt=measure(sys.argv[2],sources)
    rejected=0
    for path in sys.argv[3:]:
        try:measure(path,sources)
        except AssertionError:rejected+=1
        else:raise AssertionError('R16_MUTANT_FALSE_ACCEPT:'+path)
    need(rejected>=3,'missing_negative_cases')
    print('PASS_R16_MULTI_ACTOR_ENCODED_AV',json.dumps(receipt,sort_keys=True),'rejected=',rejected)
    (root/'observation.json').write_text(json.dumps({**receipt,'mutants_rejected':rejected},sort_keys=True)+'\n')

if __name__=='__main__':main()
