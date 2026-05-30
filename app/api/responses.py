def success_response(data, meta: dict | None = None):
    return {
        "success": True,
        "data": data,
        "meta": meta or {},
    }
