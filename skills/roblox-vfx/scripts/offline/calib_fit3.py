"""HDR blend then tone map with a toe: T(x) = 1 - exp(-x^p). Fits gain, alpha, p on the whole Studio grid."""
import json, sys
import numpy as np
from scipy.optimize import least_squares
d = json.load(open(sys.argv[1]))
BR = np.array([1, 3, 5, 10, 25, 40.0])
def lin(v): v = np.asarray(v, float) / 255; return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)
def srgb(x): x = np.clip(x, 0, 1); return 255 * np.where(x <= 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055)
C = {"purple": lin([0.66 * 255, 0.37 * 255, 255]), "orange": lin([255, 0.42 * 255, 0.12 * 255])}
rows = [(h, c, le) for h in ("dark", "light") for c in C for le in (0, 0.5, 1, -1)]
def f(x, p): return 1 - np.exp(-np.maximum(x, 0) ** p)
def inv(y, p): return (-np.log(1 - np.clip(y, 0, 0.999))) ** (1 / p)
def predict(g, a, p, half, col, le):
    bg = lin(d[half]["bg"])
    return srgb(np.array([f(a * C[col] * B * g + np.maximum(1 - a * (1 - le), 0) * inv(bg, p), p) for B in BR]))
def resid(q, rs): return np.concatenate([(predict(q[0], q[1], q[2], *r) - np.array(d[r[0]][f"{r[1]}_le{r[2]}"])).ravel() for r in rs])
s = least_squares(resid, [0.4, 0.4, 1.3], args=(rows,), bounds=([0.001, 0.02, 0.5], [20, 1, 3]))
g, a, p = s.x
print(f"gain={g:.4f} alpha={a:.3f} p={p:.3f} rms={np.sqrt(np.mean(s.fun**2)):.1f}")
for h in ("dark", "light"):
    for le in (0, 0.5, 1, -1):
        print(h, le, "rms", round(float(np.sqrt(np.mean(resid(s.x, [(h, c, le) for c in C]) ** 2))), 1))
for r in [("dark", "purple", 0), ("dark", "orange", 0), ("light", "purple", 0), ("light", "purple", -1), ("dark", "orange", -1), ("light", "orange", 1)]:
    print(r, "pred", [tuple(int(v) for v in x) for x in predict(g, a, p, *r)], "\n      meas", [tuple(x) for x in d[r[0]][f"{r[1]}_le{r[2]}"]])
json.dump({"model": "display = T(alpha*colour_linear*Brightness*gain + max(0, 1 - alpha*(1-LightEmission)) * Tinv(background)), T(x) = 1 - exp(-x^p), sRGB encode", "gain": float(g), "p": float(p), "alpha_of_test_texture": float(a), "rms_srgb": float(np.sqrt(np.mean(s.fun**2))), "lighting": "default Baseplate, ClockTime 14.5, Bloom I1 S24 T2, Atmosphere density 0, DoF off, ExposureCompensation 0"}, open(sys.argv[1].replace(".json", "_fit.json"), "w"), indent=1)
