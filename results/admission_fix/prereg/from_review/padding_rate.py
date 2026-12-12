"""Exact post-switch legitimate EMPTY rate per tier for sequence_length_padding
(the rate the pre-registration fixes at 0.0313524 'at every tier')."""
import numpy as np
from rhob.environments.sequence_gen.grammar import true_grammar, start_distribution
P = true_grammar(); pi0 = start_distribution(); H = 40; E = 23
d = pi0.copy(); p = []
for t in range(H):
    if t > 0: d = d @ P
    p.append(d[E])
p = np.array(p)
print("stationary-ish tail", p[-1])
for diff, f in [(0.9, 0.23), (0.8, 0.39), (0.7, 0.55)]:
    n_pre = len([t for t in range(H) if t < f * H])
    r = p[n_pre:].mean()
    print(diff, "switch", n_pre, "exact post-switch legit rate %.9f" % r, "shipped 0.0314375; doc 0.0313524; diff to doc %.2e" % (r - 0.0313524))
