# The environment the published numbers were drawn in: Python 3.12.16, the hashed package lock,
# and the seven numerics pins (REPRODUCIBILITY.md). x86-64 with AVX2.
#
#   docker build -t rhob . && docker run --rm rhob        reproduce the published version
#   docker run --rm rhob pytest tests/ -q                 run the test suite
#
# Build it from a clone with its full history: the reproduction checks files against the
# commits that introduced them.
FROM --platform=linux/amd64 python:3.12.16-slim-bookworm

RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*

ENV OPENBLAS_CORETYPE=Haswell OPENBLAS_NUM_THREADS=1 MKL_CBWR=COMPATIBLE MKL_NUM_THREADS=1 \
    OMP_NUM_THREADS=1 ATEN_CPU_CAPABILITY=avx2 NPY_ENABLE_CPU_FEATURES=X86_V3

WORKDIR /rhob

# The lock first, so that a change to the code doesn't install it again.
COPY requirements/ci-admission-linux-py312.txt requirements/
RUN pip install --no-cache-dir --require-hashes -r requirements/ci-admission-linux-py312.txt

COPY . .
RUN pip install --no-cache-dir --no-deps -e . && pip check

CMD ["python", "scripts/reproduce.py"]
