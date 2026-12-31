# Quadros intermediários só onde a câmera anda rápido. Nome = posição u em décimos de milésimo.
import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
def extras(N=56):
    out=[]
    for i in range(N-1):
        x=((i+.5)/(N-1))*3; t=x-int(x); s=30*t*t*(1-t)*(1-t); k=2 if s>1.3 else 1 if s>.5 else 0
        out+=[(i+(j+1)/(k+1))/(N-1) for j in range(k)]
    return out
if __name__=='__main__':
    from scenes import *
    k,n,out=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3]; reset(); film(mats(),0)
    for u in extras()[k::n]:
        f=f'{out}/x{round(u*10000):05d}.png'
        if os.path.exists(f): continue
        filmcam(u); render(f,1280,800,40,alpha=True,threads=1,exposure=.25); print('OK',u,flush=True)
