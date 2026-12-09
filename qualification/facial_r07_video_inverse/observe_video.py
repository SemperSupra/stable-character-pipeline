"""R07 source-blind visual evidence extraction from ACTUAL original synthetic H264 frames.
Fixed 256px/24fps color-camera calibration. Not a speech, anatomy, sleep or activity-truth model.
This consumer gets only the MP4, NOT the Blender .blend, event trace or producer manifest.
"""
import argparse
import hashlib
import json
from pathlib import Path
import statistics
import subprocess

W=H=256
N=48
FRAME_BYTES=W*H*3
FPS=24
HZ=48000

def decode(video):
    if video.stat().st_size>8*1024*1024: raise ValueError('VIDEO_SIZE_BUDGET')
    p=json.loads(subprocess.check_output([
        'ffprobe','-v','error','-select_streams','v:0','-count_frames',
        '-show_entries','stream=codec_name,nb_read_frames,r_frame_rate,width,height',
        '-of','json',str(video)],timeout=35))['streams'][0]
    if p.get('codec_name')!='h264' or p.get('r_frame_rate')!='24/1' or int(p.get('nb_read_frames',0))!=48 or p.get('width')!=256 or p.get('height')!=256:
        raise ValueError('UNSUPPORTED_H264_CAMERA_CLOCK')
    raw=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',str(video),'-map','0:v:0','-pix_fmt','rgb24','-f','rawvideo','-'],timeout=120)
    if len(raw)!=N*FRAME_BYTES: raise ValueError('FRAME_DECODE_LENGTH')
    return raw

def measure(raw):
    if len(raw)!=N*FRAME_BYTES: raise ValueError('INVALID_FRAME_BYTES')
    results=[];hashes=[]
    for i in range(N):
        frame=memoryview(raw)[i*FRAME_BYTES:(i+1)*FRAME_BYTES]
        hashes.append(hashlib.sha256(frame).hexdigest())
        eye=0; lips=0
        for y in range(70,133):
            for x in range(50,205):
                j=(y*W+x)*3
                r,g,b=frame[j],frame[j+1],frame[j+2]
                if b*100>g*105 and g*100>r*115 and b>70:
                    eye+=1
        for y in range(122,189):
            for x in range(75,180):
                j=(y*W+x)*3
                r,g,b=frame[j],frame[j+1],frame[j+2]
                if r*100>g*135 and r*100>b*108 and r>70:
                    lips+=1
        results.append({'frame':i+1,'sample_48khz':i*2000,
                        'iris_chroma_visible_px':eye,'lip_chroma_visible_px':lips})
    return results,len(set(hashes))

def segments(values,rule,min_length=3):
    groups=[];first=None
    for i,yes in enumerate([bool(rule(v)) for v in values]+[False]):
        if yes and first is None:first=i
        if not yes and first is not None:
            if i-first>=min_length:
                groups.append({'first_frame':first+1,'last_frame':i,
                               'first_sample':first*2000,'last_sample':(i-1)*2000})
            first=None
    return groups

def infer(raw,source_sha):
    rows,unique=measure(raw)
    blue=[r['iris_chroma_visible_px'] for r in rows]
    red=[r['lip_chroma_visible_px'] for r in rows]
    eye0=statistics.median(blue[:4]);lip0=statistics.median(red[:4])
    stats={'baseline_eye_iris_px':eye0,'baseline_lip_red_px':lip0,
           'iris_range_px':max(blue)-min(blue),
           'lip_range_px':max(red)-min(red),'unique_decoded_frames':unique}
    fail=[]
    if unique<12:fail.append('NO_INDEPENDENT_TEMPORAL_VISUAL_MOVEMENT')
    if eye0<50 or lip0<280:fail.append('NO_SOURCE_CAMERA_BASELINE_VISIBILITY')
    if stats['iris_range_px']<30:fail.append('NO_VISIBLE_EYE_TRANSITION')
    if stats['lip_range_px']<130:fail.append('NO_VISIBLE_MOUTH_REGION_CHANGE')
    mouthmin=red.index(min(red))+1
    eye_min=blue.index(min(blue))+1
    mouthmax=red.index(max(red))+1
    if not(mouthmin+4<eye_min and mouthmin+4<mouthmax):fail.append('PHASE_ORDER_UNSUPPORTED')
    if max(blue[35:])<.7*eye0:fail.append('NO_EYE_VISIBILITY_RECOVERY')
    if min(red)>.89*lip0:fail.append('NO_LIP_NARROWING_VISIBLE')
    if max(red)<1.12*lip0:fail.append('NO_LIP_EXPANSION_VISIBLE')
    events=[]
    if not fail:
        plans=[
          ('LIP_RED_REGION_NARROWS',segments(red,lambda x:x<=.89*lip0)),
          ('IRIS_COLOR_OCCLUSION',segments(blue,lambda x:x<=.55*eye0)),
          ('LIP_RED_REGION_EXPANDS',segments(red,lambda x:x>=1.12*lip0)),
          ('IRIS_COLOR_RECOVERS',segments(blue,lambda x:x>=.7*eye0)),
        ]
        for name,groups in plans:
            if name=='IRIS_COLOR_RECOVERS':
                groups=[g for g in groups if g['first_frame']>eye_min]
                selected=groups[0] if groups else None
            else:
                selected=groups[0] if groups else None
            if selected:
                events.append({'visual_event':name,'basis':'IMAGE_CHROMA_ONLY',
                               'confidence_status':'UNSCALED_UNCALIBRATED',**selected})
        if len(events)!=4:
            fail.append('MISSING_STABLE_VISUAL_EVENT_RUN')
            events=[]
    return {
      'schema':'scp.r07.source_blind_image_events.v0',
      'status':'VISUAL_FEATURES_UNCALIBRATED' if not fail else 'ABSTAIN_VISUAL_EVIDENCE_INSUFFICIENT',
      'rights':'ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC',
      'video_sha256':source_sha,
      'modality':'ACTUAL_DECODED_H264_RGB_FRAMES',
      'profile':'SINGLE_ORIGINAL_FIXED_256PX_FRONT_CAMERA_COLOR_MATERIAL',
      'fps':24,'audio_hz':48000,'frame_count':48,'observations':rows if not fail else [],
      'statistics':stats,'candidate_visual_events':events,
      'abstention_reasons':fail,
      'excluded_claims':['NO_PERSON_IDENTITY','NO_TRUE_YAWN_OR_SLEEP_DIAGNOSIS','NO_ANATOMICAL_MOUTH_OPENING',
         'NO_AUDIO_SPEECH_OR_SWALLOW_TRUTH','NO_GENERAL_CROSS_CAMERA_RECOGNITION',
         'NO_NEURAL_MODEL_OR_UNSEEN_HUMAN_HOLDOUT','NO_SEMANTIC_WAKE_INFERENCE']
    }

def main():
    p=argparse.ArgumentParser();p.add_argument('--video',required=True,type=Path);p.add_argument('--out',required=True,type=Path)
    a=p.parse_args()
    if a.out.exists() or a.out.resolve()==a.video.resolve():raise ValueError('OUTPUT_OVERWRITE_DENIED')
    media=a.video.read_bytes();observations=infer(decode(a.video),hashlib.sha256(media).hexdigest())
    a.out.write_text(json.dumps(observations,indent=2)+'\n')
    print('R07_ACTUAL_H264_SOURCE_BLIND',observations['status'],
          observations['statistics']['unique_decoded_frames'],len(observations['candidate_visual_events']))
if __name__=='__main__':main()
