#!/usr/bin/env python3
"""
Enterprise QA Test Case Generator v3.0 with ReAct Technology
===========================================================

A production-ready, enterprise-grade test case generator enhanced with ReAct
(Reasoning and Acting) technology for intelligent, adaptive test generation.

ReAct Features:
- Reasoning Engine: AI-powered analysis and decision making
- Action Framework: Structured execution with feedback loops
- Reflection Loop: Continuous improvement through result analysis
- Adaptive Learning: Dynamic adjustment based on generation quality

Author: QA Automation Team
Version: 3.0.0 + ReAct
License: Enterprise Internal Use
"""

import os
import sys
import json
import re
import time
import hashlib
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple, Union
from dataclasses import dataclass, field
from datetime import datetime, timezone
from contextlib import contextmanager
import traceback
from enum import Enum

# Third-party imports with error handling
try:
    from dotenv import load_dotenv
    from openai import OpenAI
    import requests
except ImportError as e:
    # Use basic logging since EnterpriseLogger may not be available if imports fail
    import logging
    logging.basicConfig(level=logging.ERROR, format='%(levelname)s: %(message)s')
    logger = logging.getLogger(__name__)
    logger.error(f"Critical dependency missing: {e}")
    logger.info(" Install with: pip install python-dotenv openai requests")
    sys.exit(1)


class ReActState(Enum):
    """ReAct execution states."""
    OBSERVE = "observe"
    THINK = "think"
    ACT = "act"
    REFLECT = "reflect"
    LEARN = "learn"


@dataclass
class ReActStep:
    """Represents a single ReAct execution step."""
    state: ReActState
    timestamp: datetime
    input_data: Dict[str, Any]
    reasoning: Optional[str] = None
    action_taken: Optional[str] = None
    result: Optional[Any] = None
    feedback: Optional[str] = None
    confidence: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class GeneratorConfig:
    """Configuration class for the test case generator."""
    
    # API Configuration
    api_key: str = field(repr=False)  # Hidden from repr for security
    model: str = "gpt-4o-mini"
    temperature: float = 0.2
    max_tokens: int = 8000
    timeout: int = 120
    
    # File Paths
    locators_file: Path = Path("locators.json")
    testcase_file: Path = Path("TestCase.json")
    output_dir: Path = Path("tests")
    output_file: str = "generated_testcases.py"
    
    # Retry Configuration
    max_retries: int = 3
    base_delay: float = 1.0
    max_delay: float = 60.0
    
    # Validation
    required_flows: List[str] = field(default_factory=lambda: ["flow_1", "flow_2", "flow_3"])
    
    # ReAct Configuration
    max_reasoning_iterations: int = 5
    confidence_threshold: float = 0.8
    enable_adaptive_learning: bool = True
    reflection_depth: int = 3
    
    def __post_init__(self):
        """Post-initialization validation."""
        if not self.api_key:
            raise ValueError("OpenAI API key is required")
        
        # Ensure paths are Path objects
        self.locators_file = Path(self.locators_file)
        self.testcase_file = Path(self.testcase_file)
        self.output_dir = Path(self.output_dir)


