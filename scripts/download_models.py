"""Pre-download Hugging Face models used by the benchmarks (weights are NOT committed; ~/.cache/huggingface)."""
import sys

from huggingface_hub import HfApi, snapshot_download

MODELS = {
    "bge-m3": "BAAI/bge-m3",
    "e5": "intfloat/multilingual-e5-base",
    "reranker": "BAAI/bge-reranker-v2-m3",
    "nllb": "facebook/nllb-200-distilled-600M",
    "indictrans2-indic-en": "ai4bharat/indictrans2-indic-en-dist-200M",
    "indictrans2-en-indic": "ai4bharat/indictrans2-en-indic-dist-200M",
    "whisper-tiny": "Systran/faster-whisper-tiny",
    "whisper-base": "Systran/faster-whisper-base",
    "whisper-small": "Systran/faster-whisper-small",
}
for name in sys.argv[1:] or MODELS:
    try:
        files = HfApi().list_repo_files(MODELS[name])
        ignore = ["*.onnx", "*.msgpack", "*.h5", "flax_*", "tf_*", "openvino*", "onnx/*", "*.ot"]
        if any(f.endswith(".safetensors") for f in files):
            ignore.append("*.bin")  # avoid downloading duplicate weight formats
        p = snapshot_download(MODELS[name], ignore_patterns=ignore)
        print("ok  ", name, p, flush=True)
    except Exception as e:  # noqa: BLE001
        print("FAIL", name, type(e).__name__, str(e)[:120], flush=True)
