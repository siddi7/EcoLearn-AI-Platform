import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
import torch.nn.functional as F
from typing import Dict, List, Any, Optional, Tuple
import json
import asyncio
from datetime import datetime, timedelta
from dataclasses import dataclass
import logging

from ..models.dqn import DQN, ReplayBuffer
from ..utils.logger import setup_logger

logger = setup_logger(__name__)

@dataclass
class StudentProfile:
    """Student profile for engagement analysis"""
    student_id: str
    learning_style: str  # visual, auditory, kinesthetic, mixed
    attention_span: float  # 0.0 to 1.0
    difficulty_preference: float  # 0.0 to 1.0
    engagement_history: List[float]
    completion_rates: List[float]
    interaction_patterns: Dict[str, Any]
    environmental_interests: List[str]
    skill_levels: Dict[str, float]
    social_preferences: Dict[str, float]

class StudentEngagementAgent:
    """
    Student Engagement Agent - Core MARL Agent #1
    
    Responsibilities:
    - Analyze student engagement patterns
    - Optimize learning paths for individual students
    - Predict optimal difficulty and content timing
    - Maintain flow state and prevent frustration
    - Adapt to learning style preferences
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or self._get_default_config()
        
        # Neural network components
        self.state_size = 128
        self.action_size = 64
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        
        # Initialize DQN networks
        self.q_network = DQN(self.state_size, self.action_size).to(self.device)
        self.target_network = DQN(self.state_size, self.action_size).to(self.device)
        self.optimizer = optim.Adam(self.q_network.parameters(), lr=self.config['learning_rate'])
        
        # Experience replay
        self.memory = ReplayBuffer(self.config['memory_size'])
        
        # Agent state
        self.student_profiles = {}
        self.engagement_models = {}
        self.performance_metrics = {
            'total_interactions': 0,
            'successful_engagements': 0,
            'average_engagement_improvement': 0.0,
            'flow_state_maintenance': 0.0
        }
        
        # Engagement tracking
        self.engagement_thresholds = {
            'low': 0.3,
            'medium': 0.6,
            'high': 0.8
        }
        
        logger.info("Student Engagement Agent initialized")

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration"""
        return {
            'learning_rate': 0.001,
            'gamma': 0.99,
            'epsilon': 0.1,
            'epsilon_decay': 0.995,
            'epsilon_min': 0.01,
            'memory_size': 10000,
            'batch_size': 32,
            'target_update_freq': 100,
            'engagement_window': 10,  # Number of recent interactions to consider
            'flow_state_target': 0.85  # Target engagement level for flow state
        }

    async def analyze_engagement(self, student_id: str, student_state: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze student engagement and determine optimal learning strategy
        
        Args:
            student_id: Unique student identifier
            student_state: Current student state from environment
            context: Additional context (time, location, etc.)
            
        Returns:
            Analysis result with recommendations
        """
        try:
            # Get or create student profile
            profile = await self._get_student_profile(student_id, student_state)
            
            # Encode current state
            state_vector = self._encode_student_state(profile, context)
            
            # Predict optimal action using DQN
            with torch.no_grad():
                q_values = self.q_network(torch.FloatTensor(state_vector).unsqueeze(0).to(self.device))
                action = q_values.argmax().item()
            
            # Decode action to engagement strategy
            engagement_strategy = self._decode_action(action, profile)
            
            # Calculate engagement predictions
            engagement_prediction = self._predict_engagement(profile, engagement_strategy)
            
            # Update performance metrics
            self.performance_metrics['total_interactions'] += 1
            
            analysis_result = {
                'student_id': student_id,
                'current_engagement': profile.engagement_history[-1] if profile.engagement_history else 0.5,
                'predicted_engagement': engagement_prediction,
                'engagement_strategy': engagement_strategy,
                'optimal_difficulty': engagement_strategy['difficulty_level'],
                'learning_style': profile.learning_style,
                'recommended_action': action,
                'state_vector': state_vector,
                'flow_state_probability': self._calculate_flow_probability(profile, engagement_strategy),
                'intervention_needed': engagement_prediction < self.engagement_thresholds['low'],
                'timestamp': datetime.now().isoformat()
            }
            
            # Store experience for learning
            if len(profile.engagement_history) > 1:
                prev_engagement = profile.engagement_history[-2]
                reward = engagement_prediction - prev_engagement
                self.memory.push(state_vector, action, reward, state_vector, False)
            
            # Update student profile
            await self._update_student_profile(student_id, profile, engagement_strategy, engagement_prediction)
            
            logger.info(f"Engagement analysis completed for student {student_id}: {engagement_prediction:.3f}")
            
            return analysis_result
            
        except Exception as e:
            logger.error(f"Engagement analysis failed for student {student_id}: {e}")
            raise

    async def _get_student_profile(self, student_id: str, student_state: Dict[str, Any]) -> StudentProfile:
        """Get or create student profile"""
        if student_id not in self.student_profiles:
            # Create new profile from student state
            self.student_profiles[student_id] = StudentProfile(
                student_id=student_id,
                learning_style=student_state.get('learning_style', 'mixed'),
                attention_span=student_state.get('attention_span', 0.5),
                difficulty_preference=student_state.get('difficulty_preference', 0.5),
                engagement_history=[student_state.get('engagement_level', 0.5)],
                completion_rates=[student_state.get('completion_rate', 0.0)],
                interaction_patterns=student_state.get('interaction_patterns', {}),
                environmental_interests=student_state.get('environmental_interests', []),
                skill_levels=student_state.get('skill_levels', {}),
                social_preferences=student_state.get('social_preferences', {})
            )
        
        return self.student_profiles[student_id]

    def _encode_student_state(self, profile: StudentProfile, context: Dict[str, Any]) -> np.ndarray:
        """Encode student profile and context into state vector"""
        state_vector = np.zeros(self.state_size)
        
        # Basic profile features (0-20)
        state_vector[0] = self._encode_learning_style(profile.learning_style)
        state_vector[1] = profile.attention_span
        state_vector[2] = profile.difficulty_preference
        
        # Engagement history features (3-12)
        recent_engagement = profile.engagement_history[-self.config['engagement_window']:]
        for i, engagement in enumerate(recent_engagement):
            if i < 10:
                state_vector[3 + i] = engagement
        
        # Completion rate features (13-22)
        recent_completion = profile.completion_rates[-10:]
        for i, completion in enumerate(recent_completion):
            if i < 10:
                state_vector[13 + i] = completion
        
        # Skill level features (23-32)
        skill_categories = ['climate_science', 'biodiversity', 'renewable_energy', 'waste_management', 
                          'water_conservation', 'sustainable_agriculture', 'environmental_policy', 
                          'green_technology', 'conservation_biology', 'environmental_economics']
        
        for i, category in enumerate(skill_categories):
            state_vector[23 + i] = profile.skill_levels.get(category, 0.0)
        
        # Environmental interests (33-42)
        interest_categories = ['climate_change', 'wildlife_conservation', 'renewable_energy', 
                             'sustainable_living', 'pollution_control', 'forest_conservation',
                             'marine_conservation', 'urban_sustainability', 'green_technology', 'eco_tourism']
        
        for i, category in enumerate(interest_categories):
            state_vector[33 + i] = 1.0 if category in profile.environmental_interests else 0.0
        
        # Social preferences (43-47)
        state_vector[43] = profile.social_preferences.get('collaboration_preference', 0.5)
        state_vector[44] = profile.social_preferences.get('competition_preference', 0.5)
        state_vector[45] = profile.social_preferences.get('peer_learning_preference', 0.5)
        state_vector[46] = profile.social_preferences.get('mentoring_preference', 0.5)
        state_vector[47] = profile.social_preferences.get('community_engagement', 0.5)
        
        # Context features (48-67)
        state_vector[48] = context.get('time_of_day', 12) / 24.0  # Normalized hour
        state_vector[49] = context.get('day_of_week', 3) / 7.0   # Normalized day
        state_vector[50] = context.get('session_length', 30) / 120.0  # Normalized minutes
        state_vector[51] = 1.0 if context.get('device_type') == 'mobile' else 0.0
        state_vector[52] = 1.0 if context.get('location_type') == 'home' else 0.0
        state_vector[53] = context.get('ambient_noise_level', 0.5)
        state_vector[54] = context.get('internet_quality', 1.0)
        
        # Seasonal and environmental context (55-62)
        seasons = ['spring', 'summer', 'monsoon', 'autumn', 'winter']
        current_season = context.get('season', 'current')
        for i, season in enumerate(seasons):
            state_vector[55 + i] = 1.0 if current_season == season else 0.0
        
        # Recent performance indicators (63-72)
        if len(profile.engagement_history) >= 2:
            state_vector[63] = profile.engagement_history[-1] - profile.engagement_history[-2]  # Engagement trend
        
        if len(profile.completion_rates) >= 2:
            state_vector[64] = profile.completion_rates[-1] - profile.completion_rates[-2]  # Completion trend
        
        # Calculate derived features (73-87)
        state_vector[73] = np.mean(profile.engagement_history) if profile.engagement_history else 0.5
        state_vector[74] = np.std(profile.engagement_history) if len(profile.engagement_history) > 1 else 0.0
        state_vector[75] = np.mean(profile.completion_rates) if profile.completion_rates else 0.0
        state_vector[76] = len(profile.environmental_interests) / 10.0  # Normalized interest count
        state_vector[77] = sum(profile.skill_levels.values()) / len(profile.skill_levels) if profile.skill_levels else 0.0
        
        # Time-based features (78-87)
        now = datetime.now()
        state_vector[78] = now.hour / 24.0
        state_vector[79] = now.weekday() / 7.0
        state_vector[80] = now.month / 12.0
        
        # Pad remaining features with zeros or computed values
        for i in range(81, self.state_size):
            state_vector[i] = np.random.normal(0, 0.1)  # Small random noise
        
        return state_vector

    def _encode_learning_style(self, learning_style: str) -> float:
        """Encode learning style as numerical value"""
        style_mapping = {
            'visual': 0.25,
            'auditory': 0.5,
            'kinesthetic': 0.75,
            'mixed': 1.0
        }
        return style_mapping.get(learning_style, 1.0)

    def _decode_action(self, action: int, profile: StudentProfile) -> Dict[str, Any]:
        """Decode neural network action to engagement strategy"""
        # Map action to strategy components
        difficulty_adjustment = (action % 8) / 7.0 - 0.5  # -0.5 to 0.5
        content_pace = ((action // 8) % 4) / 3.0  # 0.0 to 1.0 (slow to fast)
        gamification_level = ((action // 32) % 4) / 3.0  # 0.0 to 1.0
        social_interaction = ((action // 128) % 2)  # 0 or 1
        
        base_difficulty = profile.difficulty_preference
        adjusted_difficulty = np.clip(base_difficulty + difficulty_adjustment, 0.0, 1.0)
        
        strategy = {
            'difficulty_level': adjusted_difficulty,
            'content_pace': content_pace,
            'gamification_intensity': gamification_level,
            'social_interaction_enabled': bool(social_interaction),
            'personalization_level': 0.8,  # High personalization
            'adaptive_feedback': True,
            'break_suggestions': content_pace < 0.3,  # Suggest breaks for slow pace
            'motivation_boosters': gamification_level > 0.6,
            'peer_interaction_weight': social_interaction * 0.5
        }
        
        return strategy

    def _predict_engagement(self, profile: StudentProfile, strategy: Dict[str, Any]) -> float:
        """Predict engagement level based on strategy"""
        base_engagement = profile.engagement_history[-1] if profile.engagement_history else 0.5
        
        # Difficulty matching factor
        difficulty_match = 1.0 - abs(strategy['difficulty_level'] - profile.difficulty_preference)
        
        # Learning style alignment
        style_bonus = 0.1 if strategy['personalization_level'] > 0.7 else 0.0
        
        # Gamification effect
        gamification_effect = strategy['gamification_intensity'] * 0.15
        
        # Social interaction effect
        social_effect = strategy['peer_interaction_weight'] * profile.social_preferences.get('collaboration_preference', 0.5) * 0.1
        
        # Calculate predicted engagement
        predicted_engagement = base_engagement + (
            difficulty_match * 0.2 +
            style_bonus +
            gamification_effect +
            social_effect
        )
        
        # Apply attention span factor
        attention_factor = profile.attention_span
        predicted_engagement *= (0.7 + 0.3 * attention_factor)
        
        return np.clip(predicted_engagement, 0.0, 1.0)

    def _calculate_flow_probability(self, profile: StudentProfile, strategy: Dict[str, Any]) -> float:
        """Calculate probability of achieving flow state"""
        # Flow state factors
        difficulty_balance = 1.0 - abs(strategy['difficulty_level'] - 0.7)  # Optimal difficulty ~0.7
        skill_challenge_balance = self._calculate_skill_challenge_balance(profile, strategy)
        attention_factor = profile.attention_span
        
        flow_probability = (
            difficulty_balance * 0.4 +
            skill_challenge_balance * 0.4 +
            attention_factor * 0.2
        )
        
        return np.clip(flow_probability, 0.0, 1.0)

    def _calculate_skill_challenge_balance(self, profile: StudentProfile, strategy: Dict[str, Any]) -> float:
        """Calculate balance between student skills and challenge level"""
        if not profile.skill_levels:
            return 0.5
        
        avg_skill = sum(profile.skill_levels.values()) / len(profile.skill_levels)
        challenge_level = strategy['difficulty_level']
        
        # Optimal challenge is slightly above current skill level
        optimal_challenge = avg_skill + 0.1
        balance = 1.0 - abs(challenge_level - optimal_challenge)
        
        return np.clip(balance, 0.0, 1.0)

    async def _update_student_profile(self, student_id: str, profile: StudentProfile, 
                                    strategy: Dict[str, Any], predicted_engagement: float):
        """Update student profile with new data"""
        # Update engagement history
        profile.engagement_history.append(predicted_engagement)
        if len(profile.engagement_history) > 50:  # Keep last 50 entries
            profile.engagement_history = profile.engagement_history[-50:]
        
        # Update interaction patterns
        profile.interaction_patterns['last_strategy'] = strategy
        profile.interaction_patterns['last_update'] = datetime.now().isoformat()
        
        # Adapt preferences based on success
        if predicted_engagement > self.engagement_thresholds['high']:
            # Successful strategy - reinforce preferences
            profile.difficulty_preference = 0.9 * profile.difficulty_preference + 0.1 * strategy['difficulty_level']
            self.performance_metrics['successful_engagements'] += 1
        
        # Update performance metrics
        if len(profile.engagement_history) >= 2:
            improvement = profile.engagement_history[-1] - profile.engagement_history[-2]
            self.performance_metrics['average_engagement_improvement'] = (
                0.9 * self.performance_metrics['average_engagement_improvement'] + 0.1 * improvement
            )

    async def update_policy(self, state: np.ndarray, action: int, reward: float, next_state: np.ndarray):
        """Update the agent's policy using DQN learning"""
        try:
            # Store experience
            self.memory.push(state, action, reward, next_state, False)
            
            # Train if enough experiences
            if len(self.memory) >= self.config['batch_size']:
                await self._train_dqn()
            
            # Update target network periodically
            if self.performance_metrics['total_interactions'] % self.config['target_update_freq'] == 0:
                self.target_network.load_state_dict(self.q_network.state_dict())
            
        except Exception as e:
            logger.error(f"Policy update failed: {e}")

    async def _train_dqn(self):
        """Train the DQN network"""
        batch = self.memory.sample(self.config['batch_size'])
        states = torch.FloatTensor([e.state for e in batch]).to(self.device)
        actions = torch.LongTensor([e.action for e in batch]).to(self.device)
        rewards = torch.FloatTensor([e.reward for e in batch]).to(self.device)
        next_states = torch.FloatTensor([e.next_state for e in batch]).to(self.device)
        dones = torch.BoolTensor([e.done for e in batch]).to(self.device)
        
        current_q_values = self.q_network(states).gather(1, actions.unsqueeze(1))
        next_q_values = self.target_network(next_states).max(1)[0].detach()
        target_q_values = rewards + (self.config['gamma'] * next_q_values * ~dones)
        
        loss = F.mse_loss(current_q_values.squeeze(), target_q_values)
        
        self.optimizer.zero_grad()
        loss.backward()
        self.optimizer.step()

    def get_metrics(self) -> Dict[str, Any]:
        """Get agent performance metrics"""
        return {
            'agent_type': 'student_engagement',
            'total_students': len(self.student_profiles),
            'performance_metrics': self.performance_metrics,
            'model_info': {
                'state_size': self.state_size,
                'action_size': self.action_size,
                'memory_size': len(self.memory),
                'device': str(self.device)
            }
        }

    async def get_student_insights(self, student_id: str) -> Dict[str, Any]:
        """Get detailed insights for a specific student"""
        if student_id not in self.student_profiles:
            return {"error": "Student not found"}
        
        profile = self.student_profiles[student_id]
        
        return {
            'student_id': student_id,
            'learning_style': profile.learning_style,
            'current_engagement': profile.engagement_history[-1] if profile.engagement_history else 0.5,
            'engagement_trend': self._calculate_engagement_trend(profile),
            'skill_levels': profile.skill_levels,
            'environmental_interests': profile.environmental_interests,
            'optimal_difficulty': profile.difficulty_preference,
            'attention_span': profile.attention_span,
            'social_preferences': profile.social_preferences,
            'recommendations': self._generate_recommendations(profile)
        }

    def _calculate_engagement_trend(self, profile: StudentProfile) -> str:
        """Calculate engagement trend for a student"""
        if len(profile.engagement_history) < 3:
            return "insufficient_data"
        
        recent = profile.engagement_history[-3:]
        if recent[-1] > recent[0] + 0.1:
            return "improving"
        elif recent[-1] < recent[0] - 0.1:
            return "declining"
        else:
            return "stable"

    def _generate_recommendations(self, profile: StudentProfile) -> List[str]:
        """Generate personalized recommendations for a student"""
        recommendations = []
        
        current_engagement = profile.engagement_history[-1] if profile.engagement_history else 0.5
        
        if current_engagement < self.engagement_thresholds['low']:
            recommendations.append("Consider easier content or more gamification")
            recommendations.append("Suggest taking a break or changing environment")
        
        if profile.attention_span < 0.5:
            recommendations.append("Use shorter content modules")
            recommendations.append("Increase interactive elements")
        
        if len(profile.environmental_interests) < 3:
            recommendations.append("Explore new environmental topics")
            recommendations.append("Take interest assessment quiz")
        
        return recommendations