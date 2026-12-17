"""从解码结果查尺寸、帧率、音轨以及完全相同的帧。"""
from pathlib import Path
from fractions import Fraction
import argparse,json,subprocess
def check(path,rate,n):
 data=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(path)]))
 st=data['streams'];assert len(st)==1 and st[0]['codec_type']=='video','不应有音轨或第二个视频流'
 v=st[0];assert (v['width'],v['height'],v['codec_name'])==(2560,1440,'h264')
 assert Fraction(v['avg_frame_rate'])==rate and int(v['nb_frames'])==n
 digest=subprocess.check_output(['ffmpeg','-hide_banner','-loglevel','error','-threads','2','-i',str(path),'-map','0:v:0','-threads','1','-f','framemd5','-']).decode()
 hashes=[l.rsplit(',',1)[1].strip() for l in digest.splitlines() if l and not l.startswith('#')]
 assert len(hashes)==n and len(set(hashes))>=n*0.98,'画面帧不足或重复帧过多'
 return {'文件':path.name,'宽':v['width'],'高':v['height'],'帧率':rate,'解码帧数':len(hashes),'不同画面':len(set(hashes)),'音轨':0}
if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dir',type=Path,default=Path(__file__).resolve().parent);a=parser.parse_args()
 for path,fps,n in [('电机剖面与转速控制.mp4',24,480),('电流与转速原生回放.mp4',50,251)]:
  print(json.dumps(check(a.dir/path,fps,n),ensure_ascii=False))
