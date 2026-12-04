import hashlib
import hmac
import secrets
import threading
import time

from fastapi import HTTPException

from app.bloom import UsernameBloomFilter as bloom
from app.email_validation import is_valid_email
from app.repositories.driver_repo import driverRepo

PASSWORD_HASH_ITERATIONS = 310_000
SESSION_TTL_SECONDS = 3600


class driverService:
    def __init__(
        self,
        repo: driverRepo = driverRepo(),
        bloom_filter: bloom = bloom(1000, 0.01),
    ):
        self.repo = repo
        self.bloom_filter = bloom_filter
        for driver in self.repo.get_all_drivers():
            self.bloom_filter.add(driver["username"])

        self._sessions: dict[str, dict] = {}
        self._sessions_lock = threading.Lock()

    def get_drivers(self) -> list:
        return self.repo.get_all_drivers()

    def create_driver(self, driver_data: dict) -> dict:
        self.check_required_fields(driver_data)
        self.validate_email(driver_data.get("emailAddress"))
        self.validate_password(driver_data.get("password"))
        self.validate_username(driver_data.get("username"))

        payload = dict(driver_data)
        payload["password"] = self._hash_password(payload["password"])
        self.bloom_filter.add(payload["username"])
        return self.repo.add_driver(payload)

    def update_driver(self, dId: int, update_data: dict):
        existing = self.repo.get_drivers_by_id(dId)
        if existing is None:
            raise HTTPException(status_code=404, detail="Driver account not found")

        self.check_required_fields(update_data)
        self.validate_email(update_data.get("emailAddress"))
        self.validate_password(update_data.get("password"))

        if update_data.get("username") != existing.get("username"):
            self.validate_username(update_data.get("username"))
            self.bloom_filter.add(update_data["username"])

        payload = dict(update_data)
        payload["password"] = self._hash_password(payload["password"])
        return self.repo.update_driver(dId, payload)

    def get_drivers_by_id(self, dId: int):
        return self.repo.get_drivers_by_id(dId)

    @staticmethod
    def _hash_password(password: str) -> str:
        salt = secrets.token_bytes(16)
        password_hash = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, PASSWORD_HASH_ITERATIONS
        )
        return (
            f"pbkdf2_sha256${PASSWORD_HASH_ITERATIONS}"
            f"${salt.hex()}${password_hash.hex()}"
        )

    def authenticate_driver(self, username: str, password: str) -> dict | None:
        drivers = self.repo.get_by_field("username", username)
        driver = drivers[0] if drivers else None
        if driver is None or driver.get("active", True) is False:
            return None
        if not self._verify_password(password, driver.get("password", "")):
            return None

        access_token = secrets.token_urlsafe(32)
        expires_at = time.time() + SESSION_TTL_SECONDS
        session = {
            "username": driver["username"],
            "role": "driver",
            "dId": driver["dId"],
            "expiresAt": expires_at,
        }
        with self._sessions_lock:
            self._remove_expired_sessions(time.time())
            self._sessions[self._token_key(access_token)] = session

        return {
            **{key: session[key] for key in ("username", "role", "dId")},
            "accessToken": access_token,
            "tokenType": "bearer",
            "expiresIn": SESSION_TTL_SECONDS,
        }

    def get_session(self, access_token: str) -> dict | None:
        now = time.time()
        token_key = self._token_key(access_token)
        with self._sessions_lock:
            self._remove_expired_sessions(now)
            session = self._sessions.get(token_key)
            if session is None:
                return None
            return {key: value for key, value in session.items() if key != "expiresAt"}

    def revoke_session(self, access_token: str) -> None:
        with self._sessions_lock:
            self._sessions.pop(self._token_key(access_token), None)

    @staticmethod
    def _token_key(access_token: str) -> str:
        return hashlib.sha256(access_token.encode("utf-8")).hexdigest()

    def _remove_expired_sessions(self, now: float) -> None:
        expired = [
            token_key
            for token_key, session in self._sessions.items()
            if session["expiresAt"] <= now
        ]
        for token_key in expired:
            del self._sessions[token_key]

    @staticmethod
    def _verify_password(password: str, stored_hash: str) -> bool:
        try:
            algorithm, iterations, salt_hex, expected_hash_hex = stored_hash.split("$", 3)
            if algorithm != "pbkdf2_sha256" or int(iterations) != PASSWORD_HASH_ITERATIONS:
                return False
            salt = bytes.fromhex(salt_hex)
            expected_hash = bytes.fromhex(expected_hash_hex)
        except (AttributeError, ValueError):
            return False

        actual_hash = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, PASSWORD_HASH_ITERATIONS
        )
        return hmac.compare_digest(actual_hash, expected_hash)

    @staticmethod
    def validate_email(email: str):
        if not is_valid_email(email):
            raise HTTPException(status_code=422, detail="Unacceptable email")

    @staticmethod
    def check_required_fields(driver: dict):
        required_fields = ["Address", "emailAddress", "phoneNumber", "username", "password"]
        if any(not driver.get(field) for field in required_fields):
            raise HTTPException(status_code=422, detail="missing required fields")

    @staticmethod
    def validate_password(password: str):
        if len(password) <= 5 or password.lower() == password:
            raise HTTPException(
                status_code=422,
                detail="Unacceptable password ensure it is longer than 5 characters and has at least 1 uppercase letter",
            )

    def validate_username(self, username: str):
        if self.bloom_filter.might_exist(username):
            raise HTTPException(status_code=422, detail="Username is already taken")

    def deactivate_driver(self, dId: int) -> None:
        account = self.repo.get_drivers_by_id(dId)
        if account is None or account.get("active", True) is False:
            raise HTTPException(status_code=404, detail="Active driver account not found")

        updated_driver = self.repo.update_driver(dId, {"active": False})
        if updated_driver is None:
            raise HTTPException(status_code=404, detail="Driver account not found")

        with self._sessions_lock:
            driver_tokens = [
                token_key
                for token_key, session in self._sessions.items()
                if str(session["dId"]) == str(dId)
            ]
            for token_key in driver_tokens:
                del self._sessions[token_key]


driver_service = driverService()