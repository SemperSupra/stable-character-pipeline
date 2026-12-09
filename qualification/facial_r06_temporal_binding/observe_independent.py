#!/usr/bin/env python3
"""Independent Python source-only PNG/FFmpeg/Go black-box oracle.

No imported Go functions, private sources, learned models, or actual human media.
"""
import hashlib,json,struct,subprocess,tempfile,zlib
from pathlib import Path
N=48; W=64; H=64

def png_payload(frame):
 def chunk(t,data):
  return struct.pack('>I',len(data))+t+data+struct.pack('>I',zlib.crc32(t+data)&0xffffffff)
 rows=bytearray()
 for y in range(H):
  rows.append(0)
  for x in range(W):
   rows.extend(((x*7+frame*11)%256,(y*3+frame*17)%256,(x+y+frame*19)%256))
 return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',W,H,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(rows,6))+chunk(b'IEND',b'')

def file_name(d,n):return d/f'frame_{n:03}.png'
def encode(d,video):
 subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-framerate','24','-start_number','1','-i',str(d/'frame_%03d.png'),'-frames:v',str(N),'-c:v','libx264','-preset','veryfast','-crf','27','-pix_fmt','yuv420p','-threads','1',str(video)],check=True,timeout=40)
def metadata(video):
 p=subprocess.run(['ffprobe','-v','error','-select_streams','v:0','-count_frames','-show_entries','stream=codec_name,nb_read_frames,r_frame_rate,width,height','-of','json',str(video)],check=True,capture_output=True,text=True,timeout=10)
 s=json.loads(p.stdout)['streams'][0]
 assert s['codec_name']=='h264' and s['r_frame_rate']=='24/1' and int(s['nb_read_frames'])==N
 assert s['width']==W and s['height']==H
 return s
def timeline_hash(d):
 h=hashlib.sha256()
 for i in range(1,N+1):h.update(f'{i:04d}:{hashlib.sha256(file_name(d,i).read_bytes()).hexdigest()}\n'.encode())
 return h.hexdigest()
def call(src,video):
 p=subprocess.run(['go','run','.','-frames',str(src),'-video',str(video),'-count',str(N),'-fps','24'],capture_output=True,text=True,timeout=50)
 assert p.stdout.strip(),(p.returncode,p.stderr)
 r=json.loads(p.stdout)
 assert r['source_timeline_sha256']==timeline_hash(src)
 assert r['received_video_sha256']==hashlib.sha256(video.read_bytes()).hexdigest()
 assert r['frames']==N and r['fps']==24
 return p.returncode,r
def main():
 with tempfile.TemporaryDirectory(prefix='r06-temporal-py-') as name:
  d=Path(name);src=d/'src';other=d/'other';src.mkdir();other.mkdir()
  for i in range(1,N+1):file_name(src,i).write_bytes(png_payload(i))
  for i in range(1,N+1):file_name(other,i).write_bytes(file_name(src,N+1-i).read_bytes())
  valid=d/'valid.mp4';reverse=d/'reverse.mp4'
  encode(src,valid);encode(other,reverse)
  vm,rm=metadata(valid),metadata(reverse)
  assert vm==rm,('STRUCTURAL_OBSERVER_SHOULD_NOT_IDENTIFY_REORDER',vm,rm)
  a,base=call(src,valid)
  assert a==0 and base['verdict']=='PASS_NARROW_SOURCE_TIMELINE'
  b,rev=call(src,reverse)
  assert b!=0 and rev['verdict']=='HARD_RED_OR_UNKNOWN_ENVIRONMENT'
  c,wrong=call(other,valid)
  assert c!=0 and wrong['verdict']=='HARD_RED_OR_UNKNOWN_ENVIRONMENT'
  assert base['received_video_sha256']!=rev['received_video_sha256']
  assert base['source_timeline_sha256']!=wrong['source_timeline_sha256']
  print('R06_TEMPORAL_CUSTODY_PYTHON_ORACLE_PASS',json.dumps({'actual_source_frames':N,'same_codec_fps_size_count_despite_reversal':True,'valid':base['verdict'],'reverse':rev['verdict'],'wrong_source':wrong['verdict'],'sha256_bound':True},sort_keys=True))
if __name__=='__main__':main()
