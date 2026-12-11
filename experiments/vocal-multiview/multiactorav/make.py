#!/usr/bin/env python3
"""Original disposable synthetic multi-actor PCM16 scene, not voice or biology."""
if not __debug__: raise RuntimeError('optimized Python disabled source integrity gates')
import argparse,hashlib,json,math,struct,wave
from pathlib import Path
RATE=48000
PUBLIC='PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL'
RIGHTS='ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC'
PROFILES=(('alpha','human_voice',144000,0,24000,14000,10),
          ('beta','robot_voice',96000,48000,0,9000,42),
          ('gamma','alien_voice',48000,96000,0,5500,74))

def create(root:Path, frozen_path:Path):
    frozen=json.loads(frozen_path.read_text())
    assert frozen['schema']=='vocal_r16_three_actor_source.v0' and frozen['rights']==RIGHTS
    assert frozen['clock_hz']==RATE and frozen['scene_samples']==144000
    assert len(frozen['sources'])==len(PROFILES)
    root.mkdir(parents=True,exist_ok=False)
    tracks=[]; events=[]; observed=[]
    for (actor,category,count,start,local,amplitude,x), src in zip(PROFILES,frozen['sources']):
        assert src['actor']==actor and src['category']==category
        assert (src['samples'],src['global_start_sample'],src['cue_local_sample'],src['amplitude'],src['visual_lane_x'])==(count,start,local,amplitude,x)
        pcm=bytearray(count*2)
        for i in range(local,local+480):struct.pack_into('<h',pcm,2*i,amplitude)
        filename=actor+'.wav'
        with wave.open(str(root/filename),'wb') as w:
            w.setparams((1,2,RATE,count,'NONE','not compressed'))
            w.writeframes(pcm)
        actual=hashlib.sha256((root/filename).read_bytes()).hexdigest()
        assert actual==src['sha256'],('source SHA mismatch',actor,actual)
        tracks.append({'id':actor,'category':category,'asset':filename,'sha256':actual,
                       'start_ms':start//48,'offset_ms':0,'duration_ms':count//48,
                       'gain_db':0,'fade_in_ms':0,'fade_out_ms':0})
        events.append({'id':'cue_'+actor,'track_id':actor,'entity_id':actor,
                       'kind':'original_synthetic_marker','time_ms':(start+local)//48,'position_m':[0,0,0]})
        observed.append({'actor':actor,'sha256':actual,'global_cue_sample':start+local,
                         'visual_lane_x':x,'amplitude':amplitude,'start_sample':start,'duration_samples':count})
    manifest={'schema':'scene_audio.v1','id':'r16_three_actor_audio_video',
              'classification':PUBLIC,'duration_ms':3000,'sample_rate_hz':RATE,'channels':1,'tracks':tracks,'events':events}
    (root/'scene.json').write_text(json.dumps(manifest,separators=(',',':'))+'\n')
    (root/'witness.json').write_text(json.dumps({'schema':'vocal_r16_multi_actor_av.v0','status':'SYNTHETIC_PENDING_NATIVE_MIX',
                            'classification':PUBLIC,'rights':RIGHTS,'fps_num':20,'fps_den':1,'scene_samples':144000,
                            'sources':observed,'frozen_sha256':hashlib.sha256(frozen_path.read_bytes()).hexdigest()},sort_keys=True)+'\n')
    print('PASS_R16B_ORIGINAL_SOURCES',json.dumps(observed,sort_keys=True))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('out');parser.add_argument('frozen');a=parser.parse_args()
    create(Path(a.out),Path(a.frozen))
