"""numba 대신 쓰는 빈 모듈 (2026-12-02).
이 PC의 스마트 앱 컨트롤이 numba 의 DLL(_nrt_python)을 막아서 librosa 를 불러올 수 없다.
TTS 는 librosa 의 mel 필터 함수만 쓰므로 numba 가속 없이 순수 파이썬으로 돌아가도 된다.
make_clone.py / make_voice.py 가 sys.path 맨 앞에 이 폴더를 넣어 진짜 numba 대신 이걸 불러온다."""
__version__ = "0.0-stub"


def _deco(*args, **kwargs):
    if len(args) == 1 and callable(args[0]) and not kwargs:
        return args[0]
    return lambda f: f


jit = njit = stencil = vectorize = guvectorize = generated_jit = cfunc = _deco


class _Types:
    def __getattr__(self, name):
        return object


types = _Types()
