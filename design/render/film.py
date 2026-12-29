import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from scenes import *
k,n,N,out=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]; reset(); film(mats(),0)
for i in range(k,N,n):
    f=f'{out}/{i:03d}.png'
    if os.path.exists(f): continue
    filmcam(i/(N-1)); render(f,1280,800,40,alpha=True,threads=1,exposure=.25); print('OK',i,flush=True)
