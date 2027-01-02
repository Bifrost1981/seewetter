"""Prüfung der Kaltlufttropfen (v3.2). Braucht daten.json.gz (holen.py) und syn.npz (hoehe.py); Pfade anpassen."""
import sys;sys.argv=["x","/tmp/d.gz"]
src=open("/home/claude/seewetter/tools/gewitter/auswerten.py").read().split('if __name__')[0];exec(src)
Q=np.load("/tmp/syn.npz");LA,LO=Q["la"],Q["lo"];Z=Q["z"].astype(float);T5=Q["t"]/10.;P=Q["p"]/10.
n=len(Z);RKM=111.2
def interp(F,la,lo):
    y=(la-LA[0]);x=(lo-LO[0]);y0=np.clip(np.floor(y).astype(int),0,len(LA)-2);x0=np.clip(np.floor(x).astype(int),0,len(LO)-2);a=y-y0;b=x-x0
    ok=(y>=0)&(y<=len(LA)-1)&(x>=0)&(x<=len(LO)-1)
    return np.where(ok,F[y0,x0]*(1-a)*(1-b)+F[y0+1,x0]*a*(1-b)+F[y0,x0+1]*(1-a)*b+F[y0+1,x0+1]*a*b,np.nan)
W24=np.arange(24)*np.pi/12
def ring(F,la,lo,km):return interp(F,la+km*np.sin(W24)/RKM,lo+km*np.cos(W24)/RKM/np.cos(np.radians(la)))
def cr(F,f):  # grob → fein (wie fineGrid)
    def one(A):
        m=A.shape[0];I=np.arange((m-1)*f+1)/f;i=np.minimum(I.astype(int),m-2);t=(I-i)[:,None];g=lambda k:A[np.clip(i+k,0,m-1)]
        return .5*(2*g(0)+(g(1)-g(-1))*t+(2*g(-1)-5*g(0)+4*g(1)-g(2))*t*t+(3*g(0)-g(-1)-3*g(1)+g(2))*t**3)
    return one(one(F).T).T
def zentren(z,t,p,dz=20,dt=1.5):
    o=[];
    for y in range(3,len(LA)-3):
        for x in range(4,len(LO)-4):
            v=z[y,x]
            if v>z[y-3:y+4,x-4:x+5].min():continue
            la,lo=LA[y],LO[x];d=max((np.nanmin(r)-v if np.isfinite(r:=ring(z,la,lo,km)).sum()>=20 else -99) for km in(400,550,700))
            if d<dz:continue
            k=np.nanmean(ring(t,la,lo,700))-np.nanmin(ring(t,la,lo,150).tolist()+[t[y,x]])
            if k<dt:continue
            s=np.nanmean(ring(p,la,lo,700))-min(p[y,x],np.nanmin(ring(p,la,lo,250)))
            o.append((la,lo,d,k,s,v,p[y,x]))
    o.sort(key=lambda q:-q[2]);r=[]
    for q in o:
        if all(km(q,w)>600 for w in r):r.append(q)
    return r
def km(a,b):return RKM*np.hypot(a[0]-b[0],(a[1]-b[1])*np.cos(np.radians((a[0]+b[0])/2)))
fein=[zentren(Z[i],T5[i],P[i]) for i in range(n)]
def grob(i,st):
    a,b=(len(LA)-1)//st*st+1,(len(LO)-1)//st*st+1
    def g(F):
        out=F.copy();c=cr(F[:a:st,:b:st],st);out[:]=np.nan;out[:a,:b]=c;out=np.where(np.isnan(out),1e5 if F is Z[i] else F,out);return out
    return zentren(g(Z[i]),g(T5[i]),g(P[i]))
import pickle;G={st:[grob(i,st) for i in range(n)] for st in(3,4)}
pickle.dump((fein,G),open("/tmp/klt.pkl","wb"))
print("Zentren je Termin",np.mean([len(x) for x in fein]))
for st in G:
    h=m=f=0
    for a,b in zip(fein,G[st]):
        a=[q for q in a if 24<=q[0]<=62 and -35<=q[1]<=36 and q[2]>=40];b2=[q for q in b if 24<=q[0]<=62 and -35<=q[1]<=36]
        h+=sum(any(km(q,w)<400 for w in b2) for q in a);m+=sum(all(km(q,w)>=400 for w in b2) for q in a);f+=sum(all(km(q,w)>=500 for w in x) for q in b2 for x in [fein[0:0] or a])
    print("Gitter",st,"gefunden",h,"verpasst",m)
ST=D["orte"] and {r["st"]:r for r in R}
exec(open("/tmp/orte.py").read())
# je Station und Tag: nächstes Zentrum (12 UTC und 0 UTC Folgetag/0 UTC), Gewitterrate gegen Erwartung aus Station×Monat
import collections
K=collections.defaultdict(lambda:[0,0]);rows=[]
for r in R:
    la,lo=ORTE[r["st"]];A1=S["300+R"](r)
    for d in range(r["n"]//24):
        t=r["ts"][d*24:d*24+24]
        if np.isnan(t).sum()>8:continue
        mo=(t0+dt.timedelta(days=d)).month;g=np.nanmax(t)>=1;q=K[r["st"],mo];q[0]+=1;q[1]+=g
        c=[(km((la,lo),w),)+w for i in(2*d,2*d+1,2*d+2) if i<n for w in fein[i]]
        rows.append((r["st"],mo,g,bool(A1[d*24:d*24+24].any()),boe(30)(r,d*24,24),c,d))
def zeig(nm,f):
    x=[q for q in rows if f(q)];e=sum(K[q[0],q[1]][1]/K[q[0],q[1]][0] for q in x);g=sum(q[2] for q in x);w=sum(q[3] for q in x);b=sum(q[4] for q in x)
    print(f"{nm:34} Tage {len(x):5} Gew {100*g/max(1,len(x)):4.0f}% erwartet {100*e/max(1,len(x)):4.0f}% Faktor {g/max(e,1e-9):.1f} | Böe30 {100*b/max(1,len(x)):.1f}% | ⚡ {100*w/max(1,len(x)):.0f}% davon richtig {100*sum(q[2] and q[3] for q in x)/max(1,w):.0f}%")
zeig("alle",lambda q:True)
for a,b in((0,200),(200,400),(400,600),(600,800),(800,1100),(1100,9999)):
    zeig(f"nächstes Zentrum {a}-{b} km",lambda q:a<=min([c[0] for c in q[5]] or [9998])<b)
for s0,s1 in((-9,3),(3,6),(6,10),(10,99)):
    zeig(f"<600 km, Bodentief {s0}..{s1} hPa",lambda q:any(c[0]<600 and s0<=c[5]<s1 for c in q[5]))
for d0,d1 in((20,40),(40,80),(80,120),(120,999)):
    zeig(f"<600 km, Tiefe {d0}..{d1}",lambda q:any(c[0]<600 and d0<=c[3]<d1 for c in q[5]))
for z,f in(("Abst",lambda q:q[6]<426),("Gegen",lambda q:q[6]>=426)):
    zeig(z+" <600 flach",lambda q:f(q) and any(c[0]<600 and c[5]<6 for c in q[5]));zeig(z+" >=600",lambda q:f(q) and not any(c[0]<600 for c in q[5]))
for m in((12,1,2),(3,4,5),(6,7,8),(9,10,11)):zeig(f"Monate {m} <600 ",lambda q:q[1] in m and any(c[0]<600 for c in q[5]))
