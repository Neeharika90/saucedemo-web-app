"""
Enterprise-grade retry and resilience utilities for test automation framework.
Provides retry mechanisms, circuit breaker patterns, and exponential backoff strategies.
"""

import time
import random
from typing import Any, Callable, Optional, Type, Union, List, Dict
from functools import wraps
from tenacity import (
    retry, stop_after_attempt, wait_exponential, wait_random,
    retry_if_exception_type, before_sleep_log, after_log
)
import structlog

logger = structlog.get_logger(__name__)


class RetryConfig:
    """Configuration for retry behavior."""
    
    def __init__(
        self,
        max_attempts: int = 3,
        base_delay: float = 1.0,
        max_delay: float = 60.0,
        exponential_base: float = 2.0,
        jitter: bool = True,
        retry_exceptions: tuple = (Exception,),
        backoff_factor: float = 1.0
    ):
        self.max_attempts = max_attempts
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.exponential_base = exponential_base
        self.jitter = jitter
        self.retry_exceptions = retry_exceptions
        self.backoff_factor = backoff_factor


class CircuitBreaker:
    """Circuit breaker pattern implementation for external service calls."""
    
    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 60.0,
        expected_exception: Type[Exception] = Exception
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception
        self.failure_count = 0
        self.last_failure_time = None
        self.state = "CLOSED"  # CLOSED, OPEN, HALF_OPEN
    
    def call(self, func: Callable, *args, **kwargs) -> Any:
        """Execute function with circuit breaker protection."""
        if self.state == "OPEN":
            if time.time() - self.last_failure_time > self.recovery_timeout:
                self.state = "HALF_OPEN"
                logger.info("Circuit breaker transitioning to HALF_OPEN state")
            else:
                raise Exception("Circuit breaker is OPEN")
        
        try:
            result = func(*args, **kwargs)
            if self.state == "HALF_OPEN":
                self.state = "CLOSED"
                self.failure_count = 0
                logger.info("Circuit breaker reset to CLOSED state")
            return result
        except self.expected_exception as e:
            self.failure_count += 1
            self.last_failure_time = time.time()
            
            if self.failure_count >= self.failure_threshold:
                self.state = "OPEN"
                logger.warning(
                    "Circuit breaker opened",
                    failure_count=self.failure_count,
                    threshold=self.failure_threshold
                )
            
            raise e
    
    def get_state(self) -> str:
        """Get current circuit breaker state."""
        return self.state
    
    def reset(self):
        """Reset circuit breaker to CLOSED state."""
        self.state = "CLOSED"
        self.failure_count = 0
        self.last_failure_time = None
        logger.info("Circuit breaker manually reset")


