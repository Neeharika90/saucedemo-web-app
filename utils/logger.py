"""
Enterprise-grade logging utility for test automation framework.
Provides structured logging, performance monitoring, and log aggregation capabilities.
"""

import os
import sys
import time
import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional, Union
from contextlib import contextmanager
from functools import wraps
import structlog
from structlog.stdlib import LoggerFactory
from pythonjsonlogger import jsonlogger


class PerformanceTimer:
    """Context manager for measuring execution time."""
    
    def __init__(self, operation_name: str, logger=None):
        self.operation_name = operation_name
        self.logger = logger or structlog.get_logger()
        self.start_time = None
        self.end_time = None
    
    def __enter__(self):
        self.start_time = time.time()
        self.logger.info(f"Starting {self.operation_name}")
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.end_time = time.time()
        duration = self.end_time - self.start_time
        
        if exc_type:
            self.logger.error(
                f"Failed {self.operation_name}",
                duration=duration,
                error=str(exc_val),
                operation=self.operation_name
            )
        else:
            self.logger.info(
                f"Completed {self.operation_name}",
                duration=duration,
                operation=self.operation_name
            )
        
        return False  # Don't suppress exceptions


def performance_timer(operation_name: str = None):
    """Decorator for measuring function execution time."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            op_name = operation_name or f"{func.__module__}.{func.__name__}"
            with PerformanceTimer(op_name):
                return func(*args, **kwargs)
        return wrapper
    return decorator


class TestLogger:
    """Specialized logger for test execution with additional context."""
    
    def __init__(self, test_name: str, test_class: str = None):
        self.test_name = test_name
        self.test_class = test_class
        self.logger = structlog.get_logger()
        self.start_time = None
        self.test_data = {}
    
    def start_test(self, **kwargs):
        """Log test start with additional context."""
        self.start_time = time.time()
        self.test_data.update(kwargs)
        self.logger.info(
            "Test started",
            test_name=self.test_name,
            test_class=self.test_class,
            **self.test_data
        )
    
    def log_step(self, step_name: str, **kwargs):
        """Log test step execution."""
        self.logger.info(
            "Test step",
            test_name=self.test_name,
            step=step_name,
            **kwargs
        )
    
    def log_assertion(self, assertion_name: str, expected: Any, actual: Any, passed: bool):
        """Log test assertion results."""
        self.logger.info(
            "Test assertion",
            test_name=self.test_name,
            assertion=assertion_name,
            expected=expected,
            actual=actual,
            passed=passed
        )
    
    def end_test(self, status: str = "passed", **kwargs):
        """Log test completion with results."""
        if self.start_time:
            duration = time.time() - self.start_time
        else:
            duration = 0
        
        self.logger.info(
            "Test completed",
            test_name=self.test_name,
            test_class=self.test_class,
            status=status,
            duration=duration,
            **kwargs
        )


class LogManager:
    """Manages logging configuration and setup."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.log_dir = Path(config.get('file_path', 'logs')).parent
        self.log_dir.mkdir(exist_ok=True)
        self._setup_logging()
    
    def _setup_logging(self):
        """Configure structured logging with file and console handlers."""
        # Configure structlog
        structlog.configure(
            processors=[
                structlog.stdlib.filter_by_level,
                structlog.stdlib.add_logger_name,
                structlog.stdlib.add_log_level,
                structlog.stdlib.PositionalArgumentsFormatter(),
                structlog.processors.TimeStamper(fmt="iso"),
                structlog.processors.StackInfoRenderer(),
                structlog.processors.format_exc_info,
                structlog.processors.UnicodeDecoder(),
                structlog.processors.JSONRenderer()
            ],
            context_class=dict,
            logger_factory=LoggerFactory(),
            wrapper_class=structlog.stdlib.BoundLogger,
            cache_logger_on_first_use=True,
        )
        
        # Setup file handler with rotation
        file_handler = self._setup_file_handler()
        
        # Setup console handler
        console_handler = self._setup_console_handler()
        
        # Configure root logger
        root_logger = logging.getLogger()
        root_logger.setLevel(self.config.get('level', 'INFO'))
        root_logger.addHandler(file_handler)
        root_logger.addHandler(console_handler)
    
    def _setup_file_handler(self):
        """Setup file handler with log rotation."""
        from logging.handlers import RotatingFileHandler
        
        file_handler = RotatingFileHandler(
            self.config.get('file_path', 'logs/test_automation.log'),
            maxBytes=self.config.get('max_file_size', 10) * 1024 * 1024,  # Convert MB to bytes
            backupCount=self.config.get('backup_count', 5)
        )
        
        if self.config.get('format') == 'json':
            formatter = jsonlogger.JsonFormatter(
                '%(timestamp)s %(level)s %(name)s %(message)s'
            )
        else:
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
        
        file_handler.setFormatter(formatter)
        return file_handler
    
    def _setup_console_handler(self):
        """Setup console handler for development."""
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)
        
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        console_handler.setFormatter(formatter)
        return console_handler


def setup_logging(config: Dict[str, Any]) -> LogManager:
    """Setup logging with the provided configuration."""
    return LogManager(config)


def get_logger(name: str = None) -> structlog.BoundLogger:
    """Get a structured logger instance."""
    return structlog.get_logger(name)


def log_execution_time(func):
    """Decorator to log function execution time."""
    @wraps(func)
    def wrapper(*args, **kwargs):
        logger = get_logger(func.__module__)
        start_time = time.time()
        
        try:
            result = func(*args, **kwargs)
            duration = time.time() - start_time
            logger.info(
                "Function executed successfully",
                function=func.__name__,
                duration=duration,
                args=args,
                kwargs=kwargs
            )
            return result
        except Exception as e:
            duration = time.time() - start_time
            logger.error(
                "Function execution failed",
                function=func.__name__,
                duration=duration,
                error=str(e),
                args=args,
                kwargs=kwargs
            )
            raise
    
    return wrapper


def log_test_context(test_name: str, test_class: str = None):
    """Decorator to add test context to logging."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            logger = get_logger(func.__module__)
            logger = logger.bind(
                test_name=test_name,
                test_class=test_class
            )
            
            # Replace the logger in the function's module
            import sys
            module = sys.modules[func.__module__]
            if hasattr(module, 'logger'):
                module.logger = logger
            
            return func(*args, **kwargs)
        return wrapper
    return decorator


# Convenience functions for common logging patterns
def log_test_start(test_name: str, **kwargs):
    """Log test start with context."""
    logger = get_logger()
    logger.info("Test started", test_name=test_name, **kwargs)


def log_test_end(test_name: str, status: str = "passed", **kwargs):
    """Log test completion with results."""
    logger = get_logger()
    logger.info("Test completed", test_name=test_name, status=status, **kwargs)


def log_step_execution(step_name: str, **kwargs):
    """Log test step execution."""
    logger = get_logger()
    logger.info("Step executed", step=step_name, **kwargs)


def log_verification(verification_name: str, expected: Any, actual: Any, passed: bool):
    """Log verification results."""
    logger = get_logger()
    logger.info(
        "Verification completed",
        verification=verification_name,
        expected=expected,
        actual=actual,
        passed=passed
    )
