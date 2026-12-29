from review import *
import shutil
for i in [7,9,10,11]:
 k=shots[i][0];shutil.copy2(A/f'V6_{k}.mp4',P/f'V7_{k}.mp4')
for i in [2,6,1,3,5,8,0,4]:
 k,start,num,_=shots[i]
 if len(sys.argv)>1 and k not in sys.argv[1:]:continue
 camera(k);movie(k,start,num)
 print('done',k,flush=True)
