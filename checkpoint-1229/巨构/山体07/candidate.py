from alpine import *
q=[]
for a in [62,71,78,88]:
 args={'angle':a,'cx':-682,'cy':2450,'top':591,'scale':.44,'hs':.415}
 for f in [193,210,228]:
  im=prev(args,f,W=560);cv2.putText(im,str(a)+' '+str(f),(14,25),0,.6,230,1,16);q.append(im)
Image.fromarray(np.block([q[i:i+3] for i in range(0,12,3)])).save(r/'sample.jpg',quality=92)
