"""Smoke test for Hindsight Cloud / Server connectivity using credentials from .env."""

from __future__ import annotations

import sys

from hindsight_client import Hindsight

from app.config import get_settings


def main() -> int:
    settings = get_settings()

    if not settings.hindsight_configured:
        print("Hindsight smoke test skipped: HINDSIGHT_API_KEY in .env is missing or still a placeholder.")
        print(f"Configured URL: {settings.hindsight_url}")
        print("Update .env with a real HINDSIGHT_API_KEY to verify live Hindsight retain/recall/reflect.")
        return 1

    client = Hindsight(
        base_url=settings.hindsight_url,
        api_key=settings.hindsight_api_key,
        timeout=20.0,
    )

    try:
        print(f"Connecting to Hindsight at {settings.hindsight_url} (bank={settings.hindsight_bank_id})...")
        client.create_bank(
            bank_id=settings.hindsight_bank_id,
            name=settings.hindsight_bank_name,
        )
        client.retain(
            bank_id=settings.hindsight_bank_id,
            content="TEST: Growatt 5kW inverter at Kondapur reported Error 117. Resolved by replacing burnt 32A DC isolator switch.",
            tags=["growatt", "error-117", "kondapur"],
        )
        print("SUCCESS: Memory stored!")

        result = client.recall(
            bank_id=settings.hindsight_bank_id,
            query="What happened with Growatt Error 117?",
        )
        print("\nRetrieved memories:")
        for memory in result.results or []:
            print("-", memory.text)

        print("\nHINDSIGHT CONNECTION SUCCESSFUL!")
        return 0
    except Exception as error:
        print("\nERROR:", error)
        return 1
    finally:
        client.close()


if __name__ == "__main__":
    sys.exit(main())
