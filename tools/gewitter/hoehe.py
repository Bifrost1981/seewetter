import concurrent.futures as cf, datetime as dt, json, os, re, threading, time, traceback, urllib.parse, urllib.request
import fsspec, numpy as np
from omfiles import OmFileReader
A,B=dt.datetime(2025,5,1,tzinfo=dt.timezone.utc),dt.datetime(2026,12,30,23,tzinfo=dt.timezone.utc)
H="https://openmeteo.s3.amazonaws.com/"
def teil1():
    m="ecmwf_ifs025";L,S=104,10800;a=A.timestamp();n=int((B.timestamp()-a)//43200)+1
    la=np.arange(20,68);lo=np.arange(-45,46);iy=((la+90)*4).astype(int);ix=((lo+180)*4).astype(int)
    V=["geopotential_height_500hPa","temperature_500hPa","pressure_msl"];out={v:np.full((n,len(la),len(lo)),np.nan,np.float32) for v in V}
    def eine(q):
        v,c=q;f=f"/tmp/{v}_{c}.om"
        for k in range(4):
            try:
                urllib.request.urlretrieve(f"{H}data/{m}/{v}/chunk_{c}.om",f)
                r=OmFileReader.from_path(f) if hasattr(OmFileReader,"from_path") else OmFileReader(f)
                d=np.asarray(r[iy[0]:iy[-1]+1,ix[0]:ix[-1]+1,0:r.shape[2]],np.float32)[::4,::4]
                for i in range(d.shape[2]):
                    t=(c*L+i)*S-a
                    if t>=0 and t%43200==0 and t//43200<n:out[v][int(t//43200)]=d[:,:,i]
                os.remove(f);return
            except Exception as e:
                if k==3:print("FEHLT",q,repr(e)[:150],flush=True)
                time.sleep(3)
    c0,c1=int(a//(L*S)),int(B.timestamp()//(L*S))
    with cf.ThreadPoolExecutor(6) as ex:list(ex.map(eine,[(v,c) for v in V for c in range(c0,c1+1)]))
    for v in V:print(v,np.isnan(out[v]).mean(),np.nanmin(out[v]),np.nanmax(out[v]),flush=True)
    np.savez_compressed("aus/syn.npz",la=la,lo=lo,z=np.nan_to_num(out[V[0]],nan=-1).round().astype(np.int16),t=(np.nan_to_num(out[V[1]],nan=-99)*10).round().astype(np.int16),p=(np.nan_to_num(out[V[2]],nan=0)*10 if np.nanmax(out[V[2]])<2000 else np.nan_to_num(out[V[2]],nan=0)/10).round().astype(np.int16))
PK={"Kanaren-N":(29.3,-15.5),"Kanaren-Kanal":(28.2,-16.1),"Madeira":(32.5,-17.5),"Lissabon":(38.5,-10),"Biskaya":(45.5,-5),"Kanal":(50.0,-3),"Irland":(51,-9),"Alboran":(36,-3),"Balearen":(39.4,3.5),"Lion":(42.5,4.5),"Sardinien-W":(40,7.5),"Tyrrhen":(40,12),"Sizilien-S":(36.5,13.5),"Adria":(43.2,15),"Ionisch":(37.5,20),"Aegaeis":(37.5,25.5),"Kreta":(35.7,25),"Zypern":(34.5,32),"DtBucht":(54.3,7.2),"Nordsee":(57,3),"Skagerrak":(58,9.5),"Kiel":(54.6,10.5),"Gotland":(56.5,18.5),"Azoren":(38.3,-28)}
def teil2():
    x=urllib.request.urlopen(H+"?list-type=2&delimiter=/&prefix=data/").read().decode();M=[p for p in re.findall(r"<Prefix>data/(.+?)/</Prefix>",x) if re.search("wave|ewam|gwam|wam",p)];print(M)
    for m in ("meteofrance_wave","dwd_ewam"):
        try:
            x=urllib.request.urlopen(H+f"?list-type=2&delimiter=/&prefix=data/{m}/").read().decode();v=[p.split("/")[-2] for p in re.findall(r"<CommonPrefixes><Prefix>(.+?)</Prefix>",x)];print(m,v)
            meta=json.load(urllib.request.urlopen(H+f"data/{m}/static/meta.json"));print(meta)
            x=urllib.request.urlopen(H+f"?list-type=2&prefix=data/{m}/wave_height/").read().decode();k=re.findall(r"<Key>(.+?)</Key>",x);print(len(k),k[0],k[-1])
        except Exception as e:print(m,repr(e));continue
        L,S=meta["chunk_time_length"],meta["temporal_resolution_seconds"];a=A.timestamp();n=int((B.timestamp()-a)//10800)+1
        F=[f for f in("wave_height","wind_wave_height","wind_wave_direction","wind_wave_period","swell_wave_height","swell_wave_direction","swell_wave_period","wave_direction") if f in v]
        out={f:np.full((len(PK),n),np.nan,np.float32) for f in F};fs=fsspec.filesystem("s3",anon=True,default_block_size=65536,default_cache_type="none");form=set();fe=[]
        def eine(q):
            f,c=q
            for k in range(3):
                try:
                    r=OmFileReader.from_fsspec(fs,f"s3://openmeteo/data/{m}/{f}/chunk_{c}.om");sh=r.shape;form.add(tuple(sh))
                    for j,(la,lo) in enumerate(PK.values()):
                        if m=="meteofrance_wave":y,x=round((la+80)*12),round((lo+180)*12)
                        else:y,x=round((la-30)/.05),round((lo+10.5)/.1)
                        if not(0<=y<sh[0] and 0<=x<sh[1]):continue
                        d=np.asarray(r[y:y+1,x:x+1,0:sh[2]],np.float32).ravel()
                        for i,w in enumerate(d):
                            t=(c*L+i)*S-a
                            if t>=0 and t%10800==0 and t//10800<n:out[f][j,int(t//10800)]=w
                    return
                except FileNotFoundError:fe.append(q);return
                except Exception as e:
                    if k==2:fe.append((q,repr(e)[:80]))
        with cf.ThreadPoolExecutor(24) as ex:list(ex.map(eine,[(f,c) for f in F for c in range(int(a//(L*S)),int(B.timestamp()//(L*S))+1)]))
        print(m,form,len(fe),fe[:3]);print({f:float(np.isnan(o).mean()) for f,o in out.items()},flush=True)
        np.savez_compressed(f"aus/welle_{m}.npz",namen=np.array(list(PK)),**out)
for t in(teil1,teil2):
    try:t()
    except Exception:traceback.print_exc()
