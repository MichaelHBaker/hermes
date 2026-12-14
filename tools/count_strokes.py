"""Score a stroke counter (motion bursts per key group) on r153004 and r153032."""
import cv2, numpy as np
src = open("rounds.py", encoding="utf-8-sig").read()
exec(src.split('print("stripes", m)')[0])
truth = {"r153004": "h j 3/4", "r153032": "h j 3/4 h j 3/4"}
data = {}
for name, (s, t) in clips.items():
    f = np.stack([cv2.GaussianBlur(x, (0,0), 1) for x in s]).astype(np.int16)
    # motion over the whole typebar area, including the outer bars at the bottom right
    mo = np.zeros(len(s)); mo[1:] = (np.abs(f[1:, :360] - f[:-1, :360]) > 25).sum(axis=(1,2))
    F = np.load(name + "_F.npy")
    on = F[:, [5, 9, 29]].max(axis=1) > 0.5
    groups, i = [], 0
    while i < len(s):
        if on[i]:
            j = i
            while j+1 < len(s) and on[j+1:j+26].any(): j += 1
            groups.append((i, j)); i = j+1
        else: i += 1
    data[name] = (t, mo, F, groups)
for sigma in (0.04, 0.05, 0.06, 0.08):
    for frac in (0.15, 0.25, 0.35):
        out = []
        for name, (t, mo, F, groups) in data.items():
            grid = np.arange(0, t[-1], 0.005)
            y = np.interp(grid, t, mo)
            k = np.exp(-0.5*(np.arange(-60, 61)*0.005/sigma)**2); y = np.convolve(y, k/k.sum(), "same")
            for a, b in groups:
                m_ = (grid >= t[a]-0.1) & (grid <= t[b]+0.1); seg = y[m_]
                peaks, low, high, up = 0, 0.0, 0.0, True
                for v_ in seg:
                    if up:
                        high = max(high, v_)
                        if high - v_ > frac*seg.max(): peaks += 1; up = False; low = v_
                    else:
                        low = min(low, v_)
                        if v_ - low > frac*seg.max(): up = True; high = v_
                key = ["h","j","3/4"][int(np.argmax(F[a:b+1][:, [5,9,29]].sum(axis=0)))]
                out.append((key, peaks))
        print("smooth %.2f dip %.2f:" % (sigma, frac), " ".join("%s=%d" % o for o in out), "| right %d of %d groups" % (sum(n == 3 for _, n in out), len(out)))
