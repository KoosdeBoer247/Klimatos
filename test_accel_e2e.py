# -*- coding: utf-8 -*-
"""End-to-end wiring test for the acceleration check inside main()."""
import builtins, os, warnings
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
import Klimatos_ClimateShift as K

K.START_YEAR=1980; K.END_YEAR=2024
K.REFERENCE_PERIOD=(1980,2009); K.EVENT_TREND_PERIOD=(1995,2024)
K.EVENT_TARGET_YEARS=[2035]; K.ENABLE_EHS_EVOLUTION=False   # keep this test fast
K.ENABLE_LIVEABILITY=False; K.ENABLE_ADMISSIONS_ERF=False
K.ACCEL_BREAKPOINT_YEAR=None   # scan mode
K.ACCEL_VARIABLES=["T_air_max"]

def fake_geocode(c,max_results=7):
    return [{"name":"TestCity","country":"NL","latitude":52.4,"longitude":4.8,
             "timezone":"Europe/Amsterdam","population":150000}]
def fake_fetch(lat,lon,tz,year):
    idx=pd.date_range(f"{year}-01-01",f"{year}-12-31 23:00",freq="h",tz="UTC").tz_convert(tz)
    n=len(idx); doy=idx.dayofyear.values; hour=idx.hour.values
    rng=np.random.default_rng(year)
    # embed a real breakpoint at 1999, same idea as the isolated unit test
    warm = 0.005*(year-1980) if year<=1999 else 0.005*19 + 0.09*(year-1999)
    t=(12+11*np.sin(2*np.pi*(doy-100)/365.)+5*np.sin(2*np.pi*(hour-9)/24.)+warm+rng.normal(0,1.2,n))
    return pd.DataFrame({"T_air_rural":t,"RH":np.clip(65+rng.normal(0,12,n),15,100),
        "pressure":1013+rng.normal(0,4,n),"wind_10m":np.clip(rng.gamma(2,1.6,n),.3,25),
        "solar_radiation":np.clip(700*np.sin(np.pi*(hour-6)/13),0,None)+rng.normal(0,15,n),
        "cloud_cover":np.clip(rng.normal(50,25,n),0,100)},index=idx)
K.geocode_city_candidates=fake_geocode; K.fetch_hourly_year=fake_fetch; K.REQUEST_PAUSE_S=0.

answers=iter(["TestCity","n","y","Dam tot Damloop","22-09","13:30","100"])
builtins.input=lambda p="": (lambda a:(print(f"{p}{a}"),a)[1])(next(answers))
os.makedirs("accel_e2e",exist_ok=True); os.chdir("accel_e2e")
K.main()

print("\n"+"="*70); print("WIRING CHECKS"); print("="*70)
files=sorted(os.listdir("."))
assert "plot_trend_acceleration_T_air_max.png" in files, "acceleration plot missing"
print("  [OK ] plot_trend_acceleration_T_air_max.png")
xlsx=[f for f in files if f.endswith(".xlsx")]
sheets=pd.ExcelFile(xlsx[0]).sheet_names
assert "Trend_Acceleration" in sheets, f"sheet missing, got {sheets}"
print(f"  [OK ] Trend_Acceleration sheet; all sheets={sheets}")
d=pd.read_excel(xlsx[0],sheet_name="Trend_Acceleration")
print(f"\n  {len(d)} scanned breakpoints; best (is_best=True):")
best=d[d["is_best"]]
print(best[["breakpoint","slope_before","slope_after","slope_diff","significant"]].to_string(index=False))
assert best["significant"].iloc[0], "the embedded 1999 breakpoint should be detected as significant"
sig = d[d["significant"]]
print(f"  significant candidates span {int(sig['breakpoint'].min())}-{int(sig['breakpoint'].max())} "
      f"(true=1999) -- detection, not exact localization, is the reliable signal here")
assert sig["breakpoint"].min() <= 1999 <= sig["breakpoint"].max() + 10, \
    "the true breakpoint should fall within (or just past) the significant-candidate span"
assert (best["slope_after"] > best["slope_before"]).iloc[0], "direction must be correct: later segment steeper"
print("\n"+"="*70); print("ACCELERATION-CHECK E2E TEST PASSED"); print("="*70)
