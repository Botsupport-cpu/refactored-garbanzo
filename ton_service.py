"""Работа с TON блокчейном через TON Center API"""
import requests
import time

class TONService:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://toncenter.com/api/v2"

    def _get(self, method: str, params: dict = None):
        url = f"{self.base_url}/{method}"
        p = params or {}
        if self.api_key:
            p["api_key"] = self.api_key
        try:
            resp = requests.get(url, params=p, timeout=15)
            return resp.json()
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def get_transactions(self, address: str, limit: int = 10):
        return self._get("getTransactions", {
            "address": address,
            "limit": limit,
            "archival": 1
        })

    def verify_payment(self, address: str, expected_nano: int, comment: str = None, lookback_minutes: int = 30):
        data = self.get_transactions(address, limit=20)
        if not data.get("ok"):
            return {"paid": False, "error": data.get("error", "Unknown")}

        txs = data.get("result", [])
        now = time.time()
        for tx in txs:
            in_msg = tx.get("in_msg", {})
            if not in_msg:
                continue
            value = int(in_msg.get("value", 0))
            tx_time = int(tx.get("utime", 0))
            tx_comment = in_msg.get("message", "")
            if value >= expected_nano and (now - tx_time) <= lookback_minutes * 60:
                if comment and comment not in tx_comment:
                    continue
                return {
                    "paid": True,
                    "amount_ton": value / 1e9,
                    "tx_hash": tx.get("transaction_id", {}).get("hash", ""),
                    "comment": tx_comment
                }
        return {"paid": False}
