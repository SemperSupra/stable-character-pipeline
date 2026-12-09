"""Independent source-truth scoring of R07 real video observation.
Never imported by the RGB inverse job. Held original control data are not media input.
"""
import argparse
import hashlib
import json
from pathlib import Path
import math
import statistics

def pearson(a,b):
 if len(a)!=len(b) or len(a)<3:raise ValueError('CLOCK_DRIFT')
 am=statistics.mean(a);bm=statistics.mean(b)
 den=math.sqrt(sum((x-am)**2 for x in a)*sum((y-bm)**2 for y in b))
 if den<1e-8:raise ValueError('NON_IDENTIFIABLE_SIGNAL')
 return sum((x-am)*(y-bm) for x,y in zip(a,b))/den

def score(actor,video,observations,manifest):
 o=json.loads(Path(observations).read_text());m=json.loads(Path(manifest).read_text())
 raw=Path(video).read_bytes();sha=hashlib.sha256(raw).hexdigest()
 assert o['video_sha256']==sha and o['schema']=='scp.r07.source_blind_image_events.v0'
 assert o['status']=='VISUAL_FEATURES_UNCALIBRATED' and not o['abstention_reasons']
 assert o['rights']=='ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC'
 assert o['modality']=='ACTUAL_DECODED_H264_RGB_FRAMES' and o['profile']=='SINGLE_ORIGINAL_FIXED_256PX_FRONT_CAMERA_COLOR_MATERIAL'
 assert len(o['observations'])==48 and o['fps']==24 and o['audio_hz']==48000
 assert m['schema']=='scp.r06.original_pout_yawn_wake_native.v0' and m['actor']==actor
 assert m['rights']==o['rights'] and m['activity']=='pout_drowsy_yawn_wake'
 assert m['script_source_sha256']==hashlib.sha256(b'r06-native-pout-drowsy-yawn-wake-source-v1\n').hexdigest()
 assert len(m['source_pose_trace'])==48
 for i,(r,t) in enumerate(zip(o['observations'],m['source_pose_trace'])):
  assert r['frame']==t['frame']==i+1 and r['sample_48khz']==t['source_sample']==i*2000
 assert set(o['excluded_claims'])>={'NO_TRUE_YAWN_OR_SLEEP_DIAGNOSIS','NO_ANATOMICAL_MOUTH_OPENING','NO_SEMANTIC_WAKE_INFERENCE'}
 blue=[r['iris_chroma_visible_px'] for r in o['observations']]
 red=[r['lip_chroma_visible_px'] for r in o['observations']]
 truth=m['source_pose_trace']
 corr={
  'pout_vs_red_pixels':pearson([t['pout_weight'] for t in truth],red),
  'drowsy_vs_iris_pixels':pearson([t['drowsy_proxy'] for t in truth],blue),
  'yawn_proxy_vs_red_pixels':pearson([t['yawn_proxy'] for t in truth],red)
 }
 assert corr['pout_vs_red_pixels']<-.55 and corr['drowsy_vs_iris_pixels']<-.90 and corr['yawn_proxy_vs_red_pixels']>.77,corr
 events={e['visual_event']:e for e in o['candidate_visual_events']}
 mapping={'LIP_RED_REGION_NARROWS':'pout_weight',
          'IRIS_COLOR_OCCLUSION':'drowsy_proxy',
          'LIP_RED_REGION_EXPANDS':'yawn_proxy'}
 assert len(events)==4 and 'IRIS_COLOR_RECOVERS' in events
 masks={}
 for name,col in mapping.items():
  prediction=set(range(events[name]['first_frame'],events[name]['last_frame']+1))
  target={t['frame'] for t in truth if t[col]>=.5}
  overlap=len(prediction & target)
  iou=overlap/len(prediction|target)
  assert iou>=.70,(actor,name,iou)
  masks[name]=round(iou,6)
 assert events['IRIS_COLOR_RECOVERS']['first_frame']>events['IRIS_COLOR_OCCLUSION']['last_frame']
 return {'actor':actor,'source_video_sha256':sha,
         'source_truth_sha256':hashlib.sha256(Path(manifest).read_bytes()).hexdigest(),
         'observer_sha256':hashlib.sha256(Path(observations).read_bytes()).hexdigest(),
         'morphology_source_head_vertices':m['head_mesh_vertices'],
         'observed_frame_uniques':o['statistics']['unique_decoded_frames'],
         'hidden_curve_vs_visible_pixels_pearson':{k:round(v,6) for k,v in corr.items()},
         'thresholded_positive_event_iou':masks,
         'observed_event_first_frames':{k:v['first_frame'] for k,v in events.items()},
         'source_curve_samples':{k:[float(t[k]) for t in truth] for k in ('pout_weight','drowsy_proxy','yawn_proxy')}}

def main():
 p=argparse.ArgumentParser()
 p.add_argument('--root',required=True,type=Path);p.add_argument('--out',required=True,type=Path)
 a=p.parse_args()
 if a.out.exists():raise ValueError('OUTPUT_OVERWRITE_DENIED')
 results=[]
 for actor in ('lumen','morrow'):
  obs=a.root/f'{actor}_observations.json'
  vid=a.root/f'{actor}.mp4'
  man=a.root/f'{actor}_manifest.json'
  results.append(score(actor,vid,obs,man))
 assert results[0]['morphology_source_head_vertices']!=results[1]['morphology_source_head_vertices']
 for key in ('pout_weight','drowsy_proxy','yawn_proxy'):
  assert results[0]['source_curve_samples'][key]==results[1]['source_curve_samples'][key],'PRODUCER_RETUNED'
 for name in ('LIP_RED_REGION_NARROWS','IRIS_COLOR_OCCLUSION','LIP_RED_REGION_EXPANDS','IRIS_COLOR_RECOVERS'):
  assert abs(results[0]['observed_event_first_frames'][name]-results[1]['observed_event_first_frames'][name])<=2,(name,results)
 for r in results:del r['source_curve_samples']
 out={'schema':'scp.r07.two_actor_video_inverse_independent_source_oracle.v0',
      'status':'PASS_NARROW_DEVELOPMENT_EXPOSED_RGB_ONLY',
      'source_original_public_run_id':48316313753,
      'rights':'ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC','original_source_frozen':True,
      'two_distinct_morphologies_with_unchanged_observer':True,
      'results':results,
      'unverified':['NOT_A_BLINDED_INDEPENDENT_HUMAN_HOLDOUT','NOT_TRUE_YAWN_OR_SLEEP_PERCEPTION',
                    'NO_ANATOMY_MOUTH_APERTURE_OR_SKIN_CONTACT','NO_GENERAL_CROSS_CAMERA_RECOGNITION',
                    'NO_PHYSIOLOGICAL_SPEECH_OR_AUDIO','NO_TRAINED_MODEL']}
 a.out.write_text(json.dumps(out,indent=2)+'\n')
 print('R07_INDEPENDENT_TWO_MORPH_REAL_VIDEO_PASS',[(x['actor'],x['thresholded_positive_event_iou']) for x in results])

if __name__=='__main__':main()
