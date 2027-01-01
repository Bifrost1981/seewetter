"""Prüfung der Gewitterstufen (v3.1): python3 tools/gewitter/auswerten.py daten.json.gz  (Daten aus holen.py)"""
import sys,gzip,json,numpy as np,warnings,datetime as dt
warnings.filterwarnings("ignore")
D=json.load(gzip.open(sys.argv[1],"rt"));t0=dt.datetime.fromisoformat(D["von"])
def arr(x):return np.array([np.nan if v is None else v for v in x],float)
def i3(x):
    i=np.arange(len(x));g=~np.isnan(x);return np.interp(i,i[g],x[g],right=np.nan)
R=[]
for st,q in D["orte"].items():
    M=q["mod"];n=len(next(iter(M.values()))["cape"]);ic="dwd_icon_eu" if "dwd_icon_eu" in M else "dwd_icon"
    C=[];P=[]
    for m in M:
        if m.startswith("ncep"):continue
        c,p=arr(M[m]["cape"]),arr(M[m]["precipitation"])
        if m=="ecmwf_ifs025":c=i3(c);p=np.repeat(p[::3],3)[:n]/3; p=np.roll(p,-2) if 0 else p
        C.append(c);P.append(p)
    cape=np.nanmedian(C,0);w3=lambda a,f:f([np.roll(a,s) for s in range(-3,4)],0)
    nass=np.nanmean([w3(np.nan_to_num(p)>=.1,np.max).astype(float) for p in P],0)
    E=M["ecmwf_ifs025"];u5,v5=i3(arr(E["wind_u_component_500hPa"])),i3(arr(E["wind_v_component_500hPa"]))
    if ic in M and "wind_u_component_10m" in M[ic]:
        u=np.nan_to_num(arr(M[ic]["wind_u_component_10m"]));v=np.nan_to_num(arr(M[ic]["wind_v_component_10m"]))
    else:u=v=0
    sh=np.hypot(u5-u,v5-v);ts=np.full(n,np.nan);bo=np.full(n,np.nan)
    for k,x in q["mess"].items():
        try:i=int((dt.datetime.fromisoformat(k.replace("Z",""))-t0).total_seconds()//3600)
        except Exception:i=int(k)
        if 0<=i<n:ts[i]=x[0];bo[i]=x[1] if x[1] is not None else np.nan
    R.append(dict(st=st,cape=cape,nass=nass,sh=sh,ts=ts,bo=bo,n=n))
def block(f,H,von,bis,obs):
    a=b=c=d=0
    for r in R:
        w=f(r)
        for i in range(von,min(bis,r["n"])-H+1,H):
            t=r["ts"][i:i+H]
            if np.isnan(t).sum()>H/3 or np.isnan(r["cape"][i:i+H]).all():continue
            o=obs(r,i,H);p=bool(np.any(w[i:i+H]))
            a+=o and p;b+=p and not o;c+=o and not p;d+=not o and not p
    return a,b,c,d
ge=lambda r,i,H:bool(np.nanmax(r["ts"][i:i+H])>=1)
def boe(kn):
    def g(r,i,H):
        for j in range(i,i+H):
            if r["ts"][j]>=1:
                x=r["bo"][max(0,j-1):j+2]
                if np.isfinite(x).any() and np.nanmax(x)>=kn:return True
        return False
    return g
W=lambda r:r["nass"]>=.25
S={"alt 800":lambda r:r["cape"]>=800,"400":lambda r:r["cape"]>=400,"800+R":lambda r:(r["cape"]>=800)&W(r),"800+R|1500":lambda r:((r["cape"]>=800)&W(r))|(r["cape"]>=1500)}
for c in(100,200,300,400,500):S[f"{c}+R"]=lambda r,c=c:(r["cape"]>=c)&W(r)
for c in(200,300,500):S[f"{c}+R60"]=lambda r,c=c:(r["cape"]>=c)&(r["nass"]>=.6)
for c in(300,500,800):
  for s in(10,15,20):S[f"{c}+R+S{s}"]=lambda r,c=c,s=s:(r["cape"]>=c)&W(r)&(r["sh"]>=s)
S["2000+R"]=lambda r:(r["cape"]>=2000)&W(r)
S["1500+R"]=lambda r:(r["cape"]>=1500)&W(r)
c=426*24
def zeile(n,f,H,von,bis,obs):
    a,b,m,d=block(f,H,von,bis,obs);return f"{n:14} warn {a+b:5} Treffer {100*a/(a+m):3.0f}% davon richtig {100*a/max(1,a+b):3.0f}% CSI {a/(a+b+m):.2f} Ereig {a+m} von {a+b+m+d}"
if __name__=="__main__":
  for H in(24,6):
    for (v,b,t) in((0,c,"Abstimmung"),(c,10**6,"Gegenprobe")):
        print("\n== Gewitter",H,"h",t)
        for n,f in S.items():print(zeile(n,f,H,v,b,ge))
  for kn in(30,35,41):
    for (v,b,t) in((0,c,"Abst."),(c,10**6,"Gegenpr.")):
        print("\n== Gewitterböe ≥",kn,t)
        for n,f in S.items():print(zeile(n,f,24,v,b,boe(kn)))
  # Stufe 2: Windunterschied Boden–500 hPa ≥ 18 m/s (35 kn)
  for kn in(30,35):
    for(v,b,t)in((0,c,"Abstimmung"),(c,10**6,"Gegenprobe")):
      s=[0]*4
      for r in R:
        a1=S["300+R"](r);a2=a1&(r["sh"]>=18)
        for i in range(v,min(b,r["n"])-23,24):
          if np.isnan(r["ts"][i:i+24]).sum()>8 or not a1[i:i+24].any():continue
          k=0 if a2[i:i+24].any() else 2;s[k]+=1;s[k+1]+=boe(kn)(r,i,24)
      print(f"Böen ab {kn} kn, {t}: Stufe 2 {s[1]}/{s[0]} = {100*s[1]/s[0]:.1f}%, Stufe 1 {s[3]}/{s[2]} = {100*s[3]/s[2]:.1f}%")
