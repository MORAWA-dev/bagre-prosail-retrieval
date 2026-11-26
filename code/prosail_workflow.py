"""Shared CPU implementation for the Bagré PROSAIL learning project."""
import numpy as np
import pandas as pd
from scipy.stats import qmc

WAVELENGTH = np.arange(400,2501)
BANDS = ['B2','B3','B4','B5','B6','B7','B8A','B11','B12']
# Approximate Gaussian response functions, nominal Sentinel-2 MSI center/FWHM.
CENTERS = np.array([490,560,665,705,740,783,865,1610,2190])
FWHM = np.array([65,35,30,15,15,20,20,90,180])
WEIGHTS = np.exp(-.5*((WAVELENGTH[None,:]-CENTERS[:,None])/(FWHM[:,None]/2.35482))**2)
WEIGHTS /= WEIGHTS.sum(axis=1,keepdims=True)
PARAMS = ['n','cab','car','cbrown','cw','cm','lai','lidfa','hspot','tts','tto','psi','rsoil','psoil']
LOW = np.array([1.2,10,2,0,.006,.003,.2,25,.02,10,0,0,.5,0])
HIGH = np.array([2.0,80,20,.2,.035,.018,6,75,.15,55,15,180,1.5,1])
FEATURES = BANDS + ['tts','tto','psi']
TARGETS = ['lai','cab','fapar_direct']
SEED=42


def load_prosail():
    # Legacy package may reference aliases removed in newer NumPy versions.
    for name,typ in [('float',float),('int',int),('complex',complex)]:
        if name not in np.__dict__: setattr(np,name,typ)
    import prosail
    return prosail


def simulate(p):
    """Directional reflectance and model-derived direct-beam PAR absorption.

    For direct illumination and a Lambertian soil, the soil-absorbed fraction
    equals (1-rsoil0)*(tss+tsd)/(1-rsoil0*rdd). After subtracting this and
    upward directional-hemispherical reflectance, the remainder is canopy
    absorption. A uniform wavelength weight in 400–700 nm is an approximation.
    """
    prosail=load_prosail()
    p={k:float(p[k]) for k in PARAMS}
    soil=np.clip(p['rsoil']*(p['psoil']*prosail.spectral_lib.soil.rsoil1+
                     (1-p['psoil'])*prosail.spectral_lib.soil.rsoil2),0,.95)
    args={k:v for k,v in p.items() if k not in ('rsoil','psoil')}
    out=prosail.run_prosail(**args,typelidf=2,prospect_version='D',ant=0,
                            rsoil0=soil,factor='ALLALL')
    assert len(out)>=18,'Unexpected PROSAIL API; inspect package version.'
    tss,rdd,tsd,rsdt,sdr=out[0],out[3],out[6],out[13],out[17]
    sdr=np.asarray(sdr,dtype=float)
    abs_canopy=1-np.asarray(rsdt)-(1-soil)*(tss+np.asarray(tsd))/(1-soil*np.asarray(rdd))
    par=abs_canopy[:301]
    fapar=float(np.mean(par))
    if sdr.shape!=(2101,) or not np.isfinite(sdr).all() or not np.isfinite(fapar):
        raise ValueError('Non-finite PROSAIL result')
    if not -.01<=fapar<=1.01:
        raise ValueError(f'Canopy energy balance outside physical bounds: {fapar}')
    return sdr,float(np.clip(fapar,0,1))


def band_average(spectrum):
    spectrum=np.asarray(spectrum)
    assert spectrum.shape[-1]==2101
    return spectrum @ WEIGHTS.T


def draw(n,seed,shift=False):
    u=qmc.LatinHypercube(d=len(PARAMS),seed=seed).random(n)
    lo,hi=LOW.copy(),HIGH.copy()
    if shift:
        # Deliberate soil and canopy structural shift; not a real field dataset.
        lo[PARAMS.index('rsoil')],hi[PARAMS.index('rsoil')]=1.5,2.0
        lo[PARAMS.index('lidfa')],hi[PARAMS.index('lidfa')]=75,85
    return pd.DataFrame(qmc.scale(u,lo,hi),columns=PARAMS)


def build_lut(n,seed,shift=False):
    parameters=draw(n,seed,shift)
    rng=np.random.default_rng(seed)
    X=np.empty((n,len(BANDS)),dtype=np.float32); fapar=np.empty(n,dtype=np.float32)
    for i,p in enumerate(parameters.to_dict('records')):
        spectrum,fapar[i]=simulate(p)
        X[i]=band_average(spectrum)
        if (i+1)%1000==0: print(f'Simulated {i+1}/{n}',flush=True)
    # Reflectance noise injected once per unique simulation; no noise duplicates.
    X=np.clip(X+rng.normal(0,.005+.02*np.abs(X),X.shape),0,1)
    return pd.concat([parameters,pd.DataFrame(X,columns=BANDS),
                      pd.Series(fapar,name='fapar_direct')],axis=1)


def scores(y,p):
    from sklearn.metrics import r2_score,mean_squared_error,mean_absolute_error
    return dict(r2=float(r2_score(y,p)),rmse=float(np.sqrt(mean_squared_error(y,p))),
                mae=float(mean_absolute_error(y,p)),bias=float(np.mean(p-y)))


def conformal_radius(y,p,alpha=.1):
    residual=np.sort(np.abs(np.asarray(y)-np.asarray(p)))
    k=min(len(residual),int(np.ceil((len(residual)+1)*(1-alpha))))
    assert k>0
    return float(residual[k-1])


def relative_azimuth(solar,view):
    return abs(((solar-view+180)%360)-180)


def feature_support(X, bounds):
    X=np.asarray(X)
    lo,hi=np.asarray(bounds[0]),np.asarray(bounds[1])
    return np.isfinite(X).all(axis=1)&(X>=lo).all(axis=1)&(X<=hi).all(axis=1)
