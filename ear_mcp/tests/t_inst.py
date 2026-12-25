"""기악 음정 시험: 악기 배음을 흉내 낸 합성음(답을 앎). 진짜 녹음이 아니므로 실제 연주에서는 이보다 낮을 수 있다."""
import numpy as np,librosa
from concurrent.futures import ProcessPoolExecutor
sr=22050
I={"플루트":((1,.35,.1,.04),0,0,[72,76,79,84,88,91]),"바이올린":((1,.8,.6,.5,.4,.3,.25,.2),25,0,[55,62,69,76,81,88]),
"클라리넷":((1,.05,.7,.05,.4,.04,.2),0,0,[50,57,62,69,74,81]),"트럼펫":((.6,1,.9,.7,.5,.35,.2),0,0,[58,62,65,70,74,77]),
"첼로":((.6,1,.8,.6,.4,.3,.2),20,0,[36,43,50,55,62,67]),"피아노 단선율":((1,.6,.35,.2,.12,.08),0,3,[36,48,60,67,76,88])}
def tone(m,h,vib,dec,n,det):
    t=np.arange(n)/sr; c=det+vib*np.sin(2*np.pi*5.5*t); f=librosa.midi_to_hz(m+c/100); p=2*np.pi*np.cumsum(f)/sr
    y=sum(a*np.sin((i+1)*p)*(f*(i+1)<sr/2) for i,a in enumerate(h))
    return y*np.minimum(1,np.minimum(t/.02,(n/sr-t)/.03))*np.exp(-dec*t)
def one(k):
    h,v,d,M=I[k]; n=int(.8*sr); rng=np.random.default_rng(1); D=rng.integers(-30,31,len(M))
    y=np.concatenate([tone(m,h,v,d,n,c) for m,c in zip(M,D)]); y=y/abs(y).max()+rng.normal(0,.003,len(y))
    p,_,_=librosa.pyin(y,fmin=55,fmax=2200,sr=sr,hop_length=441,frame_length=2048 if min(M)>45 else 4096,resolution=.05)
    r=[]
    for i,(m,c) in enumerate(zip(M,D)):
        q=p[int((i*.8+.12)*50):int((i*.8+.68)*50)]; q=q[~np.isnan(q)]
        r.append((100*(librosa.hz_to_midi(np.median(q))-m)-c) if len(q)>5 else None)
    ok=[x for x in r if x is not None and abs(x)<50]
    return f"{k:9} 음이름 맞음 {len(ok)}/{len(M)} | 음정(센트) 오차 최대 {max(map(abs,ok)):.1f}" + (f" | 틀림: {[librosa.midi_to_note(m) for m,x in zip(M,r) if x is None or abs(x)>=50]}" if len(ok)<len(M) else "")
if __name__=="__main__":
    with ProcessPoolExecutor(2) as x: print("\n".join(x.map(one,I)))
    # 여러 음이 함께: 화음의 음이름 3개를 맞히는가 (옥타브 구분 없음)
    T={"C":(48,60,64,67),"Am":(45,60,64,69),"F":(41,60,65,69),"G":(43,59,62,67),"Dm":(50,57,62,65),"E":(40,56,59,64)}; good=0
    for nme,ms in T.items():
        y=sum(tone(m,I["바이올린"][0],15,0,int(1.5*sr),0) for m in ms); c=librosa.feature.chroma_cqt(y=y,sr=sr).mean(1)
        good+=set(np.argsort(c)[-3:])=={m%12 for m in ms}
    print(f"현악 합주 화음: 구성음 정확 {good}/{len(T)}")
