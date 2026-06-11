"""Pydantic schemas for API request/response"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, EmailStr


# ─── Auth ─────────────────────────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    email: str
    password: str
    display_name: Optional[str] = None


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ─── Device ───────────────────────────────────────────────────────────────────

class DeviceRegisterRequest(BaseModel):
    device_name: str
    device_type: str  # "desktop" | "mobile"
    push_token: Optional[str] = None


class DeviceResponse(BaseModel):
    id: str
    device_name: str
    device_type: str
    last_seen_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ─── Thread ───────────────────────────────────────────────────────────────────

class ThreadResponse(BaseModel):
    id: str
    title: Optional[str] = None
    preview: Optional[str] = None
    model: Optional[str] = None
    tokens_used: Optional[int] = 0
    first_user_message: Optional[str] = None
    status: str = "active"
    created_at: Optional[int] = None
    updated_at: Optional[int] = None

    class Config:
        from_attributes = True


class ThreadListResponse(BaseModel):
    threads: List[ThreadResponse]
    total: int


# ─── Event ────────────────────────────────────────────────────────────────────

class EventResponse(BaseModel):
    id: int
    thread_id: str
    event_type: str
    sub_type: Optional[str] = None
    payload_json: Dict[str, Any]
    seq: int = 0
    client_timestamp: Optional[str] = None

    class Config:
        from_attributes = True


class EventListResponse(BaseModel):
    events: List[EventResponse]
    total: int


# ─── Sync ─────────────────────────────────────────────────────────────────────

class SyncUploadRequest(BaseModel):
    thread_id: str
    events: List[Dict[str, Any]]
    device_id: Optional[str] = None


class SyncUploadResponse(BaseModel):
    accepted: int
    thread_updated: bool
    message: str


class SyncStatusResponse(BaseModel):
    synced_threads: int
    pending_events: int
    last_sync_at: Optional[datetime] = None


# ─── User ─────────────────────────────────────────────────────────────────────

class UserProfileResponse(BaseModel):
    id: str
    email: str
    display_name: Optional[str] = None
    created_at: Optional[datetime] = None
    device_count: int = 0
    thread_count: int = 0

    class Config:
        from_attributes = True
