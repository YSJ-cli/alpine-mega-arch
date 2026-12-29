from pathlib import Path
p=Path('deliver.py')
s=Path('../贴壁气流-V5/deliver.py').read_text(encoding='utf8').replace('V5','V6')
s=s[:s.index("res=[combine")]+"""res=[combine('雪雾V6_塔身与全景_原速联看',[2,6,1,3,5,8]),combine('雪线巨拱_全景雪雾V6_十二镜',seq)]
(P/'decode.json').write_text(json.dumps(res))
"""
p.write_text(s,encoding='utf8')

