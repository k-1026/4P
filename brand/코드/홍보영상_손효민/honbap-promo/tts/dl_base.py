"""목소리 복제용 Qwen3-TTS Base 모델을 받는다 (Hugging Face, 무료·가입 없음, 약 4.3GB).
캐시 폴더는 이 PC에서 바로가기(symlink) 권한 오류가 나서 일반 폴더(local_dir)에 받는다."""
from huggingface_hub import snapshot_download

p = snapshot_download("Qwen/Qwen3-TTS-12Hz-1.7B-Base", local_dir=r"C:\Users\Green\.qwen-tts\models\Base-1.7B")
print("done", p, flush=True)
