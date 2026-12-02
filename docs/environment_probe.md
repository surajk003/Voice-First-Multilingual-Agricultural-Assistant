# Environment probe (2026-12-02)

| Item | Result |
|---|---|
| OS / CPU / RAM | Windows 10 Pro, 4-core Xeon, 32 GB |
| GPU | NVIDIA T1000 8 GB; torch cu126 sees CUDA |
| Python | 3.14 venv (`.venv`) |
| Network | general web reachable; Hugging Face reachable but slow (~1-4 MB/s); pmkisan.gov.in sends an incomplete TLS chain (fetched with curl, verification kept) |
| Hugging Face | anonymous only; IndicTrans2 repos are gated (HTTP 401) |
| LLM | no `ANTHROPIC_API_KEY`; Ollama with `qwen2.5:7b` available |
| Docker | `docker compose` v5.3.1 installed, **daemon not running** -> build/up NOT RUN (`docker compose build` would fail to connect to `npipe:////./pipe/dockerDesktopLinuxEngine`) |
| GitHub CLI | `gh` not installed -> PR must be opened manually |
| faster-whisper | CUDA works only after adding torch's `lib` dir (cuBLAS DLLs) to the DLL path; its bundled PyAV decoder fails (`metadata_errors`), so audio is decoded with ffmpeg and passed as arrays |
| ffmpeg | bundled via imageio-ffmpeg |
| Vector store | numpy in-memory used (Qdrant not run: no Docker) |
