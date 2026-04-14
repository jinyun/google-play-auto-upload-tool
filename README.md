# Google Play 自动上传工具

通过 Web 界面上传 AAB 到 Google Play，自动获取签名 APK。

## 快速开始

### 开发环境

```bash
pip install -r requirements.txt
uvicorn app:app --reload
# 访问 http://localhost:8000
```

### Docker 部署

```bash
docker build -t google-play-uploader .
docker run -d -p 8000:8000 -v $(pwd)/output:/app/output -v $(pwd)/credentials:/app/credentials google-play-uploader
```

## 功能

- Web 界面上传 AAB
- 实时进度显示 (WebSocket)
- 多账号支持
- 代理切换
- 批量上传

## 配置

首次使用请参考 `setup-guide.md`
