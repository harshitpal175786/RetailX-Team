"""Shared deterministic identity and small-data checks."""
from datetime import datetime
from decimal import Decimal, InvalidOperation
import hashlib
import json


def record_key(batch_id, entity, file_id, row_no):
    if not batch_id or not entity or not file_id or row_no < 1:
        raise ValueError("Invalid record identity")
    encoded = json.dumps([batch_id, entity, file_id, row_no], separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def sales_preview(row):
    """Small-data diagnostic only. Oracle decides final outcomes."""
    errors = []
    if any(not str(row.get(k) or "").strip() for k in ("transaction_id", "store_id", "product_id")):
        errors.append("REQUIRED_KEY")
    try:
        datetime.strptime(row.get("transaction_ts", ""), "%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError):
        errors.append("INVALID_DATE")
    if row.get("channel") not in ("Store", "Mobile", "Web"):
        errors.append("INVALID_CHANNEL")
    if row.get("payment_method") not in ("UPI", "NetBanking", "Cash", "Card"):
        errors.append("INVALID_PAYMENT")
    try:
        q, p, d, gross, net = (Decimal(str(row[k])) for k in
                               ("quantity", "unit_price", "discount_pct", "gross_amount", "net_amount"))
        if not all(v.is_finite() for v in (q, p, d, gross, net)):
            raise InvalidOperation
        if q <= 0 or q != q.to_integral_value():
            errors.append("INVALID_QUANTITY")
        if p <= 0 or not 0 <= d <= 1:
            errors.append("INVALID_AMOUNT")
        if abs(gross - (q * p).quantize(Decimal(".01"))) > Decimal(".01") or abs(
                net - (gross * (1-d)).quantize(Decimal(".01"))) > Decimal(".01"):
            errors.append("AMOUNT_MISMATCH")
    except (KeyError, InvalidOperation, ValueError, TypeError):
        errors.append("INVALID_NUMBER")
    return errors
