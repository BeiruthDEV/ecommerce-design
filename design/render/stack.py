# Camadas isométricas da pilha. Uma luz só; cada camada sai "livre" e "em contato" (com sombra real das de cima)
import sys,os,math,time,json; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from lib import *
WARM=(1,.46,.16); COOL=(.80,1,.95); PX=20
L=[('monitor',lambda m:monitor(m,lying=True),0,(76,54),9,0),('notebook',lambda m:laptop(m,0,False),19.0,(46,28),1,5),('teclado',lambda m:keyboard(m,False),21.4,(46,28),1,-10),('smartphone',lambda m:phone(m),24.4,(20,14),.5,26),('headset',lambda m:headset(m),25.7,(30,30),8.4,-16)]
V=Vector((-60,-110,75)).normalized()
if __name__=='__main__':
    n,mode,out,scale,smp,th=sys.argv[1],sys.argv[2],sys.argv[3],float(sys.argv[4]),int(sys.argv[5]),int(sys.argv[6]); t=time.time(); reset(); mm=mats()
    i=[l[0] for l in L].index(n); cz=0
    for j,(k,f,z,fr,zc,yaw) in enumerate(L):
        if j==i or (mode in('contact','show') and j>i) or (n=='all'): 
            before=set(bpy.data.objects); o=f(mm); o.rotation_euler=(0,0,math.radians(yaw)); o.location=(0,0,z-L[i][2])
            if j!=i:
                for x in set(bpy.data.objects)-before: x.visible_camera=False
    (w,h),zc=L[i][3],L[i][4]
    if n=='monitor' and mode=='show':
        (w,h),zc=(76,76),20
        for x in bpy.data.objects: x.visible_camera=x.visible_camera or x.type!='LIGHT'
    world((.45,.62,.58),.16)
    area('key',(-80,-40,120),(0,0,8),60,52000,COOL); area('rim',(110,40,46),(0,0,8),18,110000,WARM,60); area('back',(-60,120,60),(0,0,8),40,34000,COOL,80); card(130,7000 if n=='monitor' else 42000,z=4); area('low',(10,-140,-30),(0,0,4),60,9000,WARM)
    camera(V*400+Vector((0,0,zc)),(0,0,zc),ortho=max(w,h)); render(out,int(w*PX*scale),int(h*PX*scale),smp,alpha=True,threads=th,exposure=.2); print('OK',n,mode,round(time.time()-t,1))