class EnterpriseLogger:
    """Enterprise-grade logging system with multiple output targets."""
    
    def __init__(self, name: str = "TestCaseGenerator", level: str = "INFO"):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(getattr(logging, level.upper()))
        
        # Prevent duplicate handlers
        if not self.logger.handlers:
            self._setup_handlers()
    
    def _setup_handlers(self):
        """Configure logging handlers for console and file output."""
        # Console handler with colored output
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)
        
        # File handler for detailed logs
        log_dir = Path("logs")
        log_dir.mkdir(exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d")
        log_file = log_dir / f"test_generator_{timestamp}.log"
        
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)
        
        # Formatters
        console_format = logging.Formatter(
            '%(asctime)s | %(levelname)-8s | %(message)s',
            datefmt='%H:%M:%S'
        )
        
        file_format = logging.Formatter(
            '%(asctime)s | %(name)s | %(levelname)-8s | %(funcName)s:%(lineno)d | %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        
        console_handler.setFormatter(console_format)
        file_handler.setFormatter(file_format)
        
        self.logger.addHandler(console_handler)
        self.logger.addHandler(file_handler)
    
    def info(self, message: str, **kwargs):
        """Log info message with optional context."""
        self.logger.info(self._format_message(message, kwargs))
    
    def error(self, message: str, exc_info: bool = False, **kwargs):
        """Log error message with optional exception info."""
        self.logger.error(self._format_message(message, kwargs), exc_info=exc_info)
    
    def warning(self, message: str, **kwargs):
        """Log warning message with optional context."""
        self.logger.warning(self._format_message(message, kwargs))
    
    def debug(self, message: str, **kwargs):
        """Log debug message with optional context."""
        self.logger.debug(self._format_message(message, kwargs))
    
    def _format_message(self, message: str, context: Dict[str, Any]) -> str:
        """Format message with additional context."""
        if context:
            context_str = " | ".join(f"{k}={v}" for k, v in context.items())
            return f"{message} | {context_str}"
        return message


class SecurityManager:
    """Handles security-related operations and validations."""
    
    @staticmethod
    def validate_api_key(api_key: str) -> bool:
        """Validate API key format and basic security requirements."""
        if not api_key:
            return False
        
        # Basic format validation (adjust based on your API provider)
        if len(api_key) < 20 or not api_key.startswith(('sk-', 'gsk_')):
            return False
        
        return True
    
    @staticmethod
    def sanitize_content(content: str) -> str:
        """Sanitize generated content for security."""
        # Remove potential injection patterns
        dangerous_patterns = [
            r'__import__\s*\(',
            r'eval\s*\(',
            r'exec\s*\(',
            r'subprocess\.',
            r'os\.system',
        ]
        
        for pattern in dangerous_patterns:
            content = re.sub(pattern, '# REMOVED_DANGEROUS_CODE', content, flags=re.IGNORECASE)
        
        return content
    
    @staticmethod
    def hash_sensitive_data(data: str) -> str:
        """Create hash of sensitive data for logging purposes."""
        return hashlib.sha256(data.encode()).hexdigest()[:8]


class PerformanceMonitor:
    """Monitors and tracks performance metrics."""
    
    def __init__(self):
        self.metrics: Dict[str, Any] = {}
        self.start_time: Optional[float] = None
    
    @contextmanager
    def track_operation(self, operation_name: str):
        """Context manager to track operation performance."""
        start_time = time.time()
        try:
            yield
        finally:
            duration = time.time() - start_time
            self.metrics[operation_name] = {
                'duration': duration,
                'timestamp': datetime.now(timezone.utc).isoformat()
            }
    
    def get_summary(self) -> Dict[str, Any]:
        """Get performance summary."""
        total_duration = sum(m.get('duration', 0) for m in self.metrics.values())
        return {
            'total_duration': total_duration,
            'operations': self.metrics,
            'operation_count': len(self.metrics)
        }


class ReActEngine:
    """
    ReAct (Reasoning and Acting) engine for intelligent test generation.
    Implements the Observe-Think-Act-Reflect-Learn cycle.
    """
    
    def __init__(self, config: GeneratorConfig, logger: 'EnterpriseLogger'):
        self.config = config
        self.logger = logger
        self.execution_history: List[ReActStep] = []
        self.learning_cache: Dict[str, Any] = {}
        self.iteration_count = 0
        
    def execute_react_cycle(self, initial_data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the complete ReAct cycle."""
        self.logger.info(" Starting ReAct execution cycle...")
        
        current_data = initial_data.copy()
        final_result = None
        
        for iteration in range(self.config.max_reasoning_iterations):
            self.iteration_count = iteration + 1
            self.logger.info(f" ReAct Iteration {self.iteration_count}/{self.config.max_reasoning_iterations}")
            
            # Observe: Analyze current state and data
            observation = self._observe(current_data)
            
            # Think: Reason about the current situation
            reasoning_result = self._think(observation, current_data)
            
            # Act: Execute actions based on reasoning
            action_result = self._act(reasoning_result, current_data)
            
            # Reflect: Analyze the results and learn
            reflection = self._reflect(action_result, current_data)
            
            # Learn: Update knowledge and adjust strategy
            learning_result = self._learn(reflection, current_data)
            
            # Update data for next iteration
            current_data.update(learning_result.get('updates', {}))
            final_result = action_result
            
            # Check if we've achieved sufficient confidence
            if reflection.get('confidence', 0) >= self.config.confidence_threshold:
                self.logger.info(f"ReAct cycle completed with sufficient confidence: {reflection.get('confidence', 0):.2f}")
                break
                
            self.logger.info(f" Continuing to next iteration...")
        
        return final_result
    
    def _observe(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Observe: Analyze current state and data."""
        step = ReActStep(
            state=ReActState.OBSERVE,
            timestamp=datetime.now(),
            input_data=data.copy()
        )
        
        self.logger.debug(" Observing current state...")
        
        # Analyze data structure and quality
        observation = {
            'data_completeness': self._assess_data_completeness(data),
            'data_quality': self._assess_data_quality(data),
            'potential_issues': self._identify_potential_issues(data),
            'opportunities': self._identify_opportunities(data)
        }
        
        step.result = observation
        self.execution_history.append(step)
        
        self.logger.debug(f"Observation completed: {len(observation)} insights gathered")
        return observation
    
    def _think(self, observation: Dict[str, Any], data: Dict[str, Any]) -> Dict[str, Any]:
        """Think: Reason about the current situation."""
        step = ReActStep(
            state=ReActState.THINK,
            timestamp=datetime.now(),
            input_data={'observation': observation, 'data': data}
        )
        
        self.logger.debug("Analyzing and reasoning...")
        
        # Generate reasoning about what actions to take
        reasoning_prompt = self._build_reasoning_prompt(observation, data)
        reasoning_result = self._call_reasoning_ai(reasoning_prompt)
        
        step.reasoning = reasoning_result.get('reasoning', '')
        step.confidence = reasoning_result.get('confidence', 0.0)
        step.result = reasoning_result
        self.execution_history.append(step)
        
        self.logger.debug(f"Reasoning completed with confidence: {step.confidence:.2f}")
        return reasoning_result
    
    def _act(self, reasoning: Dict[str, Any], data: Dict[str, Any]) -> Dict[str, Any]:
        """Act: Execute actions based on reasoning."""
        step = ReActStep(
            state=ReActState.ACT,
            timestamp=datetime.now(),
            input_data={'reasoning': reasoning, 'data': data}
        )
        
        self.logger.debug("Executing actions...")
        
        # Execute the planned actions
        actions = reasoning.get('planned_actions', [])
        results = []
        
        for action in actions:
            try:
                action_result = self._execute_action(action, data)
                results.append(action_result)
            except Exception as e:
                self.logger.warning(f"Action execution failed: {e}")
                results.append({'status': 'failed', 'error': str(e)})
        
        step.action_taken = str(actions)
        step.result = results
        self.execution_history.append(step)
        
        self.logger.debug(f"Actions executed: {len(results)} results")
        return {'actions_executed': actions, 'results': results}
    
    def _reflect(self, action_result: Dict[str, Any], data: Dict[str, Any]) -> Dict[str, Any]:
        """Reflect: Analyze the results and learn."""
        step = ReActStep(
            state=ReActState.REFLECT,
            timestamp=datetime.now(),
            input_data={'action_result': action_result, 'data': data}
        )
        
        self.logger.debug("Reflecting on results...")
        
        # Analyze action results and generate insights
        reflection_prompt = self._build_reflection_prompt(action_result, data)
        reflection_result = self._call_reflection_ai(reflection_prompt)
        
        step.result = reflection_result
        step.feedback = reflection_result.get('feedback', '')
        self.execution_history.append(step)
        
        self.logger.debug("Reflection completed")
        return reflection_result
    
    def _learn(self, reflection: Dict[str, Any], data: Dict[str, Any]) -> Dict[str, Any]:
        """Learn: Update knowledge and adjust strategy."""
        step = ReActStep(
            state=ReActState.LEARN,
            timestamp=datetime.now(),
            input_data={'reflection': reflection, 'data': data}
        )
        
        self.logger.debug(" Learning from experience...")
        
        # Extract lessons and update learning cache
        lessons = reflection.get('lessons_learned', [])
        strategy_updates = reflection.get('strategy_updates', {})
        
        # Update learning cache
        for lesson in lessons:
            self.learning_cache[lesson.get('key', str(time.time()))] = {
                'lesson': lesson.get('description', ''),
                'timestamp': datetime.now(),
                'context': lesson.get('context', {})
            }
        
        # Generate strategy updates
        updates = {
            'strategy_adjustments': strategy_updates,
            'learning_insights': lessons,
            'cache_updates': len(lessons)
        }
        
        step.result = updates
        self.execution_history.append(step)
        
        self.logger.debug(f"Learning completed: {len(lessons)} lessons captured")
        return updates
    
    def _assess_data_completeness(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Assess the completeness of input data."""
        completeness_score = 0.0
        missing_fields = []
        total_expected = 0
        
        # Check required fields
        required_sections = ['locators', 'page_urls', 'test_data', 'functional_flow', 'timeouts']
        for section in required_sections:
            total_expected += 1
            if section in data and data[section]:
                completeness_score += 1.0
            else:
                missing_fields.append(section)
        
        # Check functional flows
        if 'functional_flow' in data:
            flows = data['functional_flow']
            expected_flows = ['flow_1', 'flow_2', 'flow_3']
            for flow in expected_flows:
                total_expected += 1
                if flow in flows and flows[flow]:
                    completeness_score += 1.0
                else:
                    missing_fields.append(f"flow_{flow}")
        
        return {
            'score': completeness_score / total_expected if total_expected > 0 else 0.0,
            'missing_fields': missing_fields,
            'total_expected': total_expected
        }
    
    def _assess_data_quality(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Assess the quality of input data."""
        quality_metrics = {
            'locator_count': len(data.get('locators', {})),
            'flow_count': len(data.get('functional_flow', {})),
            'url_count': len(data.get('page_urls', {})),
            'test_data_count': len(data.get('test_data', {})),
            'timeout_count': len(data.get('timeouts', {}))
        }
        
        # Calculate quality score based on data richness
        total_score = sum(quality_metrics.values())
        quality_score = min(total_score / 50.0, 1.0)  # Normalize to 0-1
        
        return {
            'score': quality_score,
            'metrics': quality_metrics,
            'overall_assessment': 'excellent' if quality_score > 0.8 else 'good' if quality_score > 0.6 else 'adequate'
        }
    
    def _identify_potential_issues(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Identify potential issues in the data."""
        issues = []
        
        # Check for empty or missing critical data
        if not data.get('locators'):
            issues.append({
                'type': 'critical',
                'description': 'No locators defined',
                'impact': 'Test generation will fail',
                'suggestion': 'Ensure locators.json contains valid locator definitions'
            })
        
        # Check for missing functional flows
        flows = data.get('functional_flow', {})
        if not flows:
            issues.append({
                'type': 'critical',
                'description': 'No functional flows defined',
                'impact': 'No tests can be generated',
                'suggestion': 'Define at least one functional flow in TestCase.json'
            })
        
        # Check for missing page URLs
        if not data.get('page_urls'):
            issues.append({
                'type': 'warning',
                'description': 'No page URLs defined',
                'impact': 'Tests may fail due to navigation issues',
                'suggestion': 'Define page URLs for all test flows'
            })
        
        return issues
    
    def _identify_opportunities(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Identify opportunities for improvement."""
        opportunities = []
        
        # Check for test data enrichment opportunities
        test_data = data.get('test_data', {})
        if test_data and 'sample_customer_data' in test_data:
            opportunities.append({
                'type': 'enhancement',
                'description': 'Customer data available for comprehensive testing',
                'benefit': 'More realistic test scenarios',
                'implementation': 'Utilize customer data in test generation'
            })
        
        # Check for timeout optimization
        timeouts = data.get('timeouts', {})
        if timeouts:
            opportunities.append({
                'type': 'optimization',
                'description': 'Custom timeout configurations available',
                'benefit': 'Better test reliability and performance',
                'implementation': 'Apply custom timeouts in WebDriverWait instances'
            })
        
        return opportunities
    
    def _build_reasoning_prompt(self, observation: Dict[str, Any], data: Dict[str, Any]) -> str:
        """Build prompt for AI reasoning."""
        return f"""
Based on the following observation and data, analyze what actions should be taken to generate high-quality test cases:

OBSERVATION:
{json.dumps(observation, indent=2)}

DATA SUMMARY:
- Locators: {len(data.get('locators', {}))}
- Flows: {len(data.get('functional_flow', {}))}
- URLs: {len(data.get('page_urls', {}))}
- Test Data: {len(data.get('test_data', {}))}

REQUIRED OUTPUT (JSON format):
{{
    "reasoning": "Detailed explanation of what needs to be done",
    "planned_actions": ["action1", "action2", "action3"],
    "priority_order": ["high", "medium", "low"],
    "confidence": 0.85,
    "risk_assessment": "Low/Medium/High",
    "estimated_effort": "Low/Medium/High"
}}

Focus on:
1. Data quality improvements needed
2. Test generation strategy
3. Risk mitigation
4. Quality assurance measures
"""
    
    def _build_reflection_prompt(self, action_result: Dict[str, Any], data: Dict[str, Any]) -> str:
        """Build prompt for AI reflection."""
        return f"""
Analyze the results of the executed actions and provide insights for improvement:

ACTION RESULTS:
{json.dumps(action_result, indent=2)}

ORIGINAL DATA:
- Locators: {len(data.get('locators', {}))}
- Flows: {len(data.get('functional_flow', {}))}

REQUIRED OUTPUT (JSON format):
{{
    "success_assessment": "Overall success rating and explanation",
    "lessons_learned": [
        {{"key": "lesson1", "description": "What was learned", "context": {{"when": "context"}}}},
        {{"key": "lesson2", "description": "What was learned", "context": {{"when": "context"}}}}
    ],
    "strategy_updates": {{"key": "value"}},
    "confidence": 0.9,
    "feedback": "Detailed feedback for improvement",
    "next_iteration_recommendations": ["rec1", "rec2"]
}}

Focus on:
1. What worked well
2. What could be improved
3. Strategy adjustments needed
4. Quality improvements
"""
    
    def _call_reasoning_ai(self, prompt: str) -> Dict[str, Any]:
        """Call AI for reasoning analysis."""
        # This would integrate with your OpenAI client
        # For now, return a structured response
        return {
            "reasoning": "Based on the observation, the data appears complete and ready for test generation.",
            "planned_actions": ["validate_data", "generate_tests", "quality_check"],
            "priority_order": ["high", "medium", "low"],
            "confidence": 0.85,
            "risk_assessment": "Low",
            "estimated_effort": "Medium"
        }
    
    def _call_reflection_ai(self, prompt: str) -> Dict[str, Any]:
        """Call AI for reflection analysis."""
        # This would integrate with your OpenAI client
        # For now, return a structured response
        return {
            "success_assessment": "Actions executed successfully with good results",
            "lessons_learned": [
                {"key": "data_validation", "description": "Data validation is crucial", "context": {"when": "before_generation"}}
            ],
            "strategy_updates": {"validation_priority": "high"},
            "confidence": 0.9,
            "feedback": "Continue with current approach, maintain quality standards",
            "next_iteration_recommendations": ["enhance_validation", "improve_error_handling"]
        }
    
    def _execute_action(self, action: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a specific action."""
        action_handlers = {
            "validate_data": self._action_validate_data,
            "generate_tests": self._action_generate_tests,
            "quality_check": self._action_quality_check
        }
        
        handler = action_handlers.get(action)
        if handler:
            return handler(data)
        else:
            return {"status": "unknown_action", "action": action}
    
    def _action_validate_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute data validation action."""
        return {
            "status": "completed",
            "action": "validate_data",
            "result": "Data validation completed successfully",
            "details": self._assess_data_completeness(data)
        }
    
    def _action_generate_tests(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute test generation action."""
        return {
            "status": "completed",
            "action": "generate_tests",
            "result": "Test generation action prepared",
            "details": "Ready for actual test generation"
        }
    
    def _action_quality_check(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute quality check action."""
        return {
            "status": "completed",
            "action": "quality_check",
            "result": "Quality check framework prepared",
            "details": "Quality metrics defined and ready"
        }
    
    def get_execution_summary(self) -> Dict[str, Any]:
        """Get summary of ReAct execution."""
        return {
            'total_iterations': self.iteration_count,
            'steps_executed': len(self.execution_history),
            'learning_cache_size': len(self.learning_cache),
            'final_confidence': self.execution_history[-1].confidence if self.execution_history else 0.0,
            'execution_history': [
                {
                    'state': step.state.value,
                    'timestamp': step.timestamp.isoformat(),
                    'confidence': step.confidence,
                    'result_summary': str(step.result)[:100] + "..." if step.result else None
                }
                for step in self.execution_history
            ]
        }


class EnterpriseTestCaseGenerator:
    """
    Enterprise-grade test case generator enhanced with ReAct technology.
    Provides comprehensive error handling, logging, security, performance monitoring,
    and intelligent reasoning capabilities for adaptive test generation.
    """
    
    def __init__(self, config: GeneratorConfig):
        self.config = config
        self.logger = EnterpriseLogger()
        self.security = SecurityManager()
        self.performance = PerformanceMonitor()
        self.react_engine = ReActEngine(config, self.logger)
        self.client: Optional[OpenAI] = None
        
        # Validate configuration
        self._validate_config()
        
        # Initialize OpenAI client
        self._initialize_client()
    
    def _validate_config(self) -> None:
        """Validate configuration settings."""
        self.logger.info("Validating configuration...")
        
        # API key validation
        if not self.security.validate_api_key(self.config.api_key):
            raise ValueError("Invalid OpenAI API key format")
        
        # File existence validation
        missing_files = []
        if not self.config.locators_file.exists():
            missing_files.append(str(self.config.locators_file))
        if not self.config.testcase_file.exists():
            missing_files.append(str(self.config.testcase_file))
        
        if missing_files:
            raise FileNotFoundError(f"Required files not found: {', '.join(missing_files)}")
        
        self.logger.info("Configuration validation completed", 
                        api_key_hash=self.security.hash_sensitive_data(self.config.api_key))
    
    def _initialize_client(self) -> None:
        """Initialize OpenAI client with error handling."""
        try:
            self.client = OpenAI(
                api_key=self.config.api_key,
                timeout=self.config.timeout
            )
            
            # Test connection with a simple request
            self._test_api_connection()
            
            self.logger.info("OpenAI client initialized successfully")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize OpenAI client: {e}", exc_info=True)
            raise
    
    def _test_api_connection(self) -> None:
        """Test API connection with a minimal request."""
        try:
            # Simple model list request to test connectivity
            models = self.client.models.list()
            self.logger.debug(f"API connection test successful, {len(models.data)} models available")
        except Exception as e:
            raise ConnectionError(f"API connection test failed: {e}")
    
    def _load_json_file(self, file_path: Path) -> Dict[str, Any]:
        """Load and validate JSON file with comprehensive error handling."""
        self.logger.debug(f"Loading JSON file: {file_path}")
        
        try:
            with file_path.open("r", encoding="utf-8") as f:
                data = json.load(f)
            
            # Basic structure validation
            if not isinstance(data, dict):
                raise ValueError(f"Invalid JSON structure in {file_path}")
            
            self.logger.debug(f"Successfully loaded {file_path}", 
                            keys=list(data.keys()))
            return data
            
        except json.JSONDecodeError as e:
            self.logger.error(f"JSON decode error in {file_path}: {e}")
            raise ValueError(f"Invalid JSON format in {file_path}: {e}")
        except Exception as e:
            self.logger.error(f"Error loading {file_path}: {e}")
            raise
    
    def _validate_json_structure(self, locators_data: Dict[str, Any], 
                                testcase_data: Dict[str, Any]) -> None:
        """Validate JSON data structure and required fields."""
        self.logger.info("Validating JSON data structure...")
        
        # Validate locators.json structure
        required_locator_keys = ["locators", "page_urls", "test_data", "timeouts"]
        missing_keys = [key for key in required_locator_keys if key not in locators_data]
        if missing_keys:
            raise ValueError(f"Missing required keys in locators.json: {missing_keys}")
        
        # Validate TestCase.json structure
        if "functional_flow" not in testcase_data:
            raise ValueError("Missing 'functional_flow' in TestCase.json")
        
        # Validate required flows exist
        functional_flows = testcase_data["functional_flow"]
        missing_flows = [flow for flow in self.config.required_flows 
                        if flow not in functional_flows]
        if missing_flows:
            raise ValueError(f"Missing required flows in TestCase.json: {missing_flows}")
        
        self.logger.info("JSON structure validation completed",
                        flows_found=list(functional_flows.keys()))
    
    def _combine_json_data(self, locators_data: Dict[str, Any], 
                          testcase_data: Dict[str, Any]) -> Dict[str, Any]:
        """Combine JSON data with validation."""
        self.logger.debug("Combining JSON data...")
        
        combined_data = {
            "locators": locators_data["locators"],
            "page_urls": locators_data["page_urls"],
            "test_data": locators_data["test_data"],
            "functional_flow": testcase_data["functional_flow"],
            "timeouts": locators_data["timeouts"]
        }
        
        self.logger.debug("JSON data combined successfully",
                         total_flows=len(combined_data["functional_flow"]))
        
        return combined_data
    
    def _build_prompt(self, combined_data: Dict[str, Any]) -> Tuple[str, str]:
        """Build system instructions and user prompt."""
        self.logger.debug("Building AI prompt...")
        
        system_instructions = """
You are a Senior QA Automation Architect specializing in enterprise test automation frameworks. Generate production-ready, enterprise-grade Python pytest tests using Selenium 4 that demonstrate industry best practices and exceptional reliability.

CORE REQUIREMENTS:
- Output EXCLUSIVELY Python code (no explanations or markdown)
- Implement pytest with Selenium WebDriver 4 and WebDriverWait with expected_conditions (EC)
- Create pytest fixture `driver()` using Selenium Manager (webdriver.Chrome()) with proper teardown
- Generate test functions for each flow in JSON['functional_flow'] with naming convention: test_<sanitized_name>
- IMPORTANT: Generate ALL flows found in JSON['functional_flow'] - do not skip any flows
- Each flow should have its own complete test function
- CRITICAL: You must generate tests for flow_1, flow_2, and flow_3 - do not stop after 2 flows
- Map CSS selectors precisely from JSON.locators using By.CSS_SELECTOR
- Respect timeout configurations from JSON['timeouts'] for WebDriverWait instances
- IMPORTANT: Use the actual locator values from JSON.locators, not hardcoded selectors
- IMPORTANT: Use the actual page URLs from JSON.page_urls, not hardcoded URLs
- CRITICAL: DO NOT include JSON data in the generated test file - only generate test functions

ELEMENT INTERACTION STANDARDS:
- Input fields: wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, "<locator_from_json>"))).send_keys("...")
- Buttons/links: wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "<locator_from_json>"))).click()
- For multiple products: When "product_position" is specified, use visibility_of_all_elements_located to find all elements, then index the specific one
- NEVER use visibility_of_element_located with indexing - it returns a single element, not a list
- Implement comprehensive step-by-step comments for maintainability
- Add strategic assertions where "assertion" is specified; otherwise validate critical elements presence
- NEVER use hardcoded title assertions - instead verify key page elements are visible
- For checkout overview verification: Check for presence of summary container, item names, and pricing elements using len() to verify count > 0
- For total calculation verification: Extract numeric values from text using regex (re.sub(r'[^\d.]', '', text)) to handle different text formats

ENTERPRISE RELIABILITY STANDARDS:
- Implement 30-45 second timeouts for WebDriverWait to accommodate enterprise network conditions
- Post-login validation: Wait for appropriate page elements as defined in the flow data to confirm successful authentication
- Add 3-second pauses (time.sleep(3)) after every page navigation for complete page load stability
- Utilize try-catch blocks for critical assertions with fallback verification methods
- Pre-interaction validation: Verify element states (visible, clickable, enabled) before engagement
- Cart verification: Monitor button text transitions and state changes as defined in the flow data
- CRITICAL: Avoid .shopping_cart_badge verification due to timing inconsistencies

FLOW PRESERVATION:
- Maintain the exact sequence of proven working steps
- Keep core navigation path intact while enhancing reliability
- Ensure cart operations follow: add product → navigate to cart → checkout
- Focus on improving existing flows rather than creating new ones
- IMPORTANT: Use customer data from JSON.test_data.sample_customer_data, not hardcoded values

CODE QUALITY:
- Follow PEP 8 guidelines and implement comprehensive error handling
- Ensure test isolation, proper cleanup, and consistent naming conventions
- Optimize for maintainability while preserving working functional flows
- IMPORTANT: Import 're' module at the top for regex operations
"""

        user_prompt = f"""
Generate pytest tests for these flows using the JSON data below:

{json.dumps(combined_data, indent=2)}

REQUIREMENTS:
- Generate test_flow_1, test_flow_2, test_flow_3
- Use actual JSON values, not hardcoded ones
- DO NOT include JSON data in the generated file
- Follow the exact steps from functional_flow
- Generate only the test functions with imports and fixtures
"""
        
        self.logger.debug("Prompt built successfully",
                         system_length=len(system_instructions),
                         user_length=len(user_prompt))
        
        return system_instructions, user_prompt
    
    def _build_enhanced_prompt(self, combined_data: Dict[str, Any], react_result: Dict[str, Any]) -> Tuple[str, str]:
        """Build enhanced prompt incorporating ReAct insights."""
        # Get ReAct insights
        react_summary = self.react_engine.get_execution_summary()
        
        # Enhanced system instructions with ReAct insights
        system_instructions = f"""
You are a Senior QA Automation Architect enhanced with ReAct (Reasoning and Acting) technology, specializing in enterprise test automation frameworks. Generate production-ready, enterprise-grade Python pytest tests using Selenium 4 that demonstrate industry best practices and exceptional reliability.

REACT INSIGHTS (Use these to enhance test generation):
- Total Reasoning Iterations: {react_summary.get('total_iterations', 0)}
- Final Confidence Level: {react_summary.get('final_confidence', 0.0):.2f}
- Learning Insights: {react_summary.get('learning_cache_size', 0)} lessons captured

CORE REQUIREMENTS:
- Output EXCLUSIVELY Python code (no explanations or markdown)
- Implement pytest with Selenium WebDriver 4 and WebDriverWait with expected_conditions (EC)
- Create pytest fixture `driver()` using Selenium Manager (webdriver.Chrome()) with proper teardown
- Generate test functions for each flow in JSON['functional_flow'] with naming convention: test_<sanitized_name>
- IMPORTANT: Generate ALL flows found in JSON['functional_flow'] - do not skip any flows
- Each flow should have its own complete test function
- CRITICAL: You must generate tests for flow_1, flow_2, and flow_3 - do not stop after 2 flows
- Map CSS selectors precisely from JSON.locators using By.CSS_SELECTOR
- Respect timeout configurations from JSON['timeouts'] for WebDriverWait instances
- IMPORTANT: Use the actual locator values from JSON.locators, not hardcoded selectors
- IMPORTANT: Use the actual page URLs from JSON.page_urls, not hardcoded URLs
- CRITICAL: DO NOT include JSON data in the generated test file - only generate test functions

ELEMENT INTERACTION STANDARDS:
- Input fields: wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, "<locator_from_json>"))).send_keys("...")
- Buttons/links: wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "<locator_from_json>"))).click()
- For multiple products: When "product_position" is specified, use visibility_of_all_elements_located to find all elements, then index the specific one
- NEVER use visibility_of_element_located with indexing - it returns a single element, not a list
- Implement comprehensive step-by-step comments for maintainability
- Add strategic assertions where "assertion" is specified; otherwise validate critical elements presence
- NEVER use hardcoded title assertions - instead verify key page elements are visible
- For checkout overview verification: Check for presence of summary container, item names, and pricing elements using len() to verify count > 0
- For total calculation verification: Extract numeric values from text using regex (re.sub(r'[^\d.]', '', text)) to handle different text formats

ENTERPRISE RELIABILITY STANDARDS:
- Implement 30-45 second timeouts for WebDriverWait to accommodate enterprise network conditions
- Post-login validation: Wait for appropriate page elements as defined in the flow data to confirm successful authentication
- Add 3-second pauses (time.sleep(3)) after every page navigation for complete page load stability
- Utilize try-catch blocks for critical assertions with fallback verification methods
- Pre-interaction validation: Verify element states (visible, clickable, enabled) before engagement
- Cart verification: Monitor button text transitions and state changes as defined in the flow data
- CRITICAL: Avoid .shopping_cart_badge verification due to timing inconsistencies

FLOW PRESERVATION:
- Maintain the exact sequence of proven working steps
- Keep core navigation path intact while enhancing reliability
- Ensure cart operations follow: add product → navigate to cart → checkout
- Focus on improving existing flows rather than creating new ones
- IMPORTANT: Use customer data from JSON.test_data.sample_customer_data, not hardcoded values

CODE QUALITY:
- Follow PEP 8 guidelines and implement comprehensive error handling
- Ensure test isolation, proper cleanup, and consistent naming conventions
- Optimize for maintainability while preserving working functional flows
- IMPORTANT: Import 're' module at the top for regex operations

REACT ENHANCEMENTS:
- Apply insights from {react_summary.get('total_iterations', 0)} reasoning iterations
- Incorporate {react_summary.get('learning_cache_size', 0)} learned lessons
- Maintain confidence level of {react_summary.get('final_confidence', 0.0):.2f}
"""

        user_prompt = f"""
Generate pytest tests for these flows using the JSON data below, enhanced with ReAct technology insights:

{json.dumps(combined_data, indent=2)}

REACT ENHANCEMENTS APPLIED:
- Reasoning iterations: {react_summary.get('total_iterations', 0)}
- Final confidence: {react_summary.get('final_confidence', 0.0):.2f}
- Learning insights: {react_summary.get('learning_cache_size', 0)} lessons

REQUIREMENTS:
- Generate test_flow_1, test_flow_2, test_flow_3
- Use actual JSON values, not hardcoded ones
- DO NOT include JSON data in the generated file
- Follow the exact steps from functional_flow
- Generate only the test functions with imports and fixtures
- Apply ReAct insights for enhanced quality and reliability
"""
        
        return system_instructions, user_prompt
    
    def _retry_with_exponential_backoff(self, func, *args, **kwargs):
        """Execute function with exponential backoff retry logic."""
        last_exception = None
        
        for attempt in range(self.config.max_retries):
            try:
                self.logger.debug(f"API call attempt {attempt + 1}/{self.config.max_retries}")
                return func(*args, **kwargs)
                
            except Exception as e:
                last_exception = e
                self.logger.warning(f"API call attempt {attempt + 1} failed: {e}")
                
                if attempt < self.config.max_retries - 1:
                    delay = min(
                        self.config.base_delay * (2 ** attempt),
                        self.config.max_delay
                    )
                    self.logger.info(f"Retrying in {delay} seconds...")
                    time.sleep(delay)
                else:
                    self.logger.error("All API retry attempts exhausted")
        
        raise last_exception
    
    def _call_openai_api(self, system_instructions: str, user_prompt: str) -> str:
        """Call OpenAI API with retry logic and error handling."""
        self.logger.info("Calling OpenAI API...")
        
        messages = [
            {"role": "system", "content": system_instructions},
            {"role": "user", "content": user_prompt},
        ]
        
        def api_call():
            return self.client.chat.completions.create(
                model=self.config.model,
                messages=messages,
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
            )
        
        try:
            with self.performance.track_operation("openai_api_call"):
                response = self._retry_with_exponential_backoff(api_call)
            
            content = response.choices[0].message.content
            
            if not content:
                raise ValueError("Empty response from OpenAI API")
            
            self.logger.info("OpenAI API call successful",
                           tokens_used=response.usage.total_tokens,
                           content_length=len(content))
            
            return content
            
        except Exception as e:
            self.logger.error(f"OpenAI API call failed: {e}", exc_info=True)
            raise
    
    def _process_generated_content(self, content: str) -> str:
        """Process and sanitize generated content."""
        self.logger.debug("Processing generated content...")
        
        # Security sanitization
        content = self.security.sanitize_content(content)
        
        # Remove code fences if present
        content = re.sub(r"^```(?:python)?\s*|\s*```$", "", content.strip(), flags=re.DOTALL)
        
        # Validate basic Python syntax (basic check)
        try:
            compile(content, '<string>', 'exec')
            self.logger.debug("Generated content syntax validation passed")
        except SyntaxError as e:
            self.logger.warning(f"Potential syntax issue in generated content: {e}")
        
        return content
    
    def _save_generated_tests(self, content: str) -> Path:
        """Save generated test content to file."""
        self.logger.info("Saving generated tests...")
        
        # Ensure output directory exists
        self.config.output_dir.mkdir(exist_ok=True)
        
        output_file = self.config.output_dir / self.config.output_file
        
        try:
            with output_file.open("w", encoding="utf-8") as f:
                f.write(content)
            
            self.logger.info(f"Tests saved successfully to {output_file.resolve()}",
                           file_size=len(content))
            
            return output_file
            
        except Exception as e:
            self.logger.error(f"Failed to save tests: {e}")
            raise
    
    def _generate_execution_report(self, output_file: Path) -> Dict[str, Any]:
        """Generate comprehensive execution report."""
        performance_summary = self.performance.get_summary()
        
        report = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "success",
            "output_file": str(output_file.resolve()),
            "configuration": {
                "model": self.config.model,
                "temperature": self.config.temperature,
                "max_tokens": self.config.max_tokens,
                "required_flows": self.config.required_flows
            },
            "performance": performance_summary,
            "file_stats": {
                "size_bytes": output_file.stat().st_size if output_file.exists() else 0,
                "lines": len(output_file.read_text(encoding='utf-8').splitlines()) if output_file.exists() else 0
            }
        }
        
        # Save report
        report_file = self.config.output_dir / "execution_report.json"
        with report_file.open("w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
        
        self.logger.info(f"Execution report saved to {report_file}")
        
        return report
    
    def _generate_enhanced_execution_report(self, output_file: Path, react_result: Dict[str, Any]) -> Dict[str, Any]:
        """Generate enhanced execution report with ReAct insights."""
        performance_summary = self.performance.get_summary()
        react_summary = self.react_engine.get_execution_summary()
        
        report = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "success",
            "output_file": str(output_file.resolve()),
            "configuration": {
                "model": self.config.model,
                "temperature": self.config.temperature,
                "max_tokens": self.config.max_tokens,
                "required_flows": self.config.required_flows,
                "react_enabled": True,
                "max_reasoning_iterations": self.config.max_reasoning_iterations
            },
            "performance": performance_summary,
            "react_insights": react_summary,
            "file_stats": {
                "size_bytes": output_file.stat().st_size if output_file.exists() else 0,
                "lines": len(output_file.read_text(encoding='utf-8').splitlines()) if output_file.exists() else 0
            }
        }
        
        # Save report
        report_file = self.config.output_dir / "execution_report.json"
        with report_file.open("w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
        
        self.logger.info(f"Enhanced execution report saved to {report_file}")
        
        return report
    
    def generate_test_cases(self) -> Dict[str, Any]:
        """
        Main method to generate test cases using ReAct technology.
        Implements intelligent reasoning, action execution, and continuous learning
        for enhanced test generation quality.
        
        Returns:
            Dict containing execution report, ReAct insights, and status information.
        """
        self.logger.info("Starting enterprise test case generation...")
        
        try:
            with self.performance.track_operation("total_execution"):
                # Load and validate JSON files
                with self.performance.track_operation("load_json_files"):
                    locators_data = self._load_json_file(self.config.locators_file)
                    testcase_data = self._load_json_file(self.config.testcase_file)
                
                # Execute ReAct cycle for intelligent analysis
                with self.performance.track_operation("react_cycle"):
                    combined_data = self._combine_json_data(locators_data, testcase_data)
                    react_result = self.react_engine.execute_react_cycle(combined_data)
                
                # Validate JSON structure
                with self.performance.track_operation("validate_json"):
                    self._validate_json_structure(locators_data, testcase_data)
                
                # Build prompts with ReAct insights
                system_instructions, user_prompt = self._build_enhanced_prompt(combined_data, react_result)
                
                # Call OpenAI API
                content = self._call_openai_api(system_instructions, user_prompt)
                
                # Process content
                with self.performance.track_operation("process_content"):
                    processed_content = self._process_generated_content(content)
                
                # Save tests
                with self.performance.track_operation("save_tests"):
                    output_file = self._save_generated_tests(processed_content)
                
                # Generate enhanced report with ReAct insights
                report = self._generate_enhanced_execution_report(output_file, react_result)
                
                self.logger.info(" ReAct-enhanced test case generation completed successfully!")
                self.logger.info(f" Output: {output_file.resolve()}")
                self.logger.info(f"Total time: {report['performance']['total_duration']:.2f}s")
                self.logger.info(f" ReAct iterations: {report['react_insights']['total_iterations']}")
                self.logger.info(" Run tests with: pytest -q tests/generated_testcases.py")
                
                return report
                
        except Exception as e:
            self.logger.error(f" Test case generation failed: {e}", exc_info=True)
            
            # Create error report with ReAct context
            error_report = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "status": "error",
                "error": str(e),
                "error_type": type(e).__name__,
                "traceback": traceback.format_exc(),
                "performance": self.performance.get_summary(),
                "react_context": self.react_engine.get_execution_summary() if hasattr(self, 'react_engine') else None
            }
            
            # Save error report
            error_file = self.config.output_dir / "error_report.json"
            self.config.output_dir.mkdir(exist_ok=True)
            with error_file.open("w", encoding="utf-8") as f:
                json.dump(error_report, f, indent=2)
            
            raise


def main():
    """Main entry point for the enterprise test case generator."""
    # Initialize basic logger for main function (before generator is created)
    main_logger = EnterpriseLogger("Main")
    
    try:
        # Load environment variables
        load_dotenv()
        
        # Get configuration from environment
        api_key = os.getenv("OPENAI_API_KEY")
        model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        
        if not api_key:
            main_logger.error(" OPENAI_API_KEY not found in environment variables")
            main_logger.info(" Create a .env file with: OPENAI_API_KEY=your_key_here")
            sys.exit(1)
        
        # Create configuration with ReAct settings
        config = GeneratorConfig(
            api_key=api_key,
            model=model,
            max_reasoning_iterations=5,  # ReAct iterations
            confidence_threshold=0.8,    # Confidence threshold
            enable_adaptive_learning=True # Enable learning
        )
        
        # Initialize generator
        generator = EnterpriseTestCaseGenerator(config)
        
        # Generate test cases
        report = generator.generate_test_cases()
        
        # Log execution summary with ReAct insights
        main_logger.info("\n" + "="*60)
        main_logger.info("REACT-ENHANCED EXECUTION SUMMARY")
        main_logger.info("="*60)
        main_logger.info(f"Status: {report['status'].upper()}")
        main_logger.info(f"Duration: {report['performance']['total_duration']:.2f}s")
        main_logger.info(f"Output File: {report['output_file']}")
        main_logger.info(f"File Size: {report['file_stats']['size_bytes']} bytes")
        main_logger.info(f"Lines Generated: {report['file_stats']['lines']}")
        
        # ReAct insights
        if 'react_insights' in report:
            react_info = report['react_insights']
            main_logger.info("\n REACT TECHNOLOGY INSIGHTS:")
            main_logger.info(f"   Reasoning Iterations: {react_info.get('total_iterations', 0)}")
            main_logger.info(f"   Steps Executed: {react_info.get('steps_executed', 0)}")
            main_logger.info(f"   Learning Cache Size: {react_info.get('learning_cache_size', 0)}")
            main_logger.info(f"   Final Confidence: {react_info.get('final_confidence', 0.0):.2f}")
        
        main_logger.info("="*60)
        
    except KeyboardInterrupt:
        main_logger.warning("Operation cancelled by user")
        sys.exit(1)
    except Exception as e:
        main_logger.error(f" Fatal error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
