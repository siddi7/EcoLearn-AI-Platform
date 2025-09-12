import numpy as np
import torch
import torch.nn as nn
from typing import Dict, List, Any, Optional, Tuple
import asyncio
import logging
from dataclasses import dataclass
from enum import Enum
import json
from datetime import datetime

from ..utils.logger import setup_logger

logger = setup_logger(__name__)

class ActionType(Enum):
    """Types of actions in the MARL environment"""
    CONTENT_REQUEST = "content_request"
    ASSESSMENT_SUBMIT = "assessment_submit"
    ACHIEVEMENT_CLAIM = "achievement_claim"
    PEER_INTERACTION = "peer_interaction"
    LEARNING_UPDATE = "learning_update"

@dataclass
class AgentState:
    """State representation for MARL agents"""
    agent_id: str
    agent_type: str
    state_vector: np.ndarray
    last_action: Optional[str] = None
    reward: float = 0.0
    done: bool = False
    info: Dict[str, Any] = None

@dataclass
class EnvironmentState:
    """Global environment state"""
    student_states: Dict[str, Dict[str, Any]]
    content_states: Dict[str, Dict[str, Any]]
    interaction_history: List[Dict[str, Any]]
    global_metrics: Dict[str, float]
    timestamp: datetime

class MARLEnvironment:
    """
    Multi-Agent Reinforcement Learning Environment for EcoLearn AI
    
    This environment coordinates 5 specialized agents:
    1. Student Engagement Agent
    2. Content Generation Agent  
    3. Assessment Agent
    4. Community Agent
    5. Impact Verification Agent
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or self._get_default_config()
        
        # Environment state
        self.state = None
        self.agents = {}
        self.action_space_size = 64
        self.state_space_size = 128
        
        # Metrics tracking
        self.episode_count = 0
        self.total_rewards = {}
        self.performance_metrics = {}
        
        # Coordination mechanisms
        self.message_queue = asyncio.Queue()
        self.shared_memory = {}
        
        # Reward system
        self.reward_weights = {
            'engagement': 0.3,
            'learning_outcome': 0.25,
            'environmental_impact': 0.2,
            'social_interaction': 0.15,
            'system_efficiency': 0.1
        }
        
        logger.info("MARL Environment initialized")

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration for MARL environment"""
        return {
            'max_episode_length': 1000,
            'reward_scale': 1.0,
            'state_normalization': True,
            'action_masking': True,
            'communication_enabled': True,
            'memory_size': 10000,
            'batch_size': 32,
            'learning_rate': 0.001,
            'gamma': 0.99,
            'epsilon': 0.1,
            'target_update_freq': 100
        }

    async def initialize(self):
        """Initialize the MARL environment"""
        try:
            # Initialize environment state
            self.state = EnvironmentState(
                student_states={},
                content_states={},
                interaction_history=[],
                global_metrics={
                    'total_students': 0,
                    'active_sessions': 0,
                    'content_generated': 0,
                    'assessments_completed': 0,
                    'achievements_verified': 0,
                    'environmental_impact': 0.0
                },
                timestamp=datetime.now()
            )
            
            # Initialize shared memory
            self.shared_memory = {
                'student_profiles': {},
                'content_cache': {},
                'assessment_results': {},
                'community_graph': {},
                'impact_records': {}
            }
            
            # Initialize agent communication
            await self._setup_agent_communication()
            
            logger.info("✅ MARL Environment initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize MARL environment: {e}")
            raise

    async def _setup_agent_communication(self):
        """Setup inter-agent communication system"""
        self.communication_channels = {
            'student_to_content': asyncio.Queue(),
            'content_to_assessment': asyncio.Queue(),
            'assessment_to_community': asyncio.Queue(),
            'community_to_impact': asyncio.Queue(),
            'impact_to_student': asyncio.Queue(),
            'broadcast': asyncio.Queue()
        }

    def register_agent(self, agent_id: str, agent_type: str, agent_instance):
        """Register an agent with the environment"""
        self.agents[agent_id] = {
            'type': agent_type,
            'instance': agent_instance,
            'state': AgentState(
                agent_id=agent_id,
                agent_type=agent_type,
                state_vector=np.zeros(self.state_space_size)
            ),
            'performance': {
                'total_reward': 0.0,
                'episode_rewards': [],
                'actions_taken': 0,
                'success_rate': 0.0
            }
        }
        
        # Initialize agent-specific reward tracking
        self.total_rewards[agent_id] = 0.0
        
        logger.info(f"Agent registered: {agent_id} ({agent_type})")

    async def coordinate_agents(self, student_id: str, action_type: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Coordinate multi-agent action for a specific student interaction
        
        This is the core coordination mechanism that orchestrates all 5 agents
        """
        try:
            coordination_id = f"{student_id}_{action_type}_{datetime.now().timestamp()}"
            
            logger.info(f"Starting agent coordination: {coordination_id}")
            
            # Step 1: Student Agent analyzes current state and determines optimal strategy
            student_analysis = await self._coordinate_student_agent(student_id, context)
            
            # Step 2: Based on student needs, coordinate other agents
            coordination_result = {
                'coordination_id': coordination_id,
                'student_id': student_id,
                'action_type': action_type,
                'timestamp': datetime.now().isoformat(),
                'agents_involved': [],
                'results': {}
            }
            
            if action_type == ActionType.CONTENT_REQUEST.value:
                # Content Agent generates personalized content
                content_result = await self._coordinate_content_agent(student_id, student_analysis, context)
                coordination_result['agents_involved'].append('content_agent')
                coordination_result['results']['content'] = content_result
                
                # Assessment Agent creates relevant assessments
                assessment_result = await self._coordinate_assessment_agent(student_id, content_result, context)
                coordination_result['agents_involved'].append('assessment_agent')
                coordination_result['results']['assessment'] = assessment_result
                
            elif action_type == ActionType.PEER_INTERACTION.value:
                # Community Agent facilitates peer connections
                community_result = await self._coordinate_community_agent(student_id, student_analysis, context)
                coordination_result['agents_involved'].append('community_agent')
                coordination_result['results']['community'] = community_result
                
            elif action_type == ActionType.ACHIEVEMENT_CLAIM.value:
                # Impact Agent verifies environmental actions
                impact_result = await self._coordinate_impact_agent(student_id, context)
                coordination_result['agents_involved'].append('impact_agent')
                coordination_result['results']['impact'] = impact_result
            
            # Step 3: Update environment state and calculate rewards
            await self._update_environment_state(coordination_result)
            
            # Step 4: Calculate and distribute rewards to agents
            rewards = await self._calculate_coordination_rewards(coordination_result)
            coordination_result['rewards'] = rewards
            
            # Step 5: Update agent states and trigger learning
            await self._update_agent_states(coordination_result)
            
            logger.info(f"Agent coordination completed: {coordination_id}")
            
            return coordination_result
            
        except Exception as e:
            logger.error(f"Agent coordination failed: {e}")
            raise

    async def _coordinate_student_agent(self, student_id: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Coordinate Student Engagement Agent"""
        if 'student_agent' not in self.agents:
            raise ValueError("Student agent not registered")
        
        agent = self.agents['student_agent']['instance']
        
        # Get current student state
        student_state = self._get_student_state(student_id)
        
        # Agent analyzes engagement and determines optimal strategy
        analysis = await agent.analyze_engagement(student_id, student_state, context)
        
        # Update agent state
        self.agents['student_agent']['state'].state_vector = analysis['state_vector']
        self.agents['student_agent']['state'].last_action = analysis['recommended_action']
        
        return analysis

    async def _coordinate_content_agent(self, student_id: str, student_analysis: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Coordinate Content Generation Agent"""
        if 'content_agent' not in self.agents:
            raise ValueError("Content agent not registered")
        
        agent = self.agents['content_agent']['instance']
        
        # Generate personalized content based on student analysis
        content_request = {
            'student_id': student_id,
            'difficulty_level': student_analysis.get('optimal_difficulty', 5),
            'learning_style': student_analysis.get('learning_style', 'mixed'),
            'interests': student_analysis.get('interests', []),
            'location': context.get('location', {}),
            'season': context.get('season', 'current')
        }
        
        content_result = await agent.generate_content(content_request)
        
        # Update shared memory
        self.shared_memory['content_cache'][student_id] = content_result
        
        return content_result

    async def _coordinate_assessment_agent(self, student_id: str, content_result: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Coordinate Assessment Agent"""
        if 'assessment_agent' not in self.agents:
            raise ValueError("Assessment agent not registered")
        
        agent = self.agents['assessment_agent']['instance']
        
        # Create adaptive assessment based on generated content
        assessment_request = {
            'student_id': student_id,
            'content_id': content_result.get('content_id'),
            'learning_objectives': content_result.get('learning_objectives', []),
            'difficulty_level': content_result.get('difficulty_level', 5),
            'assessment_type': context.get('assessment_type', 'adaptive')
        }
        
        assessment_result = await agent.create_assessment(assessment_request)
        
        return assessment_result

    async def _coordinate_community_agent(self, student_id: str, student_analysis: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Coordinate Community Agent"""
        if 'community_agent' not in self.agents:
            raise ValueError("Community agent not registered")
        
        agent = self.agents['community_agent']['instance']
        
        # Facilitate peer connections and community interactions
        community_request = {
            'student_id': student_id,
            'interaction_type': context.get('interaction_type', 'peer_learning'),
            'interests': student_analysis.get('interests', []),
            'skill_level': student_analysis.get('skill_level', 'beginner'),
            'location': context.get('location', {})
        }
        
        community_result = await agent.facilitate_interaction(community_request)
        
        return community_result

    async def _coordinate_impact_agent(self, student_id: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Coordinate Impact Verification Agent"""
        if 'impact_agent' not in self.agents:
            raise ValueError("Impact agent not registered")
        
        agent = self.agents['impact_agent']['instance']
        
        # Verify environmental actions and calculate impact
        verification_request = {
            'student_id': student_id,
            'action_type': context.get('environmental_action_type'),
            'evidence': context.get('evidence', {}),
            'location': context.get('location', {}),
            'timestamp': context.get('timestamp', datetime.now().isoformat())
        }
        
        impact_result = await agent.verify_impact(verification_request)
        
        return impact_result

    def _get_student_state(self, student_id: str) -> Dict[str, Any]:
        """Get current state for a student"""
        if student_id not in self.state.student_states:
            # Initialize new student state
            self.state.student_states[student_id] = {
                'engagement_level': 0.5,
                'learning_progress': 0.0,
                'skill_levels': {},
                'preferences': {},
                'interaction_history': [],
                'achievements': [],
                'environmental_impact': 0.0,
                'last_activity': datetime.now().isoformat()
            }
        
        return self.state.student_states[student_id]

    async def _update_environment_state(self, coordination_result: Dict[str, Any]):
        """Update global environment state based on coordination result"""
        student_id = coordination_result['student_id']
        
        # Update student state
        student_state = self._get_student_state(student_id)
        student_state['last_activity'] = coordination_result['timestamp']
        
        # Update interaction history
        self.state.interaction_history.append({
            'coordination_id': coordination_result['coordination_id'],
            'student_id': student_id,
            'action_type': coordination_result['action_type'],
            'agents_involved': coordination_result['agents_involved'],
            'timestamp': coordination_result['timestamp']
        })
        
        # Update global metrics
        self.state.global_metrics['active_sessions'] += 1
        
        if 'content_agent' in coordination_result['agents_involved']:
            self.state.global_metrics['content_generated'] += 1
        
        if 'assessment_agent' in coordination_result['agents_involved']:
            self.state.global_metrics['assessments_completed'] += 1
        
        if 'impact_agent' in coordination_result['agents_involved']:
            self.state.global_metrics['achievements_verified'] += 1

    async def _calculate_coordination_rewards(self, coordination_result: Dict[str, Any]) -> Dict[str, float]:
        """Calculate rewards for each agent based on coordination outcome"""
        rewards = {}
        
        # Base reward for successful coordination
        base_reward = 1.0
        
        # Calculate agent-specific rewards
        for agent_id in coordination_result['agents_involved']:
            agent_reward = base_reward
            
            # Agent-specific reward calculations
            if agent_id == 'student_agent':
                # Reward based on engagement improvement
                engagement_improvement = coordination_result['results'].get('engagement_delta', 0)
                agent_reward += engagement_improvement * self.reward_weights['engagement']
            
            elif agent_id == 'content_agent':
                # Reward based on content relevance and quality
                content_quality = coordination_result['results'].get('content', {}).get('quality_score', 0.5)
                agent_reward += content_quality * self.reward_weights['learning_outcome']
            
            elif agent_id == 'assessment_agent':
                # Reward based on assessment effectiveness
                assessment_effectiveness = coordination_result['results'].get('assessment', {}).get('effectiveness', 0.5)
                agent_reward += assessment_effectiveness * self.reward_weights['learning_outcome']
            
            elif agent_id == 'community_agent':
                # Reward based on social interaction success
                interaction_success = coordination_result['results'].get('community', {}).get('success_rate', 0.5)
                agent_reward += interaction_success * self.reward_weights['social_interaction']
            
            elif agent_id == 'impact_agent':
                # Reward based on environmental impact verified
                environmental_impact = coordination_result['results'].get('impact', {}).get('impact_score', 0.0)
                agent_reward += environmental_impact * self.reward_weights['environmental_impact']
            
            rewards[agent_id] = agent_reward
            
            # Update total rewards
            if agent_id in self.total_rewards:
                self.total_rewards[agent_id] += agent_reward
        
        return rewards

    async def _update_agent_states(self, coordination_result: Dict[str, Any]):
        """Update agent states and trigger learning updates"""
        rewards = coordination_result.get('rewards', {})
        
        for agent_id in coordination_result['agents_involved']:
            if agent_id in self.agents:
                agent_info = self.agents[agent_id]
                
                # Update agent state
                agent_info['state'].reward = rewards.get(agent_id, 0.0)
                agent_info['performance']['total_reward'] += agent_info['state'].reward
                agent_info['performance']['actions_taken'] += 1
                
                # Trigger agent learning update
                agent_instance = agent_info['instance']
                if hasattr(agent_instance, 'update_policy'):
                    await agent_instance.update_policy(
                        state=agent_info['state'].state_vector,
                        action=agent_info['state'].last_action,
                        reward=agent_info['state'].reward,
                        next_state=agent_info['state'].state_vector  # Simplified for now
                    )

    def get_status(self) -> str:
        """Get current environment status"""
        if self.state is None:
            return "not_initialized"
        
        return "active" if len(self.agents) > 0 else "idle"

    def get_metrics(self) -> Dict[str, Any]:
        """Get environment performance metrics"""
        if self.state is None:
            return {"status": "not_initialized"}
        
        return {
            "status": self.get_status(),
            "episode_count": self.episode_count,
            "registered_agents": len(self.agents),
            "total_rewards": self.total_rewards,
            "global_metrics": self.state.global_metrics,
            "performance_metrics": {
                agent_id: agent_info['performance']
                for agent_id, agent_info in self.agents.items()
            }
        }

    async def cleanup(self):
        """Cleanup environment resources"""
        try:
            # Save final states
            if self.state:
                logger.info("Saving final environment state...")
            
            # Clear queues
            for channel in self.communication_channels.values():
                while not channel.empty():
                    try:
                        channel.get_nowait()
                    except asyncio.QueueEmpty:
                        break
            
            # Reset state
            self.state = None
            self.agents = {}
            
            logger.info("✅ MARL Environment cleanup completed")
            
        except Exception as e:
            logger.error(f"Error during environment cleanup: {e}")

    def reset(self) -> Dict[str, np.ndarray]:
        """Reset environment for new episode"""
        self.episode_count += 1
        
        # Reset agent states
        observations = {}
        for agent_id, agent_info in self.agents.items():
            agent_info['state'].state_vector = np.zeros(self.state_space_size)
            agent_info['state'].reward = 0.0
            agent_info['state'].done = False
            observations[agent_id] = agent_info['state'].state_vector
        
        return observations

    def step(self, actions: Dict[str, int]) -> Tuple[Dict[str, np.ndarray], Dict[str, float], Dict[str, bool], Dict[str, Any]]:
        """Execute one step in the environment"""
        observations = {}
        rewards = {}
        dones = {}
        infos = {}
        
        # Process actions for each agent
        for agent_id, action in actions.items():
            if agent_id in self.agents:
                agent_info = self.agents[agent_id]
                
                # Update agent state based on action
                # This is a simplified implementation
                agent_info['state'].state_vector = np.random.random(self.state_space_size)
                agent_info['state'].reward = np.random.random() * 2 - 1  # Random reward for now
                agent_info['state'].done = False
                
                observations[agent_id] = agent_info['state'].state_vector
                rewards[agent_id] = agent_info['state'].reward
                dones[agent_id] = agent_info['state'].done
                infos[agent_id] = {"action": action}
        
        return observations, rewards, dones, infos