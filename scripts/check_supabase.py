
from backend.app.db.supabase import get_admin_client


def main():
    try:
        client = get_admin_client()

        client.auth.admin.list_users(
            page=1,
            per_page=1,
        )

        print("[SUCCESS] Supabase connection established.")
        print("[SUCCESS] Admin authentication verified.")

    except Exception as exc:
        print("[FAILED] Supabase connection failed.")
        print(f"Error type: {type(exc).__name__}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
