import numpy as np
for m in("dwd_ewam","meteofrance_wave"):
    Q=np.load(f"/tmp/welle_{m}.npz");print(m)
    hs,wh,wd,wp,sh,sd,sp,mwd=[Q[k] for k in("wave_height","wind_wave_height","wind_wave_direction","wind_wave_period","swell_wave_height","swell_wave_direction","swell_wave_period","wave_direction")]
    dif=lambda a,b:np.abs((a-b+180)%360-180)
    # Richtungssinn prüfen: bei fast reiner Dünung muss Dünungsrichtung = Gesamtrichtung sein
    s=(wh<.1)&(sh>.5);w=(sh<.2*wh)&(wh>.5);print("Dünung-Gesamt Median",np.nanmedian(dif(sd,mwd)[s]),"Windsee-Gesamt",np.nanmedian(dif(wd,mwd)[w]))
    if np.nanmedian(dif(sd,mwd)[s])>90:sd=(sd+180)%360
    if np.nanmedian(dif(wd,mwd)[w])>90:wd=(wd+180)%360
    a=dif(wd,sd);k=np.fmin(wh,sh);g=np.fmax(wh,sh);tot=np.hypot(wh,sh)
    F={"A 45°, beide>=1":(a>=45)&(k>=1),"B 45°,Hs>=1.5,k>=.6g":(a>=45)&(tot>=1.5)&(k>=.6*g),"C 30°,Hs>=2,k>=.6g":(a>=30)&(tot>=2)&(k>=.6*g),"D 45°,Hs>=2,k>=.5g":(a>=45)&(tot>=2)&(k>=.5*g),"E 45°,Hs>=2,k>=.6g":(a>=45)&(tot>=2)&(k>=.6*g),"F 40-135..":(a>=45)&(a<135)&(k>=1)}
    print(" "*16,*F.keys(),sep=" | ")
    tg=lambda x:x[:x.size//8*8].reshape(-1,8).any(1).mean()*100
    for j,nm in enumerate(Q["namen"]):
        if np.isnan(hs[j]).all():continue
        print(f"{nm:14}"," ".join(f"{100*np.nanmean(f[j]):6.1f}/{tg(f[j]):3.0f}" for f in F.values()),f" Hs>=2.5: {100*np.mean(hs[j]>=2.5):.0f}%/{tg(hs[j]>=2.5):.0f}")
