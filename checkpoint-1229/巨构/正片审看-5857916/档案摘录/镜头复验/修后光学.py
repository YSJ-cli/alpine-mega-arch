import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from optics import *
s = open_copy(O / '雪线巨拱_实装04.blend')
import crossing
road = crossing.setup(s)
assert crossing.check(s)
dump(D / 'C:\\Users\\83871\\Documents\\ChatGPT\\巨构\\work\\Omini接班\\镜头复验\\独立核验0.json', road)
result = setup(s)
result['test'] = check(s)
dump(D / 'C:\\Users\\83871\\Documents\\ChatGPT\\巨构\\work\\Omini接班\\镜头复验\\独立核验1.json', result)
say('PASSED')
