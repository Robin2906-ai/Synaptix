"""Prune expired chat leases; never touches articles or chat content."""
import argparse


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Delete only expired quota metadata")
    args = parser.parse_args()
    if not args.apply:
        print("Dry run: no DB access. Use --apply to prune expired chat leases.")
        return 0
    from openai_config import load_project_env
    from chat_guard import ChatPolicy
    from durable_chat_guard import PostgresChatGate, purge_expired
    load_project_env()
    try:
        count = purge_expired(PostgresChatGate(ChatPolicy()).connect)
        print(f"Expired quota rows pruned: {count}")
        return 0
    except Exception as error:
        print(f"Quota maintenance failed: {type(error).__name__}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
