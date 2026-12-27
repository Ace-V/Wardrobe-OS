# AI Development Handoff

This `ai-dev` branch contains the first AI vertical for WardrobeOS. It lets a user upload a wardrobe photo, process it asynchronously, review the AI result, and apply it as a normal wardrobe item.

## What was added

- Durable `AIJob` model and Alembic migration.
- Ollama provider adapter with validated Pydantic output contracts.
- Clothing-photo analysis workflow with taxonomy mapping and image storage.
- Background job repository, retries, cancellation, and worker.
- AI endpoints: `POST /api/v1/ai/clothing-analysis`, `GET /api/v1/ai/jobs/{job_id}`, `POST /api/v1/ai/jobs/{job_id}/cancel`, and `POST /api/v1/ai/clothing-analysis/{job_id}/apply`.

The existing clothing, image, category, and wardrobe-item services remain the source of truth. AI does not create a wardrobe item until the apply endpoint is called.

## Test on the Ollama PC

```bash
ollama pull qwen2.5vl:3b
ollama serve
```

If the backend runs on another machine, set this in `backend/.env` using the Ollama PC's private LAN IP:

```env
WARDROBEOS_AI_ENABLED=true
WARDROBEOS_AI_PROVIDER=ollama
WARDROBEOS_OLLAMA_BASE_URL=http://<OLLAMA_PC_LAN_IP>:11434
WARDROBEOS_OLLAMA_VISION_MODEL=qwen2.5vl:3b
# Alternative thinking model (slower on CPU): qwen3-vl:4b
# WARDROBEOS_OLLAMA_THINK=false
```

Keep port `11434` private; use a LAN or VPN such as Tailscale and never expose it directly to the internet.

From the repo:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
alembic upgrade head
pytest -q
```

Start the API and worker in separate terminals:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
python -m app.jobs.worker
```

Upload a real image and poll the returned job ID:

```bash
curl -X POST \
  -F file=@/absolute/path/to/clothing.jpg \
  -F original_filename=clothing.jpg \
  http://localhost:8000/api/v1/ai/clothing-analysis

curl http://localhost:8000/api/v1/ai/jobs/<JOB_ID>
```

Expected flow: upload returns `202` and `queued`; the worker changes it to `running`; Ollama returns structured metadata; the job becomes `succeeded`; the client calls the apply endpoint after user confirmation.

## Notes

- AI work is asynchronous and the upload request does not wait for inference.
- Failed jobs retry up to the configured maximum and retain an error message.
- The small local model can return incomplete data; validation surfaces that failure instead of silently creating bad wardrobe data.
- Keep model selection in environment configuration.

## Verification

`pytest -q` passes all 30 tests in this development environment. The migration and mocked upload-to-queued-job flow also pass.
