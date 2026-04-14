from dataclasses import dataclass, field
from typing import Optional, Dict, List
from enum import Enum
from datetime import datetime
import uuid


class TaskStatus(Enum):
    PENDING = "pending"
    UPLOADING = "uploading"
    SIGNING = "signing"
    COMPLETED = "completed"
    FAILED = "failed"


class Profile:
    def __init__(
        self,
        name: str,
        package_name: str,
        service_account_json: str,
        proxy_enabled: bool = False,
        proxy_type: str = "http",
        proxy_host: str = "",
        proxy_port: int = 0,
    ):
        self.name = name
        self.package_name = package_name
        self.service_account_json = service_account_json
        self.proxy_enabled = proxy_enabled
        self.proxy_type = proxy_type
        self.proxy_host = proxy_host
        self.proxy_port = proxy_port

    @classmethod
    def from_dict(cls, name: str, data: dict) -> 'Profile':
        gp = data.get('google_play', {})
        proxy = data.get('proxy', {})
        return cls(
            name=name,
            package_name=gp.get('package_name', ''),
            service_account_json=gp.get('service_account_json', ''),
            proxy_enabled=proxy.get('enabled', False),
            proxy_type=proxy.get('type', 'http'),
            proxy_host=proxy.get('host', ''),
            proxy_port=proxy.get('port', 0),
        )

    def to_dict(self) -> dict:
        return {
            'google_play': {
                'package_name': self.package_name,
                'service_account_json': self.service_account_json,
            },
            'proxy': {
                'enabled': self.proxy_enabled,
                'type': self.proxy_type,
                'host': self.proxy_host,
                'port': self.proxy_port,
            }
        }


@dataclass
class UploadTask:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    file_name: str = ""
    file_path: str = ""
    profile_name: str = ""
    status: TaskStatus = TaskStatus.PENDING
    progress: int = 0
    message: str = ""
    apk_path: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'file_name': self.file_name,
            'profile_name': self.profile_name,
            'status': self.status.value,
            'progress': self.progress,
            'message': self.message,
            'apk_path': self.apk_path,
            'error_message': self.error_message,
            'created_at': self.created_at.isoformat(),
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
        }


@dataclass
class ProgressUpdate:
    task_id: str
    status: str
    progress: int
    message: str
    apk_path: Optional[str] = None
    error: Optional[str] = None

    def to_json(self) -> dict:
        data = {
            'task_id': self.task_id,
            'status': self.status,
            'progress': self.progress,
            'message': self.message,
        }
        if self.apk_path:
            data['apk_path'] = self.apk_path
        if self.error:
            data['error'] = self.error
        return data
