"""numpy's run-time CPU dispatch under each form of NPY_*_CPU_FEATURES, one fresh process each.

    python -I numpy_env_forms.py > local_numpy_env_forms.jsonl

Run under the six numerics pins (the README gives the command). For each form the child
process imports numpy with that environment and reports the dispatch targets numpy enabled
(``__cpu_dispatch__`` filtered by ``__cpu_features__``), the SHA-256 (first 12 hex digits)
of ``np.exp`` over ``np.linspace(-40, 40, 400001)`` (the ``np_exp`` field of the CI probe's
DIAG row), and every warning raised while numpy was imported. A form numpy refuses to
import under is recorded with its exit status and the last line of its error. Any
NPY_ENABLE_CPU_FEATURES or NPY_DISABLE_CPU_FEATURES inherited from the caller is removed
first, so each row states the whole of what was set.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

CHILD = r"""
import hashlib, json, os, warnings
warnings.simplefilter("always")
with warnings.catch_warnings(record=True) as caught:
    import numpy as np
from numpy._core._multiarray_umath import __cpu_dispatch__, __cpu_features__
x = np.linspace(-40, 40, 400001)
print(json.dumps({
    "numpy": np.__version__,
    "dispatch_on": [f for f in __cpu_dispatch__ if __cpu_features__[f]],
    "np_exp": hashlib.sha256(np.exp(x).tobytes()).hexdigest()[:12],
    "import_warnings": [f"{w.category.__name__}: {w.message}" for w in caught],
}))
"""

FORMS = [
    ("pins only", {}),
    ("pins only, second process", {}),
    ("disable X86_V4 AVX512_ICL AVX512_SPR", {"NPY_DISABLE_CPU_FEATURES": "X86_V4 AVX512_ICL AVX512_SPR"}),
    ("enable X86_V3", {"NPY_ENABLE_CPU_FEATURES": "X86_V3"}),
    ("disable X86_V4 only", {"NPY_DISABLE_CPU_FEATURES": "X86_V4"}),
    ("disable an unknown name", {"NPY_DISABLE_CPU_FEATURES": "FOO"}),
    ("disable the three AVX-512 targets and an unknown name",
     {"NPY_DISABLE_CPU_FEATURES": "X86_V4 AVX512_ICL AVX512_SPR AVX512_XYZ"}),
    ("enable X86_V3 and an unknown name", {"NPY_ENABLE_CPU_FEATURES": "X86_V3 FOO"}),
    ("enable an unknown name only", {"NPY_ENABLE_CPU_FEATURES": "FOO"}),
    ("enable AVX2 (a feature, not a dispatch target)", {"NPY_ENABLE_CPU_FEATURES": "AVX2"}),
    ("enable X86_V2 (the build's baseline)", {"NPY_ENABLE_CPU_FEATURES": "X86_V2"}),
    ("enable x86_v3 (the pin misspelt in lower case)", {"NPY_ENABLE_CPU_FEATURES": "x86_v3"}),
    ("enable the empty string", {"NPY_ENABLE_CPU_FEATURES": ""}),
    ("both variables set", {"NPY_ENABLE_CPU_FEATURES": "X86_V3", "NPY_DISABLE_CPU_FEATURES": "X86_V4"}),
]


def main() -> None:
    base = {k: v for k, v in os.environ.items()
            if k not in ("NPY_ENABLE_CPU_FEATURES", "NPY_DISABLE_CPU_FEATURES")}
    pins = {k: base.get(k) for k in ("OPENBLAS_CORETYPE", "OPENBLAS_NUM_THREADS", "MKL_CBWR",
                                     "MKL_NUM_THREADS", "OMP_NUM_THREADS", "ATEN_CPU_CAPABILITY")}
    cpu = None
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as f:
            cpu = next((line.split(":", 1)[1].strip() for line in f if line.startswith("model name")), None)
    except OSError:
        pass
    for label, extra in FORMS:
        out = subprocess.run([sys.executable, "-I", "-c", CHILD], env={**base, **extra},
                             capture_output=True, text=True, check=False)
        row = {"form": label, "set": extra, "pins": pins, "cpu": cpu, "exit": out.returncode}
        lines = [line for line in out.stdout.splitlines() if line.startswith("{")]
        if out.returncode == 0 and lines:
            row.update(json.loads(lines[-1]))
        else:
            err = [line.strip() for line in out.stderr.splitlines() if line.strip()]
            row["error"] = err[-1] if err else None
        print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
