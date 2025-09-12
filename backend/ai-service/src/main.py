from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from contextlib import asynccontextmanager
import uvicorn
import logging
from typing import Dict, Any
import os

from .core.marl_environment import MARLEnvironment
from .agents.student_agent import StudentEngagementAgent
from .agents.content_agent import ContentGenerationAgent
from .agents.assessment_agent import AssessmentAgent
from .agents.community_agent import CommunityAgent
from .agents.impact_agent import ImpactVerificationAgent
from .services.model_manager import ModelManager
from .services.training_service import TrainingService
from .api.routes import marl, agents, training, inference
from .core.config import settings
from .utils.logger import setup_logger

# Setup logging
logger = setup_logger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    # Startup
    logger.info("🚀 Starting EcoLearn AI Service...")
    
    # Initialize MARL environment
    app.state.marl_env = MARLEnvironment()
    await app.state.marl_env.initialize()
    
    # Initialize agents
    app.state.student_agent = StudentEngagementAgent()
    app.state.content_agent = ContentGenerationAgent()
    app.state.assessment_agent = AssessmentAgent()
    app.state.community_agent = CommunityAgent()
    app.state.impact_agent = ImpactVerificationAgent()
    
    # Initialize services
    app.state.model_manager = ModelManager()
    app.state.training_service = TrainingService()
    
    # Load pre-trained models
    await app.state.model_manager.load_models()
    
    logger.info("✅ EcoLearn AI Service initialized successfully")
    
    yield
    
    # Shutdown
    logger.info("🛑 Shutting down EcoLearn AI Service...")
    
    # Save models and cleanup
    await app.state.model_manager.save_models()
    await app.state.marl_env.cleanup()
    
    logger.info("✅ EcoLearn AI Service shutdown complete")

# Create FastAPI app
app = FastAPI(
    title="EcoLearn AI Service",
    description="Multi-Agent Reinforcement Learning service for environmental education",
    version="1.0.0",
    lifespan=lifespan
)

# Add middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(GZipMiddleware, minimum_size=1000)

# Include routers
app.include_router(marl.router, prefix="/api/marl", tags=["MARL"])
app.include_router(agents.router, prefix="/api/agents", tags=["Agents"])
app.include_router(training.router, prefix="/api/training", tags=["Training"])
app.include_router(inference.router, prefix="/api/inference", tags=["Inference"])

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": "EcoLearn AI Service",
        "version": "1.0.0",
        "status": "running",
        "description": "Multi-Agent Reinforcement Learning for Environmental Education"
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        # Check MARL environment
        marl_status = app.state.marl_env.get_status() if hasattr(app.state, 'marl_env') else "not_initialized"
        
        # Check model manager
        model_status = await app.state.model_manager.health_check() if hasattr(app.state, 'model_manager') else "not_initialized"
        
        return {
            "status": "healthy",
            "service": "ai-service",
            "marl_environment": marl_status,
            "model_manager": model_status,
            "agents": {
                "student_agent": "active" if hasattr(app.state, 'student_agent') else "inactive",
                "content_agent": "active" if hasattr(app.state, 'content_agent') else "inactive",
                "assessment_agent": "active" if hasattr(app.state, 'assessment_agent') else "inactive",
                "community_agent": "active" if hasattr(app.state, 'community_agent') else "inactive",
                "impact_agent": "active" if hasattr(app.state, 'impact_agent') else "inactive"
            }
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail="Service unhealthy")

@app.get("/metrics")
async def get_metrics():
    """Get service metrics"""
    try:
        metrics = {
            "marl_environment": app.state.marl_env.get_metrics(),
            "agents": {
                "student_agent": app.state.student_agent.get_metrics(),
                "content_agent": app.state.content_agent.get_metrics(),
                "assessment_agent": app.state.assessment_agent.get_metrics(),
                "community_agent": app.state.community_agent.get_metrics(),
                "impact_agent": app.state.impact_agent.get_metrics()
            },
            "model_manager": await app.state.model_manager.get_metrics(),
            "training_service": app.state.training_service.get_metrics()
        }
        return metrics
    except Exception as e:
        logger.error(f"Failed to get metrics: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve metrics")

@app.post("/agents/coordinate")
async def coordinate_agents(request: Dict[str, Any]):
    """Coordinate multi-agent action"""
    try:
        # Extract request data
        student_id = request.get("student_id")
        action_type = request.get("action_type")
        context = request.get("context", {})
        
        if not student_id or not action_type:
            raise HTTPException(status_code=400, detail="Missing required parameters")
        
        # Coordinate agents based on action type
        result = await app.state.marl_env.coordinate_agents(
            student_id=student_id,
            action_type=action_type,
            context=context
        )
        
        return {
            "success": True,
            "result": result,
            "timestamp": result.get("timestamp")
        }
        
    except Exception as e:
        logger.error(f"Agent coordination failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/training/start")
async def start_training(background_tasks: BackgroundTasks, config: Dict[str, Any]):
    """Start MARL training"""
    try:
        # Validate training config
        if not config.get("training_type"):
            raise HTTPException(status_code=400, detail="Training type required")
        
        # Start training in background
        background_tasks.add_task(
            app.state.training_service.start_training,
            config
        )
        
        return {
            "success": True,
            "message": "Training started",
            "training_id": config.get("training_id", "default")
        }
        
    except Exception as e:
        logger.error(f"Failed to start training: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/training/status/{training_id}")
async def get_training_status(training_id: str):
    """Get training status"""
    try:
        status = await app.state.training_service.get_training_status(training_id)
        return {
            "success": True,
            "training_id": training_id,
            "status": status
        }
    except Exception as e:
        logger.error(f"Failed to get training status: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
        log_level="info"
    )