from django.core.cache import cache

ITEMS_CACHE_VERSION_KEY = "inventory:items_cache_version"
ITEMS_CACHE_TTL_SECONDS = 300


def get_items_cache_version() -> int:
    """Return the current cache version for items list queries."""
    version = cache.get(ITEMS_CACHE_VERSION_KEY)
    if version is None:
        cache.set(ITEMS_CACHE_VERSION_KEY, 1, timeout=None)
        return 1
    return int(version)


def build_items_cache_key(
    search: str | None,
    category_id: int | None,
    condition: str | None,
) -> str:
    """Build a deterministic cache key scoped by filter parameters and cache version."""
    version = get_items_cache_version()
    norm_search = (search or "").strip().lower()
    norm_cat = str(category_id) if category_id is not None else ""
    norm_cond = (condition or "").strip().lower()
    return f"inventory:items:v{version}:s={norm_search}:c={norm_cat}:cond={norm_cond}"


def invalidate_items_cache() -> None:
    """Invalidate all cached item list variants by bumping the version counter."""
    try:
        cache.incr(ITEMS_CACHE_VERSION_KEY)
    except ValueError:
        cache.set(ITEMS_CACHE_VERSION_KEY, 2, timeout=None)
