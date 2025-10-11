import uvicorn
from fastapi import FastAPI, UploadFile, File, HTTPException
from sse_starlette import EventSourceResponse
from starlette.staticfiles import StaticFiles
from pathlib import Path
import tempfile
import docx2txt
import fitz  # PyMuPDF for PDF

from core.database import Base, engine
from service.task_service import Prompt, get_history_page, new_task
from service.tts_service import audio_generator
from service.vllm_service import text_generator

app = FastAPI()
app.mount("/output", StaticFiles(directory="output"), name="output")
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")
app.mount("/", StaticFiles(directory=".", html=True), name="static")

Base.metadata.create_all(bind=engine)

@app.post("/task")
async def create_task(prompt: Prompt):
    task_id = new_task(prompt)
    return {"task_id": task_id}

@app.get("/v1/stream/text")
def stream_text(task_id: str):
    return EventSourceResponse(text_generator(task_id))

@app.get("/v1/stream/audio")
def stream_audio(task_id: str):
    return EventSourceResponse(audio_generator(task_id))

@app.get("/v1/histories")
def get_histories(page: int, size: int):
    return get_history_page(page, size)

@app.get("/api/voices")
def get_voice_list():
    voice_dir = Path("voice")
    if not voice_dir.exists():
        voice_dir.mkdir(exist_ok=True)
    voices = [str(f.relative_to(voice_dir)) for f in voice_dir.glob("*.wav")]
    return voices

@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    try:
        # 确保 uploads 目录存在
        upload_dir = Path("uploads")
        upload_dir.mkdir(exist_ok=True)
        
        # 生成文件路径
        file_path = upload_dir / file.filename
        
        # 保存上传的文件
        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)
        
        # 返回相对路径
        return {"file_path": str(file_path)}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)