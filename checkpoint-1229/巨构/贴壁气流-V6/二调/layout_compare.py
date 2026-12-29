from pathlib import Path
s=Path('compare.py').read_text(encoding='utf8')
s=s.replace("out=DST/'雪雾V6_塔腰与全景_同帧动态对比.mp4'","""import sys
prev='V5' if 'v5' in sys.argv else 'V6'
out=DST/(prev+'_与_V6B_移位同帧对比.mp4')""")
s=s.replace("overview=sid in (5,6,8)","overview=True").replace("a=source(B/f'V5_{k}.mp4')","a=source((B if prev=='V5' else A)/f'{prev}_{k}.mp4')")
s=s.replace("('V5','原版'),('V6','塔身减雾')","(prev,'原版' if prev=='V5' else '首版'),('V6B','分散版')").replace("l+66,24","l+93,24")
s=s.replace("(2,324,43)","(2,324,90)").replace("(1,275,22)","(1,275,224)").replace("(3,490,101)","(3,490,269)").replace("f'pair-{k}.jpg'","f'pair-{prev}-{k}.jpg'")
Path('sync.py').write_text(s,encoding='utf8')
s=Path('board.py').read_text(encoding='utf8')
s=s.replace("['V5    /    原版','V6    /    塔身减雾']","['V6    /    首版','V6B    /    分散版']").replace("enumerate([B,P])","enumerate([A,P])")
s=s[:s.index('make([(2,')] + """make([(2,752,None,None),(6,752,None,None),(1,800,None,None),(3,800,None,None)],'V6_与_V6B_同帧图.jpg')
make([(9,752,None,None),(10,62,None,None),(11,87,None,None)],'近景复核.jpg')
"""
Path('board2.py').write_text(s,encoding='utf8')

