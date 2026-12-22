"""CLI entry point to seed RPF Desk RBAC, synthetic posts, users, and sample register."""

from app.core.database import SessionLocal
from app.services.seed_service import seed_rbac_and_demo_data


def main() -> None:
    with SessionLocal() as db:
        result = seed_rbac_and_demo_data(db, include_demo_sheet=True)
        print(f"Seed complete: {result}")


if __name__ == "__main__":
    main()
