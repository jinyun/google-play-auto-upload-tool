import os
import asyncio
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, Form
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from typing import List

from core.config_manager import ConfigManager
from core.task_manager import TaskManager
from google_play.models import Profile, UploadTask

app = FastAPI(title="Google Play 上传工具")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=TEMPLATES_DIR)

config_manager = ConfigManager(os.path.join(BASE_DIR, "config.yaml"))
task_manager = TaskManager(config_manager)


@app.get("/", response_class=HTMLResponse)
async def index():
    profiles = config_manager.get_profiles()
    tasks = task_manager.get_all_tasks()[-10:][::-1]
    return templates.TemplateResponse("index.html", {
        "request": {},
        "profiles": profiles,
        "tasks": tasks
    })


@app.get("/config", response_class=HTMLResponse)
async def config_page():
    profiles = config_manager.get_profiles()
    return templates.TemplateResponse("config.html", {
        "request": {},
        "profiles": profiles
    })


@app.get("/history", response_class=HTMLResponse)
async def history():
    tasks = task_manager.get_all_tasks()[::-1]
    return templates.TemplateResponse("history.html", {
        "request": {},
        "tasks": tasks
    })


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    await task_manager.register_websocket(websocket)
    try:
        while True:
            data = await websocket.receive_text()
    except WebSocketDisconnect:
        await task_manager.unregister_websocket(websocket)


@app.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    profile: str = Form(...)
):
    if not file.filename.endswith('.aab'):
        return {"error": "只支持 AAB 文件"}

    upload_dir = os.path.join(BASE_DIR, "uploads")
    os.makedirs(upload_dir, exist_ok=True)

    file_path = os.path.join(upload_dir, file.filename)
    with open(file_path, "wb") as f:
        content = await file.read()
        f.write(content)

    task = await task_manager.create_task(
        file_name=file.filename,
        file_path=file_path,
        profile_name=profile
    )

    asyncio.create_task(task_manager.execute_task(task))

    return {"task_id": task.id, "message": "上传任务已创建"}


@app.post("/upload/batch")
async def upload_batch(
    file: UploadFile = File(...),
):
    if not file.filename.endswith('.csv'):
        return {"error": "只支持 CSV 文件"}

    upload_dir = os.path.join(BASE_DIR, "uploads")
    os.makedirs(upload_dir, exist_ok=True)

    csv_path = os.path.join(upload_dir, file.filename)
    content = await file.read()
    with open(csv_path, "wb") as f:
        f.write(content)

    import csv
    tasks_created = []
    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            file_path = row.get('file', '').strip()
            profile = row.get('profile', '').strip()
            if file_path and profile:
                full_path = os.path.join(upload_dir, file_path)
                if os.path.exists(full_path):
                    task = await task_manager.create_task(
                        file_name=file_path,
                        file_path=full_path,
                        profile_name=profile
                    )
                    asyncio.create_task(task_manager.execute_task(task))
                    tasks_created.append(task.id)

    return {"tasks": tasks_created, "message": f"创建了 {len(tasks_created)} 个任务"}


@app.get("/task/{task_id}")
async def get_task(task_id: str):
    task = task_manager.get_task(task_id)
    if not task:
        return {"error": "任务不存在"}
    return task.to_dict()


@app.get("/download/{task_id}")
async def download_apk(task_id: str):
    task = task_manager.get_task(task_id)
    if not task or not task.apk_path:
        return {"error": "文件不存在"}
    return FileResponse(
        task.apk_path,
        media_type="application/vnd.android.package-archive",
        filename=os.path.basename(task.apk_path)
    )


@app.post("/config/profile")
async def add_profile(
    name: str = Form(...),
    package_name: str = Form(...),
    service_account_json: str = Form(...),
    proxy_enabled: bool = Form(False),
    proxy_type: str = Form("http"),
    proxy_host: str = Form(""),
    proxy_port: int = Form(0),
):
    profile = Profile(
        name=name,
        package_name=package_name,
        service_account_json=service_account_json,
        proxy_enabled=proxy_enabled,
        proxy_type=proxy_type,
        proxy_host=proxy_host,
        proxy_port=proxy_port,
    )
    config_manager.add_profile(profile)
    return {"message": "配置添加成功"}


@app.delete("/config/profile/{name}")
async def delete_profile(name: str):
    config_manager.delete_profile(name)
    return {"message": "配置删除成功"}


@app.get("/api/profiles")
async def get_profiles():
    profiles = config_manager.get_profiles()
    return {name: p.to_dict() for name, p in profiles.items()}


@app.get("/api/tasks")
async def get_tasks():
    tasks = task_manager.get_all_tasks()
    return [t.to_dict() for t in tasks]
