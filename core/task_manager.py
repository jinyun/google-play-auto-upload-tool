import asyncio
import os
from typing import Dict, List, Optional
from datetime import datetime
from google_play.models import UploadTask, TaskStatus, ProgressUpdate
from google_play.client import GooglePlayClient
from proxy.manager import ProxyManager


class TaskManager:
    def __init__(self, config_manager):
        self.config_manager = config_manager
        self.tasks: Dict[str, UploadTask] = {}
        self.websockets: List = []
        self.output_dir = config_manager.output_dir
        self.lock = asyncio.Lock()

    async def register_websocket(self, websocket):
        self.websockets.append(websocket)

    async def unregister_websocket(self, websocket):
        if websocket in self.websockets:
            self.websockets.remove(websocket)

    async def broadcast_progress(self, update: ProgressUpdate):
        if self.websockets:
            message = update.to_json()
            for ws in self.websockets[:]:
                try:
                    await ws.send_json(message)
                except Exception:
                    self.websockets.remove(ws)

    async def create_task(
        self,
        file_name: str,
        file_path: str,
        profile_name: str
    ) -> UploadTask:
        task = UploadTask(
            file_name=file_name,
            file_path=file_path,
            profile_name=profile_name,
            status=TaskStatus.PENDING,
            progress=0,
            message="等待处理..."
        )
        self.tasks[task.id] = task
        return task

    async def execute_task(self, task: UploadTask):
        async def progress_callback(update: ProgressUpdate):
            update.task_id = task.id
            task.status = TaskStatus(update.status)
            task.progress = update.progress
            task.message = update.message
            if update.apk_path:
                task.apk_path = update.apk_path
            if update.error:
                task.error_message = update.error
            await self.broadcast_progress(update)

        profile = self.config_manager.get_profile(task.profile_name)
        if not profile:
            task.status = TaskStatus.FAILED
            task.error_message = f"Profile '{task.profile_name}' not found"
            await self.broadcast_progress(ProgressUpdate(
                task_id=task.id,
                status="failed",
                progress=0,
                message="配置不存在",
                error=task.error_message
            ))
            return

        proxy = None
        client = None

        try:
            task.status = TaskStatus.UPLOADING
            task.message = "初始化..."

            if profile.proxy_enabled:
                proxy = ProxyManager(
                    host=profile.proxy_host,
                    port=profile.proxy_port,
                    proxy_type=profile.proxy_type,
                )

            client = GooglePlayClient(profile, progress_callback)

            basename = os.path.basename(task.file_name)
            apk_name = f"{os.path.splitext(basename)[0]}_{profile.name}.apk"
            apk_path = os.path.join(self.output_dir, apk_name)
            os.makedirs(self.output_dir, exist_ok=True)

            await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: client.upload_and_download(
                    task_id=task.id,
                    aab_path=task.file_path,
                    output_path=apk_path,
                    timeout=self.config_manager.default_timeout
                )
            )

            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.now()

        except Exception as e:
            task.status = TaskStatus.FAILED
            task.error_message = str(e)
            await self.broadcast_progress(ProgressUpdate(
                task_id=task.id,
                status="failed",
                progress=0,
                message="上传失败",
                error=str(e)
            ))

        finally:
            if proxy:
                proxy.close()
            if client:
                client.cleanup()

    def get_task(self, task_id: str) -> Optional[UploadTask]:
        return self.tasks.get(task_id)

    def get_all_tasks(self) -> List[UploadTask]:
        return list(self.tasks.values())

    def get_active_tasks(self) -> List[UploadTask]:
        return [
            t for t in self.tasks.values()
            if t.status in [TaskStatus.UPLOADING, TaskStatus.SIGNING]
        ]
