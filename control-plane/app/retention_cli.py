import argparse
import json

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.services.retention import (
    export_snapshot,
    migrate_snapshot,
    retention_store,
    stage_snapshot,
)
from app.settings import Settings


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Tier an eligible fact snapshot export"
    )
    parser.add_argument("run_id", type=int)
    parser.add_argument("--stage", action="store_true")
    args = parser.parse_args()
    config = Settings()
    engine = create_engine(config.database_url)
    try:
        with Session(engine) as session, session.begin():
            if engine.dialect.name == "postgresql":
                session.execute(
                    text("SELECT pg_advisory_xact_lock(946805, :run_id)"),
                    {"run_id": args.run_id},
                )
            days = 0 if args.stage else config.retention_min_age_days
            data = export_snapshot(session, args.run_id, days)
            action = stage_snapshot if args.stage else migrate_snapshot
            result = action(retention_store(config), args.run_id, data)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    finally:
        engine.dispose()
    print(json.dumps(result))


if __name__ == "__main__":
    main()
