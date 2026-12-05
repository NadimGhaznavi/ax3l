"""Keep the original export command as an entry point for the full live dashboard."""

from ax3l.server.PublishLive import main


if __name__ == "__main__":
    raise SystemExit(main())
