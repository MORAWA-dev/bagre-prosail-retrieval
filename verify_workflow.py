"""Offline checks using real PROSAIL, then a small actual RF/HGB retrieval."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sys, numpy as np, pandas as pd
from sklearn.ensemble import RandomForestRegressor,HistGradientBoostingRegressor
from sklearn.model_selection import train_test_split
from scipy.spatial import cKDTree
import joblib
root=Path(__file__).parent
sys.path.insert(0,str(root/"code"))
import prosail_workflow as pw
for p in sorted((root/"notebooks").glob("*.ipynb")):
    nb=json.loads(p.read_text())
    for c in nb["cells"]:
        if c["cell_type"]=="code":
            compile("\n".join(l for l in "".join(c["source"]).splitlines() if not l.startswith("%")),p.name,"exec")
    print("Syntax OK",p.name,flush=True)
assert np.allclose(pw.WEIGHTS.sum(axis=1),1)
assert np.allclose(pw.band_average(np.ones(2101)),1)
p=dict(zip(pw.PARAMS,(pw.LOW+pw.HIGH)/2))
s,f=pw.simulate(p)
_,zero=pw.simulate({**p,"lai":0})
assert abs(zero)<1e-6 and 0<f<1
print("Energy balance bare soil test OK; mid-canopy fAPAR:",f,flush=True)
lut=pw.build_lut(400,42)
shift=pw.build_lut(60,43,True)
assert lut[pw.TARGETS].notna().all().all() and shift[pw.TARGETS].notna().all().all()
assert lut.fapar_direct.between(0,1).all() and shift.fapar_direct.between(0,1).all()
print("460 real PROSAIL simulations OK",flush=True)
train,test=train_test_split(lut,test_size=.25,random_state=42)
X=lambda d:d[pw.FEATURES].to_numpy()
for target in pw.TARGETS:
    for model in (RandomForestRegressor(n_estimators=20,n_jobs=1,random_state=42),
                  HistGradientBoostingRegressor(max_iter=20,random_state=42)):
        model.fit(X(train),train[target]); pred=model.predict(X(test))
        assert np.isfinite(pred).all()
        rad=pw.conformal_radius(test[target],pred)
        assert rad>=0 and np.isfinite(rad)
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"model.joblib";joblib.dump(model,path)
            assert np.allclose(joblib.load(path).predict(X(test)),pred)
        print(target,type(model).__name__,pw.scores(test[target].to_numpy(),pred),flush=True)
mu=X(train).mean(axis=0); sd=X(train).std(axis=0)
tree=cKDTree((X(train)-mu)/sd)
assert np.isfinite(tree.query((X(test)-mu)/sd)[0]).all()
assert pw.feature_support(X(train),(X(train).min(0),X(train).max(0))).all()
assert pw.relative_azimuth(350,10)==20
print("Model persistence, interval, and support checks OK",flush=True)
