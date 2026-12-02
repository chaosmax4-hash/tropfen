import numpy as np, json, sys
r = np.random.default_rng(1)
out = {}
for n in (8, 12, 256, 384, 1000, 4097):
    x = r.standard_normal(n); X = np.fft.rfft(x)
    out[str(n)] = dict(x=x.tolist(), re=X.real.tolist(), im=X.imag.tolist(), back=np.fft.irfft(X, n).tolist(), back2=np.fft.irfft(X[: n // 3], n).tolist())
json.dump(out, sys.stdout)
