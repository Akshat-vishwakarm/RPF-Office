"""CLI entry point to seed synthetic demonstration data idempotently."""

from app.core.database import SessionLocal
from app.services.seed_service import seed_demo_data


def main() -> None:
    with SessionLocal() as db:
        seed_demo_data(db, include_sample_roster=True)
    print("Synthetic demonstration data seeded successfully.")


if __name__ == "__main__":
    main()
