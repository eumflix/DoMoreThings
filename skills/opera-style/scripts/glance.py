import cv2, numpy as np, json, sys
names=sys.argv[1:] or ['ch_violetta_a_key','ch_violetta_b_key','ch_alfredo','ch_flora_key','ch_gaston','ch_annina_key','ch_germont','ch_violetta_sick']
def glance(p):
    im=cv2.imread(p,cv2.IMREAD_UNCHANGED)
    a=im[...,3]; ys,xs=np.nonzero(a>200)
    y0,y1=ys.min(),ys.max(); H=y1-y0
    hd=im[y0:y0+int(H*0.24)]
    rgb=hd[...,:3].astype(int); al=hd[...,3]>200
    gray=rgb.mean(2)
    white=((rgb.min(2)>205)&al).astype(np.uint8)
    white=cv2.morphologyEx(white,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
    n,lab,st,cen=cv2.connectedComponentsWithStats(white,8)
    res=[]
    for i in range(1,n):
        x,y,w,h,ar=st[i]
        if ar<60 or ar>3000 or w<8 or h<6: continue
        sub=(gray[y:y+h,x:x+w]<105)&al[y:y+h,x:x+w]
        if sub.sum()<ar*0.15: continue
        iy,ix=np.nonzero(sub)
        res.append((ix.mean()-(w-1)/2)/w)
    return res
out={}
for n in names:
    row=[]
    for i in range(1,7):
        r=glance(f'assets/spr/{n}/{i:02d}.png')
        v=float(np.mean(r)) if r else None
        row.append((None if v is None else round(v,2),len(r)))
        out[f'{n}/{i}']=v
    print(n,row)
json.dump(out,open('assets/glance.json','w'))

