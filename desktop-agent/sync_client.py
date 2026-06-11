"""???????"""

import asyncio
import json as j
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

from config import (
    CLOUD_BASE_URL, EMAIL, PASSWORD,
    SYNC_BATCH_SIZE, MAX_RETRIES, RETRY_DELAY_SECONDS,
)

logger = logging.getLogger("codex-sync.client")


class SyncClient:
    """???????????"""

    def __init__(self, base_url: str = CLOUD_BASE_URL):
        self.base_url = base_url.rstrip("/")
        self.token: Optional[str] = None
        self.http = httpx.AsyncClient(timeout=30.0)

    async def authenticate(self, email: str, password: str) -> bool:
        try:
            resp = await self.http.post(
                f"{self.base_url}/api/auth/login",
                json={"email": email, "password": password},
            )
            if resp.status_code == 200:
                data = resp.json()
                self.token = data["access_token"]
                self.http.headers["Authorization"] = f"Bearer {self.token}"
                logger.info("Authentication successful")
                return True
            else:
                logger.error(f"Auth failed: {resp.status_code} {resp.text}")
                return False
        except httpx.RequestError as e:
            logger.error(f"Auth request failed: {e}")
            return False

    async def register_device(self, device_name: str, device_type: str = "desktop") -> Optional[str]:
        if not self.token:
            logger.warning("Not authenticated, skipping device registration")
            return None
        try:
            resp = await self.http.post(
                f"{self.base_url}/api/devices/register",
                json={"device_name": device_name, "device_type": device_type},
            )
            if resp.status_code in (200, 201):
                data = resp.json()
                did = str(data.get("id", "unknown"))[:8]
                logger.info(f"Device registered: {did}")
                return data.get("id")
            else:
                logger.warning(f"Device registration failed: {resp.status_code}")
                return None
        except httpx.RequestError as e:
            logger.warning(f"Device registration request failed: {e}")
            return None

    async def upload_events(self, thread_id: str, events: List[Dict],
                             seq_base: int = 0) -> Dict[str, Any]:
        if not self.token:
            return {"accepted": 0, "error": "Not authenticated"}
        total_accepted = 0
        for i in range(0, len(events), SYNC_BATCH_SIZE):
            batch = events[i:i + SYNC_BATCH_SIZE]
            for jdx, evt in enumerate(batch):
                evt["_seq"] = seq_base + i + jdx
            for attempt in range(MAX_RETRIES):
                try:
                    resp = await self.http.post(
                        f"{self.base_url}/api/sync/upload",
                        json={"thread_id": thread_id, "events": batch},
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        total_accepted += data.get("accepted", 0)
                        break
                    elif resp.status_code == 401:
                        logger.warning("Token expired, re-authenticating...")
                        await self.authenticate(EMAIL, PASSWORD)
                        continue
                    else:
                        logger.warning(f"Upload failed (attempt {attempt+1}): {resp.status_code}")
                        if attempt < MAX_RETRIES - 1:
                            await asyncio.sleep(RETRY_DELAY_SECONDS)
                except httpx.RequestError as e:
                    logger.warning(f"Upload network error (attempt {attempt+1}): {e}")
                    if attempt < MAX_RETRIES - 1:
                        await asyncio.sleep(RETRY_DELAY_SECONDS)
        return {"accepted": total_accepted}

    async def upload_thread(self, thread: Dict[str, Any], events: List[Dict]) -> Dict[str, Any]:
        thread_id = thread["id"]
        return await self.upload_events(thread_id, events)

    async def health_check(self) -> bool:
        try:
            resp = await self.http.get(f"{self.base_url}/health", timeout=5.0)
            return resp.status_code == 200
        except httpx.RequestError:
            return False

    async def close(self):
        await self.http.aclose()
