# Papel de parede original usado nas telas: dobras de luz, petróleo -> âmbar
import numpy as np, sys
from PIL import Image
def make(w,h,seed,path):
    rng=np.random.default_rng(seed); x=np.linspace(0,1,w)[None,:]; y=np.linspace(0,1,h)[:,None]
    img=np.ones((h,w,3))*np.array([.010,.030,.027])
    glow=np.exp(-((y-.30)/.34)**2)*np.exp(-((x-.66)/.42)**2)
    img+=glow[...,None]*np.array([1.0,.40,.10])*.95
    img+=(np.exp(-((y-.30)/.13)**2)*np.exp(-((x-.68)/.17)**2))[...,None]*np.array([1,.72,.38])*.9
    n=7
    for i in range(n):
        t=i/(n-1); base=.30+.66*t**.9
        a=rng.uniform(.05,.12)*(1-.3*t); p=rng.uniform(0,6.28); f=rng.uniform(.7,1.25)
        ridge=base+a*np.sin(2*np.pi*f*x+p)+.03*np.sin(2*np.pi*f*2.3*x+p*1.7)
        d=y-ridge; m=1/(1+np.exp(-d*h/1.1))
        edge=np.exp(-np.clip(d,0,1)/(.018+.03*t)); body=np.exp(-np.clip(d,0,1)/(.20))
        warm=np.exp(-((x-.66)/(.34+.12*t))**2)*(1-.72*t)
        col=np.array([.012,.040,.036])[None,None]*(1-.45*t)+body[...,None]*np.array([.03,.085,.075])*(1-.5*t)
        col=col+(edge*warm)[...,None]*np.array([1,.46,.14])*1.1+(edge*(1-warm))[...,None]*np.array([.05,.13,.115])*.9
        col=col+(body*warm)[...,None]*np.array([.55,.17,.04])*.55
        img=img*(1-m[...,None])+col*m[...,None]
    img=np.clip(img,0,1)**(1.28/2.2)+rng.normal(0,.004,(h,w,1))
    Image.fromarray((np.clip(img,0,1)*255).astype('uint8')).save(path)
if __name__=='__main__':
    make(1920,1080,4,sys.argv[1]+'/wall-wide.png'); make(900,1900,9,sys.argv[1]+'/wall-tall.png')
