"""CLI entrypoint: ``python -m mcp_skills <stdio|http>`` (design §4.5 / §9)."""
from .server import main

if __name__ == "__main__":
    main()
