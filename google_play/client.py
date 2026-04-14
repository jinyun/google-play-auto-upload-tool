import os
import time
from typing import Optional, Callable
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google_play.models import Profile, ProgressUpdate
from google_play.exceptions import (
    AuthenticationError,
    UploadError,
    SignTimeoutError,
    DownloadError,
)


class GooglePlayClient:
    API_VERSION = "v3"
    SCOPES = ["https://www.googleapis.com/auth/androidpublisher"]

    def __init__(
        self,
        profile: Profile,
        progress_callback: Optional[Callable] = None
    ):
        if not profile.package_name:
            raise ValueError("package_name is required")
        if not profile.service_account_json:
            raise ValueError("service_account_json is required")
        if not os.path.exists(profile.service_account_json):
            raise FileNotFoundError(
                f"Service account JSON not found: {profile.service_account_json}"
            )

        self.profile = profile
        self.progress_callback = progress_callback
        self._credentials = None
        self._service = None
        self._edit_id: Optional[str] = None

    def _send_progress(self, status: str, progress: int, message: str, **kwargs):
        if self.progress_callback:
            self.progress_callback(ProgressUpdate(
                task_id="",
                status=status,
                progress=progress,
                message=message,
                **kwargs
            ))

    @property
    def service(self):
        if self._service is None:
            self._credentials = service_account.Credentials.from_service_account_file(
                self.profile.service_account_json,
                scopes=self.SCOPES,
            )
            self._service = build(
                "androidpublisher",
                self.API_VERSION,
                credentials=self._credentials,
                cache_discovery=False,
            )
        return self._service

    def create_edit(self) -> str:
        self._send_progress("uploading", 10, "创建编辑...")
        edit = self.service.edits().insert(
            packageName=self.profile.package_name,
            body={}
        ).execute()
        self._edit_id = edit['id']
        return self._edit_id

    def upload_aab(self, aab_path: str) -> dict:
        if not os.path.exists(aab_path):
            raise FileNotFoundError(f"AAB file not found: {aab_path}")

        if self._edit_id is None:
            self.create_edit()

        self._send_progress("uploading", 30, "上传 AAB 文件...")

        media = MediaFileUpload(aab_path, resumable=True)
        bundle = self.service.edits().bundles().upload(
            editId=self._edit_id,
            packageName=self.profile.package_name,
            media_body=media,
        ).execute()

        self._send_progress("uploading", 50, "上传完成，提交发布...")
        return bundle

    def commit_edit(self):
        if self._edit_id is None:
            raise UploadError("No edit to commit")

        self.service.edits().commit(
            editId=self._edit_id,
            packageName=self.profile.package_name,
        ).execute()

        self._send_progress("signing", 70, "等待 Google 签名...")

    def wait_for_signing(
        self, timeout: int = 600, poll_interval: int = 30
    ) -> dict:
        start_time = time.time()

        while time.time() - start_time < timeout:
            tracks = self.service.edits().tracks().list(
                editId=self._edit_id,
                packageName=self.profile.package_name,
            ).execute()

            for track in tracks.get('tracks', []):
                for release in track.get('releases', []):
                    if 'versionCodes' in release:
                        version_code = release['versionCodes'][0]
                        self._send_progress(
                            "signing", 85,
                            f"签名完成 (版本号: {version_code})"
                        )
                        return {
                            'version_code': version_code,
                            'status': release.get('status'),
                            'track': track['track'],
                        }

            elapsed = int(time.time() - start_time)
            self._send_progress(
                "signing", 70 + int((elapsed / timeout) * 15),
                f"等待签名中... ({elapsed}s)"
            )
            time.sleep(poll_interval)

        raise SignTimeoutError(
            f"Timeout waiting for APK signing after {timeout}s"
        )

    def get_download_link(self, version_code: int) -> str:
        apks = self.service.edits().apks().list(
            editId=self._edit_id,
            packageName=self.profile.package_name,
        ).execute()

        for apk in apks.get('apks', []):
            if apk.get('versionCode') == version_code:
                return apk.get('download', {}).get('url')

        raise DownloadError(f"APK with version code {version_code} not found")

    def download_apk(self, version_code: int, output_path: str):
        self._send_progress("signing", 95, "下载签名 APK...")

        url = self.get_download_link(version_code)
        response = self.service._http.request(url, "GET")

        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, 'wb') as f:
            f.write(response[1])

    def cleanup(self):
        if self._edit_id:
            try:
                self.service.edits().delete(
                    editId=self._edit_id,
                    packageName=self.profile.package_name,
                ).execute()
            except Exception:
                pass
            self._edit_id = None

    def upload_and_download(
        self,
        task_id: str,
        aab_path: str,
        output_path: str,
        timeout: int = 600
    ) -> dict:
        try:
            self.upload_aab(aab_path)
            self.commit_edit()
            sign_info = self.wait_for_signing(timeout=timeout)
            self.download_apk(sign_info['version_code'], output_path)

            self._send_progress(
                "completed", 100, "完成！",
                apk_path=output_path
            )

            return {'status': 'success', 'version_code': sign_info['version_code']}
        finally:
            self.cleanup()
