#!/usr/bin/env python3
"""Original pulse-only public AV calibration fixture; never a voice sample."""
import argparse,hashlib,json,struct,wave
from pathlib import Path

def make(root):
    p=Path(root);p.mkdir(parents=True,exist_ok=False)
    frames=144000
    starts=(24000,48000,96000)
    pcm=[0]*frames
    for k,start in enumerate(starts):
        for n in range(start,start+480): pcm[n]=12000
    with wave.open(str(p/'dry.wav'),'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(48000)
        w.writeframes(struct.pack('<%dh'%frames,*pcm))
    sha=hashlib.sha256((p/'dry.wav').read_bytes()).hexdigest()
    tracks=[{'id':'one','category':'human_voice','asset':'dry.wav','sha256':sha,'start_ms':0,'offset_ms':0,'duration_ms':3000,'gain_db':0,'fade_in_ms':0,'fade_out_ms':0}]
    events=[{'id':'cue_'+str(i),'track_id':'one','entity_id':'fictional_synthetic_cue','kind':'synthetic_calibration','time_ms':s//48,'position_m':[0,0,0]} for i,s in enumerate(starts)]
    manifest={'schema':'scene_audio.v1','id':'original_av_pts','classification':'PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL','duration_ms':3000,'sample_rate_hz':48000,'channels':1,'tracks':tracks,'events':events}
    (p/'scene.json').write_text(json.dumps(manifest,separators=(',',':'))+'\n')
    receipt={'schema':'vocal_encoded_avpts_fixture.v0','source_wav_sha256':sha,'sample_rate_hz':48000,'source_samples':frames,'cue_start_samples':list(starts),'video_fps_num':20,'video_fps_den':1,'expected_video_frame_indices':[10,20,40], 'science':'NOT_QUALIFIED'}
    (p/'fixture.json').write_text(json.dumps(receipt,sort_keys=True)+'\n')
    print(json.dumps(receipt,sort_keys=True))

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('out');make(a.parse_args().out)
