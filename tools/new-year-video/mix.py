# голос поверх музыки: python3 mix.py <голос.wav 48к моно> <музыка.wav> <выход.wav> [язык]
import sys,numpy as np
from scipy.io import wavfile
from scipy.signal import butter,sosfiltfilt,fftconvolve
SR=48000
rd=lambda f:wavfile.read(f)[1].astype(float)/32768
v,m=rd(sys.argv[1]),rd(sys.argv[2]);L=len(m)
# at — с какой секунды ролика звучит каждая фраза, pause — до скольких секунд сжать паузу внутри фразы, gain — громкость голоса, duck — насколько приглушить музыку (дБ), mid — ослабление речевой полосы в музыке
CFG={'ru':dict(at=(4.72,8.32,12.48),pause=9,gain=0,duck=9.5,mid=.45),
     'en':dict(at=(4.72,8.05,12.48),pause=.14,gain=.3,duck=9.5,mid=.45),
     'uz':dict(at=(4.50,8.25,12.48),pause=9,gain=1.2,duck=11,mid=.58)}
C=CFG[sys.argv[4] if len(sys.argv)>4 else 'ru'];AT=C['at']
def tighten(s):  # укорачиваем самую длинную паузу внутри фразы
    n=480;e=np.array([np.sqrt((s[i:i+n]**2).mean()) for i in range(0,len(s)-n,n)]);on=np.where(e>.03*e.max())[0]
    k=int(np.argmax(np.diff(on)));a,b=(on[k]+1)*n,on[k+1]*n;cut=(b-a)-int(C['pause']*SR)
    if cut<=0: return s
    m=(a+b-cut)//2;f=int(.01*SR);w=np.linspace(0,1,f);x=s[m:m+f]*(1-w)+s[m+cut:m+cut+f]*w;print('пауза внутри фразы %.2f → %.2f с'%((b-a)/SR,C['pause']));return np.concatenate([s[:m],x,s[m+cut+f:]])
def phrases(v):  # режем запись на три фразы по двум самым длинным паузам
    n=480;e=np.array([np.sqrt((v[i:i+n]**2).mean()) for i in range(0,len(v)-n,n)]);on=np.where(e>.012*max(1,e.max()/.2))[0];s0,s1=on[0],on[-1]+1
    gaps=sorted(sorted(((on[k+1]-on[k],on[k],on[k+1]) for k in range(len(on)-1)),reverse=True)[:2],key=lambda g:g[1])
    ed=[s0,gaps[0][1]+1,gaps[0][2],gaps[1][1]+1,gaps[1][2],s1]
    return [(max(0,ed[2*k]*.01-.05),min(len(v)/SR,ed[2*k+1]*.01+.22),AT[k]) for k in range(3)]
PH=phrases(v);print('фразы в записи',[(round(a,2),round(b,2)) for a,b,_ in PH])
v=sosfiltfilt(butter(2,85,'high',fs=SR,output='sos'),v)
v=v+.35*sosfiltfilt(butter(1,[2500,6500],'band',fs=SR,output='sos'),v)  # разборчивость
env=np.sqrt(fftconvolve(v**2,np.ones(1440)/1440,'same').clip(0))+1e-5   # мягкая компрессия 2.2:1 выше −22 дБ
g=np.minimum(1,(env/10**(-22/20))**(1/2.2-1));v=v*g
out=np.zeros(L);duck=np.zeros(L)
rms=lambda x:np.sqrt((x[np.abs(x)>.01]**2).mean())
DUR=[]
for a,b,t in PH:
    s=tighten(v[int(a*SR):int(b*SR)].copy());b=a+len(s)/SR;DUR.append((a,b,t));s*=.13/rms(s)*10**(C['gain']/20);n=int(.02*SR);s[:n]*=np.linspace(0,1,n);s[-3*n:]*=np.linspace(1,0,3*n)
    i=int(t*SR);out[i:i+len(s)]+=s
    T=np.arange(L)/SR;e=t+(b-a)-.22;duck=np.maximum(duck,np.clip((T-(t-.22))/.22,0,1)*np.clip((e+.45-T)/.45,0,1));print('фраза',round(t,2),'→',round(e,2))
duck=duck*duck*(3-2*duck)
rng=np.random.default_rng(5);k=int(1.1*SR);ir=np.stack([rng.normal(size=k)*np.exp(-np.arange(k)/SR*6) for _ in(0,1)],1);ir/=np.sqrt((ir**2).sum(0))
wet=np.stack([fftconvolve(sosfiltfilt(butter(2,[300,5000],'band',fs=SR,output='sos'),out),ir[:,c])[:L] for c in(0,1)],1)
# в области речи музыку прижимаем сильнее, низ и верх оставляем живыми
mid=np.stack([sosfiltfilt(butter(2,[350,4200],'band',fs=SR,output='sos'),m[:,c]) for c in(0,1)],1)
mus=(m-mid*(duck*C['mid'])[:,None])*(10**(-C['duck']*duck/20))[:,None]
x=mus+out[:,None]+wet*.10
q=duck>.99;db=lambda a:20*np.log10(np.sqrt((a[q]**2).mean()));
for a,b,t in DUR:
    q=np.zeros(L,bool);q[int(t*SR):int((t+b-a-.25)*SR)]=True;bp=lambda z:sosfiltfilt(butter(2,[300,4000],'band',fs=SR,output='sos'),z,axis=0);print('фраза с %.2f с: голос громче музыки на %.1f дБ (в полосе речи %.1f)'%(t,db(out)-db(mus),db(bp(out))-db(bp(mus))))
pk=np.abs(x).max();x=np.tanh(x*1.05)/np.tanh(max(pk*1.05,1))*.85
wavfile.write(sys.argv[3],SR,(x*32767).astype('int16'))
