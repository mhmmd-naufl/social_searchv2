"""Helper serialisasi dokumen MongoDB ke JSON yang bisa dikirim API."""

from bson import ObjectId


def fix_objectid(data):
    """Ubah ObjectId MongoDB menjadi string agar bisa di-serialize JSON."""
    if isinstance(data, list):
        return [fix_objectid(item) for item in data]
    if isinstance(data, dict):
        return {
            key: str(value) if isinstance(value, ObjectId) else fix_objectid(value)
            for key, value in data.items()
        }
    return data
