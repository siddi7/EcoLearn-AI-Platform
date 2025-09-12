import logging
import sys
from typing import Optional
from datetime import datetime
import json
import structlog
from pathlib import Path

def setup_logger(name: str, level: str = "INFO") -> structlog.stdlib.BoundLogger:
    """
    Set up structured logging for EcoLearn AI services
    
    Args:
        name: Logger name (usually __name__)
        level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        
    Returns:
        Configured structured logger
    """
    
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
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    
    # Configure standard library logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, level.upper())
    )
    
    # Create and return logger
    logger = structlog.get_logger(name)
    
    return logger

class AIServiceLogger:
    """
    Specialized logger for AI service operations
    """
    
    def __init__(self, service_name: str):
        self.service_name = service_name
        self.logger = setup_logger(service_name)
        
    def log_model_operation(self, operation: str, model_name: str, 
                           duration: Optional[float] = None, 
                           success: bool = True, **kwargs):
        """Log AI model operations"""
        self.logger.info(
            "model_operation",
            service=self.service_name,
            operation=operation,
            model=model_name,
            duration_ms=duration * 1000 if duration else None,
            success=success,
            **kwargs
        )
    
    def log_agent_action(self, agent_type: str, action: str, 
                        student_id: Optional[str] = None,
                        success: bool = True, **kwargs):
        """Log MARL agent actions"""
        self.logger.info(
            "agent_action",
            service=self.service_name,
            agent_type=agent_type,
            action=action,
            student_id=student_id,
            success=success,
            **kwargs
        )
    
    def log_content_generation(self, content_type: str, language: str,
                             quality_score: Optional[float] = None,
                             generation_time: Optional[float] = None,
                             **kwargs):
        """Log content generation events"""
        self.logger.info(
            "content_generation",
            service=self.service_name,
            content_type=content_type,
            language=language,
            quality_score=quality_score,
            generation_time_ms=generation_time * 1000 if generation_time else None,
            **kwargs
        )
    
    def log_performance_metrics(self, metrics: dict):
        """Log performance metrics"""
        self.logger.info(
            "performance_metrics",
            service=self.service_name,
            **metrics
        )
    
    def log_error(self, error_type: str, error_message: str, 
                  context: Optional[dict] = None, **kwargs):
        """Log errors with context"""
        self.logger.error(
            "service_error",
            service=self.service_name,
            error_type=error_type,
            error_message=error_message,
            context=context or {},
            **kwargs
        )
    
    def log_training_event(self, event_type: str, model_name: str,
                          epoch: Optional[int] = None,
                          loss: Optional[float] = None,
                          **kwargs):
        """Log training events"""
        self.logger.info(
            "training_event",
            service=self.service_name,
            event_type=event_type,
            model=model_name,
            epoch=epoch,
            loss=loss,
            **kwargs
        )

# Global logger instances for different services
content_logger = AIServiceLogger("content_agent")
student_logger = AIServiceLogger("student_agent")
assessment_logger = AIServiceLogger("assessment_agent")
community_logger = AIServiceLogger("community_agent")
impact_logger = AIServiceLogger("impact_agent")
marl_logger = AIServiceLogger("marl_environment")