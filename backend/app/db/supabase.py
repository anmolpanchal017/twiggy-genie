import os

from functools import lru_cache

from supabase import Client, create_client

from backend.app.core.config import get_settings


def create_auth_client() -> Client:
    settings = get_settings()

    return create_client(
        settings.supabase_url,
        settings.supabase_anon_key.get_secret_value(),
    )


@lru_cache
def get_admin_client() -> Client:
    settings = get_settings()

    return create_client(
        settings.supabase_url,
        settings.supabase_service_role_key.get_secret_value(),
    )



def create_user_client(access_token: str) -> Client:
    client = create_auth_client()

    client.postgrest.auth(access_token)

    return client

if os.getenv("TWIGGY_LOCAL_DEMO") == "1":
    from backend.app.db.demo import Local
    create_auth_client = get_admin_client = create_user_client = Local
