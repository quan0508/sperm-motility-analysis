import os
import requests
from requests.exceptions import ConnectionError, Timeout, RequestException

BASE_URL = os.getenv("FRONTEND_API_BASE", "http://localhost:8000")


class APIError(Exception):
    """Custom API error with clear user-facing messages"""
    def __init__(self, message: str, status_code: int = None):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)


def _auth_headers(token: str | None):
    h = {"Accept": "application/json"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _handle_response(r: requests.Response):
    """Centralized error handling for API responses"""
    try:
        r.raise_for_status()
        return r.json()
    except requests.exceptions.HTTPError:
        try:
            error_detail = r.json().get("detail", r.text)
        except:
            error_detail = r.text or f"HTTP {r.status_code}"
        
        if r.status_code == 400:
            raise APIError(error_detail, 400)
        elif r.status_code == 401:
            raise APIError(error_detail, 401)
        elif r.status_code == 404:
            raise APIError(error_detail, 404)
        elif r.status_code == 503:
            raise APIError(error_detail, 503)
        else:
            raise APIError(f"Server error: {error_detail}", r.status_code)


def register(email: str, password: str):
    try:
        r = requests.post(f"{BASE_URL}/auth/register", json={"email": email, "password": password}, timeout=10)
        return _handle_response(r)
    except (ConnectionError, Timeout):
        raise APIError("Cannot reach API. Check that backend is running.")
    except APIError:
        raise
    except Exception as e:
        raise APIError(f"Registration failed: {str(e)}")


def login(email: str, password: str):
    try:
        r = requests.post(f"{BASE_URL}/auth/login", data={"username": email, "password": password}, timeout=10)
        return _handle_response(r)
    except (ConnectionError, Timeout):
        raise APIError("Cannot reach API. Check that backend is running.")
    except APIError:
        raise
    except Exception as e:
        raise APIError(f"Login failed: {str(e)}")


def upload_video(token: str, file_name: str, file_bytes: bytes, fps: float, um_per_px: float, notes: str | None = None):
    try:
        files = {"file": (file_name, file_bytes)}
        data = {"fps": str(fps), "microns_per_pixel": str(um_per_px)}
        if notes:
            data["notes"] = notes
        r = requests.post(f"{BASE_URL}/videos/", headers=_auth_headers(token), files=files, data=data, timeout=60)
        return _handle_response(r)
    except (ConnectionError, Timeout):
        raise APIError("Cannot reach API or upload timed out.")
    except APIError:
        raise
    except Exception as e:
        raise APIError(f"Upload failed: {str(e)}")


def create_job(token: str, video_id: str):
    try:
        r = requests.post(f"{BASE_URL}/jobs/analyze", headers=_auth_headers(token), json={"video_id": video_id}, timeout=10)
        return _handle_response(r)
    except (ConnectionError, Timeout):
        raise APIError("Cannot reach API.")
    except APIError:
        raise
    except Exception as e:
        raise APIError(f"Job creation failed: {str(e)}")


def get_job(token: str, job_id: str):
    try:
        r = requests.get(f"{BASE_URL}/jobs/{job_id}", headers=_auth_headers(token), timeout=10)
        return _handle_response(r)
    except (ConnectionError, Timeout):
        raise APIError("Cannot reach API.")
    except APIError:
        raise
    except Exception as e:
        raise APIError(f"Failed to get job status: {str(e)}")


def list_analyses(token: str, video_id: str | None = None):
    try:
        params = {"video_id": video_id} if video_id else None
        r = requests.get(f"{BASE_URL}/analyses/", headers=_auth_headers(token), params=params, timeout=10)
        return _handle_response(r)
    except (ConnectionError, Timeout):
        raise APIError("Cannot reach API.")
    except APIError:
        raise
    except Exception as e:
        raise APIError(f"Failed to list analyses: {str(e)}")


def get_analysis(token: str, analysis_id: str):
    try:
        r = requests.get(f"{BASE_URL}/analyses/{analysis_id}", headers=_auth_headers(token), timeout=10)
        return _handle_response(r)
    except (ConnectionError, Timeout):
        raise APIError("Cannot reach API.")
    except APIError:
        raise
    except Exception as e:
        raise APIError(f"Failed to get analysis: {str(e)}")


def get_asset_stream(token: str, asset_id: str) -> bytes:
    """Fetch an asset (e.g. preview image) and return its raw bytes.

    We avoid streaming here because the backend already streams the response in
    chunks; letting `requests` fully download the content simplifies error
    handling and avoids "Response ended prematurely" errors on some platforms.
    """
    try:
        r = requests.get(
            f"{BASE_URL}/assets/{asset_id}",
            headers=_auth_headers(token),
            timeout=30,
        )
        r.raise_for_status()
        return r.content
    except (ConnectionError, Timeout):
        raise APIError("Cannot reach API.")
    except requests.exceptions.HTTPError:
        raise APIError("Asset not found or access denied.")
    except Exception as e:
        raise APIError(f"Failed to get asset: {str(e)}")
