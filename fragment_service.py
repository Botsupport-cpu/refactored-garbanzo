"""Парсинг Fragment"""
import requests
import re

class FragmentService:
    BASE = "https://fragment.com"

    @classmethod
    def get_username_info(cls, username: str) -> dict:
        username = username.lstrip("@").strip().lower()
        url = f"{cls.BASE}/username/{username}"
        try:
            resp = requests.get(url, timeout=15, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
            })
            text = resp.text
            is_auction = "auction" in text.lower() or "place bid" in text.lower()
            price = None
            patterns = [
                r'"price":"(\d+)"',
                r'data-price="(\d+)"',
                r'>([\d\.]+)\s*TON<',
            ]
            for pat in patterns:
                m = re.search(pat, text)
                if m:
                    raw = m.group(1)
                    if raw.isdigit():
                        price = int(raw) / 1e9
                    else:
                        price = float(raw)
                    break
            available = "buy" in text.lower() or "place bid" in text.lower() or "auction" in text.lower()
            return {"available": available, "price_ton": price, "auction": is_auction, "error": None}
        except Exception as e:
            return {"available": False, "price_ton": None, "auction": False, "error": str(e)}

    @classmethod
    def estimate_price(cls, username: str) -> float:
        u = username.lstrip("@").strip().lower()
        length = len(u)
        if length == 4:
            base = 10.0
        elif length == 5:
            base = 5.0
        elif length <= 7:
            base = 2.0
        else:
            base = 1.0
        info = cls.get_username_info(u)
        if info["price_ton"]:
            return info["price_ton"]
        return base
