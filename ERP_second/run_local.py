"""Compatibility entry point for the local ERP launcher."""

if __package__:
    from .server import main
else:
    from server import main


if __name__ == "__main__":
    main()
