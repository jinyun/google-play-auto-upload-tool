class GooglePlayUploadError(Exception):
    pass


class AuthenticationError(GooglePlayUploadError):
    pass


class UploadError(GooglePlayUploadError):
    pass


class SignTimeoutError(GooglePlayUploadError):
    pass


class DownloadError(GooglePlayUploadError):
    pass


class ProxyError(GooglePlayUploadError):
    pass
