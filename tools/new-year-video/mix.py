# голос поверх музыки: python3 mix.py <голос.wav 48к моно> <музыка.wav> <выход.wav>
import sys,numpy as np
from scipy.io import wavfile
from scipy.signal import butter,sosfiltfilt,fftconvolve
SR=48000
rd=lambda f:wavfile.read(f)[1].astype(float)/32768
v,m=rd(sys.argv[1]),rd(sys.argv[2]);L=len(m)
PH=[(0.06,3.30,4.72),(3.56,6.98,8.32),(7.22,10.80,12.48)]  # начало и конец в записи → секунда ролика
v=sosfiltfilt(butter(2,85,'high',fs=SR,output='sos'),v)
v=v+.35*sosfiltfilt(butter(1,[2500,6500],'band',fs=SR,output='sos'),v)  # разборчивость
env=np.sqrt(fftconvolve(v**2,np.ones(1440)/1440,'same').clip(0))+1e-5   # мягкая компрессия 2.2:1 выше −22 дБ
g=np.minimum(1,(env/10**(-22/20))**(1/2.2-1));v=v*g
out=np.zeros(L);duck=np.zeros(L)
rms=lambda x:np.sqrt((x[np.abs(x)>.01]**2).mean())
for a,b,t in PH:
    s=v[int(a*SR):int(b*SR)].copy();s*=.13/rms(s);n=int(.02*SR);s[:n]*=np.linspace(0,1,n);s[-3*n:]*=np.linspace(1,0,3*n)
    i=int(t*SR);out[i:i+len(s)]+=s
    T=np.arange(L)/SR;e=t+(b-a)-.22;duck=np.maximum(duck,np.clip((T-(t-.22))/.22,0,1)*np.clip((e+.45-T)/.45,0,1));print('фраза',round(t,2),'→',round(e,2))
duck=duck*duck*(3-2*duck)
rng=np.random.default_rng(5);k=int(1.1*SR);ir=np.stack([rng.normal(size=k)*np.exp(-np.arange(k)/SR*6) for _ in(0,1)],1);ir/=np.sqrt((ir**2).sum(0))
wet=np.stack([fftconvolve(sosfiltfilt(butter(2,[300,5000],'band',fs=SR,output='sos'),out),ir[:,c])[:L] for c in(0,1)],1)
# в области речи музыку прижимаем сильнее, низ и верх оставляем живыми
mid=np.stack([sosfiltfilt(butter(2,[350,4200],'band',fs=SR,output='sos'),m[:,c]) for c in(0,1)],1)
mus=(m-mid*(duck*.45)[:,None])*(10**(-9.5*duck/20))[:,None]
x=mus+out[:,None]+wet*.10
q=duck>.99;db=lambda a:20*np.log10(np.sqrt((a[q]**2).mean()));
for a,b,t in PH:
    q=np.zeros(L,bool);q[int(t*SR):int((t+b-a-.25)*SR)]=True;bp=lambda z:sosfiltfilt(butter(2,[300,4000],'band',fs=SR,output='sos'),z,axis=0);print('фраза с %.2f с: голос громче музыки на %.1f дБ (в полосе речи %.1f)'%(t,db(out)-db(mus),db(bp(out))-db(bp(mus))))
pk=np.abs(x).max();x=np.tanh(x*1.05)/np.tanh(max(pk*1.05,1))*.85
wavfile.write(sys.argv[3],SR,(x*32767).astype('int16'))
