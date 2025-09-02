"""
Configuration management for enterprise-grade test automation framework.
Handles environment-specific settings, validation, and secure configuration loading.
"""

import os
import json
from pathlib import Path
from typing import Dict, Any, Optional
from dataclasses import dataclass
from pydantic import BaseModel, Field, validator
from dotenv import load_dotenv
import structlog

# Load environment variables
load_dotenv()

logger = structlog.get_logger(__name__)


class DatabaseConfig(BaseModel):
    """Database configuration settings."""
    host: str = Field(..., description="Database host")
    port: int = Field(5432, description="Database port")
    name: str = Field(..., description="Database name")
    user: str = Field(..., description="Database user")
    password: str = Field(..., description="Database password")
    
    class Config:
        env_prefix = "DB_"


class APIConfig(BaseModel):
    """API configuration settings."""
    base_url: str = Field(..., description="Base API URL")
    timeout: int = Field(30, description="API timeout in seconds")
    retry_attempts: int = Field(3, description="Number of retry attempts")
    api_key: Optional[str] = Field(None, description="API key for authentication")
    
    class Config:
        env_prefix = "API_"


class TestConfig(BaseModel):
    """Test execution configuration."""
    headless: bool = Field(False, description="Run browser in headless mode")
    implicit_wait: int = Field(10, description="Implicit wait timeout in seconds")
    page_load_timeout: int = Field(30, description="Page load timeout in seconds")
    screenshot_on_failure: bool = Field(True, description="Take screenshot on test failure")
    video_recording: bool = Field(False, description="Record video during test execution")
    parallel_execution: bool = Field(False, description="Enable parallel test execution")
    max_workers: int = Field(4, description="Maximum number of parallel workers")
    
    class Config:
        env_prefix = "TEST_"


class LoggingConfig(BaseModel):
    """Logging configuration."""
    level: str = Field("INFO", description="Logging level")
    format: str = Field("json", description="Log format (json, text)")
    file_path: Optional[str] = Field(None, description="Log file path")
    max_file_size: int = Field(10, description="Maximum log file size in MB")
    backup_count: int = Field(5, description="Number of backup log files")
    
    class Config:
        env_prefix = "LOG_"


class SecurityConfig(BaseModel):
    """Security configuration."""
    encryption_key: Optional[str] = Field(None, description="Encryption key for sensitive data")
    ssl_verify: bool = Field(True, description="Verify SSL certificates")
    allowed_hosts: list = Field(["localhost", "127.0.0.1"], description="Allowed hostnames")
    
    class Config:
        env_prefix = "SEC_"


class MainConfig(BaseModel):
    """Main configuration class combining all settings."""
    environment: str = Field(..., description="Environment name (dev, staging, prod)")
    debug: bool = Field(False, description="Enable debug mode")
    database: DatabaseConfig
    api: APIConfig
    test: TestConfig
    logging: LoggingConfig
    security: SecurityConfig
    
    @validator('environment')
    def validate_environment(cls, v):
        allowed = ['dev', 'staging', 'prod', 'test']
        if v not in allowed:
            raise ValueError(f'Environment must be one of: {allowed}')
        return v


class ConfigManager:
    """Manages configuration loading and validation."""
    
    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path or self._get_default_config_path()
        self.config: Optional[MainConfig] = None
        self._load_config()
    
    def _get_default_config_path(self) -> str:
        """Get default configuration file path."""
        return str(Path(__file__).parent / "config" / f"{os.getenv('ENVIRONMENT', 'dev')}.json")
    
    def _load_config(self):
        """Load configuration from file and environment variables."""
        try:
            # Load base configuration
            if Path(self.config_path).exists():
                with open(self.config_path, 'r') as f:
                    config_data = json.load(f)
            else:
                config_data = self._get_default_config()
            
            # Override with environment variables
            config_data = self._override_with_env(config_data)
            
            # Validate configuration
            self.config = MainConfig(**config_data)
            logger.info("Configuration loaded successfully", environment=self.config.environment)
            
        except Exception as e:
            logger.error("Failed to load configuration", error=str(e))
            raise
    
    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration for development environment."""
        return {
            "environment": "dev",
            "debug": True,
            "database": {
                "host": "localhost",
                "port": 5432,
                "name": "testdb",
                "user": "testuser",
                "password": "testpass"
            },
            "api": {
                "base_url": "http://localhost:8000",
                "timeout": 30,
                "retry_attempts": 3
            },
            "test": {
                "headless": False,
                "implicit_wait": 10,
                "page_load_timeout": 30,
                "screenshot_on_failure": True,
                "video_recording": False,
                "parallel_execution": False,
                "max_workers": 4
            },
            "logging": {
                "level": "INFO",
                "format": "json",
                "file_path": "logs/test_automation.log",
                "max_file_size": 10,
                "backup_count": 5
            },
            "security": {
                "ssl_verify": True,
                "allowed_hosts": ["localhost", "127.0.0.1"]
            }
        }
    
    def _override_with_env(self, config_data: Dict[str, Any]) -> Dict[str, Any]:
        """Override configuration with environment variables."""
        # This is a simplified version - in production, you'd want more sophisticated
        # environment variable handling
        return config_data
    
    def get_config(self) -> MainConfig:
        """Get the current configuration."""
        if not self.config:
            raise RuntimeError("Configuration not loaded")
        return self.config
    
    def reload_config(self):
        """Reload configuration from file."""
        self._load_config()
    
    def validate_config(self) -> bool:
        """Validate current configuration."""
        try:
            if self.config:
                # Pydantic validation is automatic, so if we get here, it's valid
                return True
            return False
        except Exception as e:
            logger.error("Configuration validation failed", error=str(e))
            return False


# Global configuration instance
config_manager = ConfigManager()


def get_config() -> MainConfig:
    """Get the global configuration instance."""
    return config_manager.get_config()


def reload_config():
    """Reload the global configuration."""
    config_manager.reload_config()