def smart_retry(
    max_attempts: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exponential_base: float = 2.0,
    jitter: bool = True,
    retry_exceptions: tuple = (Exception,),
    backoff_factor: float = 1.0
):
    """
    Smart retry decorator with exponential backoff and jitter.
    
    Args:
        max_attempts: Maximum number of retry attempts
        base_delay: Base delay between retries in seconds
        max_delay: Maximum delay between retries in seconds
        exponential_base: Base for exponential backoff calculation
        jitter: Whether to add random jitter to delays
        retry_exceptions: Tuple of exceptions to retry on
        backoff_factor: Factor to multiply delays by
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            last_exception = None
            
            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except retry_exceptions as e:
                    last_exception = e
                    
                    if attempt == max_attempts - 1:
                        logger.error(
                            "Max retry attempts reached",
                            function=func.__name__,
                            attempts=max_attempts,
                            last_error=str(e)
                        )
                        raise e
                    
                    # Calculate delay with exponential backoff
                    delay = min(
                        base_delay * (exponential_base ** attempt) * backoff_factor,
                        max_delay
                    )
                    
                    # Add jitter if enabled
                    if jitter:
                        delay *= (0.5 + random.random() * 0.5)
                    
                    logger.warning(
                        "Retry attempt failed, retrying",
                        function=func.__name__,
                        attempt=attempt + 1,
                        max_attempts=max_attempts,
                        delay=delay,
                        error=str(e)
                    )
                    
                    time.sleep(delay)
            
            # This should never be reached, but just in case
            raise last_exception
        
        return wrapper
    return decorator


def retry_with_tenacity(
    max_attempts: int = 3,
    wait_strategy: str = "exponential",
    retry_exceptions: tuple = (Exception,),
    before_sleep: Optional[Callable] = None,
    after_log: Optional[Callable] = None
):
    """
    Retry decorator using tenacity library for more advanced retry strategies.
    
    Args:
        max_attempts: Maximum number of retry attempts
        wait_strategy: Wait strategy ('exponential', 'random', 'fixed')
        retry_exceptions: Tuple of exceptions to retry on
        before_sleep: Function to call before sleeping
        after_log: Function to call after logging
    """
    # Configure wait strategy
    if wait_strategy == "exponential":
        wait_func = wait_exponential(multiplier=1, min=4, max=10)
    elif wait_strategy == "random":
        wait_func = wait_random(multiplier=1, min=4, max=10)
    else:
        wait_func = wait_exponential(multiplier=1, min=4, max=10)
    
    # Configure before_sleep logging
    if before_sleep is None:
        before_sleep = before_sleep_log(logger, structlog.stdlib.logging.INFO)
    
    # Configure after logging
    if after_log is None:
        after_log = after_log(logger, structlog.stdlib.logging.INFO)
    
    return retry(
        stop=stop_after_attempt(max_attempts),
        wait=wait_func,
        retry=retry_if_exception_type(retry_exceptions),
        before_sleep=before_sleep,
        after=after_log
    )


class RetryManager:
    """Manages retry configurations and provides centralized retry logic."""
    
    def __init__(self):
        self.retry_configs: Dict[str, RetryConfig] = {}
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}
    
    def add_retry_config(self, name: str, config: RetryConfig):
        """Add a named retry configuration."""
        self.retry_configs[name] = config
        logger.info("Retry configuration added", name=name, config=config.__dict__)
    
    def get_retry_config(self, name: str) -> RetryConfig:
        """Get a retry configuration by name."""
        return self.retry_configs.get(name, RetryConfig())
    
    def add_circuit_breaker(self, name: str, circuit_breaker: CircuitBreaker):
        """Add a named circuit breaker."""
        self.circuit_breakers[name] = circuit_breaker
        logger.info("Circuit breaker added", name=name)
    
    def get_circuit_breaker(self, name: str) -> CircuitBreaker:
        """Get a circuit breaker by name."""
        return self.circuit_breakers.get(name)
    
    def execute_with_retry(
        self,
        func: Callable,
        config_name: str = "default",
        circuit_breaker_name: Optional[str] = None,
        *args,
        **kwargs
    ) -> Any:
        """Execute function with retry and optional circuit breaker protection."""
        config = self.get_retry_config(config_name)
        
        if circuit_breaker_name:
            circuit_breaker = self.get_circuit_breaker(circuit_breaker_name)
            if circuit_breaker:
                return circuit_breaker.call(
                    lambda: self._execute_with_retry(func, config, *args, **kwargs)
                )
        
        return self._execute_with_retry(func, config, *args, **kwargs)
    
    def _execute_with_retry(self, func: Callable, config: RetryConfig, *args, **kwargs) -> Any:
        """Internal retry execution logic."""
        last_exception = None
        
        for attempt in range(config.max_attempts):
            try:
                return func(*args, **kwargs)
            except config.retry_exceptions as e:
                last_exception = e
                
                if attempt == config.max_attempts - 1:
                    logger.error(
                        "Max retry attempts reached",
                        function=func.__name__,
                        attempts=config.max_attempts,
                        last_error=str(e)
                    )
                    raise e
                
                # Calculate delay
                delay = min(
                    config.base_delay * (config.exponential_base ** attempt) * config.backoff_factor,
                    config.max_delay
                )
                
                # Add jitter if enabled
                if config.jitter:
                    delay *= (0.5 + random.random() * 0.5)
                
                logger.warning(
                    "Retry attempt failed, retrying",
                    function=func.__name__,
                    attempt=attempt + 1,
                    max_attempts=config.max_attempts,
                    delay=delay,
                    error=str(e)
                )
                
                time.sleep(delay)
        
        raise last_exception


# Global retry manager instance
retry_manager = RetryManager()

# Convenience functions
def retry_on_failure(
    max_attempts: int = 3,
    base_delay: float = 1.0,
    exceptions: tuple = (Exception,)
):
    """Simple retry decorator for common use cases."""
    return smart_retry(
        max_attempts=max_attempts,
        base_delay=base_delay,
        retry_exceptions=exceptions
    )


def retry_on_network_error(max_attempts: int = 3):
    """Retry decorator specifically for network-related errors."""
    network_exceptions = (
        ConnectionError,
        TimeoutError,
        OSError,
        Exception  # Catch all for now, customize as needed
    )
    return smart_retry(
        max_attempts=max_attempts,
        base_delay=2.0,
        max_delay=30.0,
        retry_exceptions=network_exceptions
    )


def retry_on_element_not_found(max_attempts: int = 5):
    """Retry decorator for element not found scenarios."""
    from selenium.common.exceptions import NoSuchElementException, TimeoutException
    
    element_exceptions = (NoSuchElementException, TimeoutException)
    return smart_retry(
        max_attempts=max_attempts,
        base_delay=0.5,
        max_delay=10.0,
        retry_exceptions=element_exceptions
    )
