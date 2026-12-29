import json,subprocess as sp
v=next(t for t in json.load(open("play.json",encoding="utf8"))["data"]["dash"]["video"] if t['codecs'].startswith('avc') )
res=sp.run(['ffmpeg','-loglevel','error','-y','-user_agent','Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36','-referer','https://www.bilibili.com/video/BV1TdSYzmEMX/','-i',v['baseUrl'],'-an','-vf','fps=6','-c:v','libx264','-crf','17','-preset','veryfast','ref-motion.mp4'],capture_output=True,timeout=65)
print('Reference',res.returncode,[l[:70] for l in res.stderr.decode(errors='ignore').splitlines() if 'http' not in l][:4])
