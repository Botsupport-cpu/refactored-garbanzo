"""Проверка username через Telegram (t.me)"""
import requests

class TelegramService:
    @staticmethod
    def check_username(username: str) -> dict:
        username = username.lstrip("@").strip().lower()
        if len(username) < 5:
            return {"available": False, "reason": "Слишком короткий (минимум 5 символов)"}

        url = f"https://t.me/{username}"
        try:
            resp = requests.get(url, timeout=15, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
            })
            text = resp.text
            if "tgme_page_extra" in text or "tgme_username_link" in text:
                return {"available": False, "reason": "occupied"}
            return {"available": True, "username": username}
        except Exception as e:
            return {"available": False, "error": str(e)}
