#!/usr/bin/env python3
"""Independent actual FFprobe+FFmpeg PCM and visible raster sample timeline critic.
Checks both encoded media planes. NOT a physical mouth/voice/lip-sync critic.
"""
if not __debug__:raise RuntimeError('optimized Python disabled encoded AV PTS assertions')
import array,hashlib,json,math,subprocess,sys,wave
from pathlib import Path

def check(cond,msg):
    if not cond: raise AssertionError(msg)

def run(cmd):
    return subprocess.check_output(cmd,stderr=subprocess.PIPE,timeout=45)

def measure(path,fixture):
    p=Path(path)
    probe=json.loads(run(['ffprobe','-v','error','-select_streams','v:0','-show_frames','-show_entries','frame=best_effort_timestamp_time','-of','json',str(p)]))
    vpts=[float(f['best_effort_timestamp_time']) for f in probe['frames']]
    check(len(vpts)==60,f'wrong video frame count {len(vpts)}')
    for i,pts in enumerate(vpts):check(abs(pts-i/20)<=0.00006,f'video PTS {i} {pts}')
    streams=json.loads(run(['ffprobe','-v','error','-show_streams','-of','json',str(p)]))['streams']
    vid=next((x for x in streams if x['codec_type']=='video'),None)
    aud=next((x for x in streams if x['codec_type']=='audio'),None)
    check(vid is not None and aud is not None,'missing stream')
    check(vid['codec_name']=='h264' and vid['width']==1280 and vid['height']==900 and vid['r_frame_rate']=='20/1','video format')
    check(aud['codec_name']=='aac' and aud['sample_rate']=='48000','audio format')
    check(abs(float(vid.get('start_time','0'))-float(aud.get('start_time','0')))<0.008,'AV stream start PTS differs')
    # Sample actual *decoded video pixel*, not only captions or assigned source times.
    raw=run(['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-i',str(p),'-map','0:v:0','-vf','crop=2:2:8:8','-pix_fmt','rgb24','-f','rawvideo','-an','pipe:1'])
    check(len(raw)==60*2*2*3,'actual decoded RGB count')
    ordered=[10,20,40]
    expected={10:'red',20:'green',40:'blue'}
    hits=[]
    for i in range(60):
        rgb=raw[i*12:i*12+3]
        red,green,blue=rgb
        tag='red' if red>130 and green<100 and blue<100 else 'green' if green>85 and red<100 and blue<100 else 'blue' if blue>130 and green<100 and red<100 else 'none'
        if tag!='none':hits.append((i,tag))
    check(hits==list(expected.items()),f'decoded video cue frame mismatch {hits}')
    # Decode *actual compressed audio*, account for AAC quantization/priming empirically.
    audio=run(['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-i',str(p),'-map','0:a:0','-f','s16le','-ac','1','-ar','48000','pipe:1'])
    a=array.array('h');a.frombytes(audio)
    if sys.byteorder!='little':a.byteswap()
    check(142000<=len(a)<=146000,f'unexpected AAC decoded sample count {len(a)}')
    regions=[];beg=last=None
    for i,s in enumerate(a):
        if abs(s)>1200:
            if beg is None:beg=i
            elif i-last>800:
                regions.append((beg,last+1));beg=i
            last=i
    if beg is not None:regions.append((beg,last+1))
    check(len(regions)==3,f'wrong decoded audio events {regions}')
    offsets=[start-want for (start,end),want in zip(regions,fixture['cue_start_samples'])]
    check(all(abs(x)<=300 for x in offsets),f'PCM cue sample drift {offsets}')
    check(all((end-start)>200 for start,end in regions),'missing audio pulse support')
    return {'schema':'vocal_encoded_avpts_witness.v0','status':'PASS_SYNTHETIC_PIXEL_AND_AAC_CLOCK_ONLY','raster_frames':len(vpts),'video_cues':hits,'aac_audio_cues':regions,'audio_sample_offsets':offsets,'source_cue_samples':fixture['cue_start_samples'],'pcm_sample_rate_hz':48000,'rendered_video_codec':'h264','audio_codec':'aac','science':'NOT_QUALIFIED','mp4_sha256':hashlib.sha256(p.read_bytes()).hexdigest()}

def main():
    if len(sys.argv)<4:raise SystemExit('usage: oracle.py <good.mp4> <fixture.json> <bad.mp4>...')
    fix=json.loads(Path(sys.argv[2]).read_text());m=measure(sys.argv[1],fix)
    print('PASS_ENCODED_SYNTHETIC_AV actual_H264_frames=',m['raster_frames'],' real_AAC_events=3 sample_offsets=',m['audio_sample_offsets'])
    n=0
    for path in sys.argv[3:]:
        try:measure(path,fix)
        except AssertionError:n+=1
        else:raise AssertionError('mutant falsely passed '+path)
    check(n>=3,'missing hostile samples')
    print('PASS_MUTATED_ENCODED_AV rejected=',n)
    print(json.dumps(m,sort_keys=True))

if __name__=='__main__':main()
