"""앱 번들용 numba 대체(가벼운 껍데기).

mlx-whisper는 단어별 타임스탬프 계산에만 numba를 쓰는데, 이 앱은 그 기능을 쓰지 않는다.
진짜 numba+llvmlite(약 150MB)를 넣지 않으려고 import만 통과시키는 껍데기를 넣는다.
"""


def jit(*args, **kwargs):
    if args and callable(args[0]) and len(args) == 1 and not kwargs:
        return args[0]
    return lambda f: f


njit = jit
prange = range
