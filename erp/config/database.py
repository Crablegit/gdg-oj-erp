from urllib.parse import unquote, urlsplit

# The ERP's tables live in their own schema. Supabase exposes only "public" and "graphql_public" through
# its Data API, so nothing in "erp" can be reached with the publishable key.
SCHEMA = "erp"


def postgres_settings(url):
    """Django DATABASES entry for a postgres:// URL, such as the one in Supabase's Connect dialog."""
    try:
        parts = urlsplit(url)
        port = parts.port or 5432
    except ValueError:
        parts, port = None, None
    if not parts or parts.scheme not in ("postgres", "postgresql") or not parts.hostname:
        # Never echo the URL: it contains the database password.
        raise ValueError("DATABASE_URL trong .env phải có dạng postgresql://user:mật_khẩu@máy_chủ:cổng/tên_db, "
                         "và không còn dấu [ ] của mẫu [YOUR-PASSWORD].")
    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": unquote(parts.path.lstrip("/")) or "postgres",
        "USER": unquote(parts.username or ""),
        "PASSWORD": unquote(parts.password or ""),
        "HOST": parts.hostname,
        "PORT": port,
        "OPTIONS": {"options": f"-c search_path={SCHEMA}", "sslmode": "require",
                    # Poolers in transaction mode cannot keep server-side prepared statements.
                    "prepare_threshold": None},
        # Reuse connections: each new one to Supabase costs a TLS handshake across the network.
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
    }
