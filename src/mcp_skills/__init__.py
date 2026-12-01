"""Skills MCP server package."""
from .config import Config, load_config
from .service import ServiceError, SkillsService

__version__ = "0.1.0"

__all__ = ["__version__", "Config", "load_config", "SkillsService", "ServiceError"]
