#!/usr/bin/env python3
"""Independent original-source authority separation across R16-A and R16-B.
This deliberately emits HOLD, not a fictional cross-source same-take admission.
"""
if not __debug__: raise RuntimeError('optimized Python disabled R17 provenance assertions')
import copy,hashlib,json,sys
from pathlib import Path
R02_JSON_SHA='c610b197e8a4e7c1968c17aa20a704e149153fc9b7e16c370fd7e7945e2afb7a'
R02_DESCRIPTOR_SHA='9307b58c4c646f8b3e363b5a0f76b1de72963dc136871ee38021515c60cdf149'
WAV_HASHES=('2e38e413a365014c9ea12954ba42a46d7567f63b073486dfc304899f6997f5de',
'f9228fe899e756c1f43e7938039d2323f32ef59d246cbe569c6f47f635d05bd6',
'c380d7bfe70de6cc53cca13bf05fcbfd50c766a399101a77259b8a4b64b2adb8')

def check(ok,label):
    if not ok:raise AssertionError('R17_SOURCE_CUSTODY_HOLD:'+label)

def inspect(source, multi, source_bytes):
    check(hashlib.sha256(source_bytes).hexdigest()==R02_JSON_SHA,'original_R02_fixture_bytes')
    check(source['rights']=='ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC' and source['schema']=='scp.face_activity_evidence.v0','R02_authority')
    check(source['source_sha256']==R02_DESCRIPTOR_SHA and source['actor']=='fictional_actor_a','R02_source_revision')
    check(type(source['audio_hz']) is int and source['audio_hz']==48000 and type(source['duration_samples']) is int and source['duration_samples']==96000,'R02_PCM_clock')
    check(multi['rights']=='ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC' and multi['schema']=='vocal_r16_three_actor_source.v0','R16B_source_rights')
    check(type(multi['clock_hz']) is int and multi['clock_hz']==48000 and type(multi['scene_samples']) is int and multi['scene_samples']==144000,'R16B_PCM_clock')
    origins=sorted([row['sample'] for row in source['observations'] if row['origin']=='source_annotated' and row['modality']=='video'])
    check(origins==[0,12000,24000,42000,52000,70000] and all(type(v) is int for v in origins),'R02_annotated_video_cues')
    stems=multi['sources'];check(len(stems)==3,'distinct_stem_count')
    check([x['actor'] for x in stems]==['alpha','beta','gamma'],'R16B_actors')
    check(tuple(x['sha256'] for x in stems)==WAV_HASHES,'R16B_source_DIGESTS')
    check([(x['global_start_sample'],x['cue_local_sample']) for x in stems]==[(0,24000),(48000,0),(96000,0)],'R16B_local_clocks')
    check(all(type(x['global_start_sample']) is int and type(x['cue_local_sample']) is int for x in stems),'R16B_numeric_types')
    check(not ({source['actor']} & {x['actor'] for x in stems}),'actors_disjoint')
    check(source['source_sha256'] not in WAV_HASHES,'source_descriptor_is_not_PCM')
    cues=[x['global_start_sample']+x['cue_local_sample'] for x in stems]
    check(cues==[24000,48000,96000],'actual_PCM_cue_clocks')
    overlap=sorted(set(origins)&set(cues));check(overlap==[24000],'temporal_overlap_fixture')
    return {'schema':'vocal_r17_source_family_admission.v0','status':'HOLD_DIFFERENT_SOURCE_TAKES','classification':'PUBLIC_SYNTHETIC_CANDIDATE_NOT_FINAL','r02_source_fixture_sha256':R02_JSON_SHA,'r02_descriptor_sha256':R02_DESCRIPTOR_SHA,'synthetic_wav_sha256':list(WAV_HASHES),'r02_actor':'fictional_actor_a','r16b_actors':[x['actor'] for x in stems],'coincident_sample_indices':overlap,'same_pcm_clock':True,'interchangeability':'REJECTED','biological_and_physical_evidence':'NOT_QUALIFIED'}

def main():
    if len(sys.argv)!=3:raise SystemExit('usage: verify.py <pinned-original-r02.json> <r16b-frozen-sources.json>')
    original=Path(sys.argv[1]).read_bytes();source=json.loads(original);multi=json.loads(Path(sys.argv[2]).read_text())
    result=inspect(source,multi,original)
    negatives=[('actor_spoof',lambda s,m:s.__setitem__('actor','alpha')),
               ('source_digest_spoof',lambda s,m:m['sources'][0].__setitem__('sha256',R02_DESCRIPTOR_SHA)),
               ('clock_rate_float',lambda s,m:m.__setitem__('clock_hz',48000.0)),
               ('private_custody_forgery',lambda s,m:m.__setitem__('rights','PRIVATE_FINAL_CHARACTER_VOICE')),
               ('coincident_time_as_claim',lambda s,m:m['sources'][0].__setitem__('actor','fictional_actor_a'))]
    rejected=0
    for name,change in negatives:
        sc=copy.deepcopy(source);mc=copy.deepcopy(multi);change(sc,mc)
        try:inspect(sc,mc,original)
        except AssertionError:rejected+=1
        else:raise AssertionError('R17_MUTANT_FALSE_ACCEPT:'+name)
    check(rejected==len(negatives),'incomplete_negatives')
    result['mutation_negatives_rejected']=rejected
    print('PASS_R17_SOURCE_FAMILY_SEPARATION',json.dumps(result,sort_keys=True))

if __name__=='__main__':main()
