import numpy as np
import torch
import torch.nn as nn
from typing import Dict, List, Any, Optional, Tuple
import asyncio
import json
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum
import random
import math
from scipy.stats import norm
from sklearn.metrics import accuracy_score, precision_recall_fscore_support

from ..models.dqn import DQN, ReplayBuffer
from ..services.nlp_service import NLPService
from ..utils.logger import setup_logger, assessment_logger

logger = setup_logger(__name__)

class AssessmentType(Enum):
    """Types of assessments"""
    MULTIPLE_CHOICE = "multiple_choice"
    SHORT_ANSWER = "short_answer"
    ESSAY = "essay"
    PRACTICAL = "practical"
    PROJECT = "project"
    PEER_REVIEW = "peer_review"
    SIMULATION = "simulation"
    ADAPTIVE_QUIZ = "adaptive_quiz"

class DifficultyLevel(Enum):
    """Assessment difficulty levels"""
    VERY_EASY = 1
    EASY = 2
    MEDIUM = 3
    HARD = 4
    VERY_HARD = 5

@dataclass
class AssessmentItem:
    """Individual assessment item structure"""
    item_id: str
    question: str
    question_type: AssessmentType
    difficulty: float  # IRT difficulty parameter (-3 to 3)
    discrimination: float  # IRT discrimination parameter (0 to 4)
    guessing: float  # IRT guessing parameter (0 to 1)
    options: Optional[List[str]] = None
    correct_answer: Optional[str] = None
    rubric: Optional[Dict[str, Any]] = None
    environmental_topic: Optional[str] = None
    cognitive_level: Optional[str] = None  # remember, understand, apply, analyze, evaluate, create
    estimated_time: Optional[int] = None  # in seconds


@dataclass
class StudentResponse:
    """Student response to assessment item"""
    student_id: str
    item_id: str
    response: str
    is_correct: bool
    response_time: float  # in seconds
    confidence: Optional[float] = None
    timestamp: datetime = None

@dataclass
class AssessmentSession:
    """Assessment session data"""
    session_id: str
    student_id: str
    assessment_type: AssessmentType
    items_administered: List[str]
    responses: List[StudentResponse]
    current_ability_estimate: float
    ability_standard_error: float
    start_time: datetime
    end_time: Optional[datetime] = None
    adaptive_parameters: Dict[str, Any] = None

class BayesianKnowledgeTracing:
    """
    Bayesian Knowledge Tracing for skill assessment
    
    Tracks student knowledge state over time using probabilistic models
    """
    
    def __init__(self):
        # BKT parameters
        self.prior_knowledge = 0.1  # P(L0) - initial knowledge probability
        self.learning_rate = 0.3    # P(T) - probability of learning
        self.slip_probability = 0.1  # P(S) - probability of slip (know but get wrong)
        self.guess_probability = 0.2 # P(G) - probability of guess (don't know but get right)
        
        # Student knowledge states
        self.knowledge_states = {}  # student_id -> skill -> probability
    
    def update_knowledge_state(self, student_id: str, skill: str, 
                             is_correct: bool, response_time: float) -> float:
        """Update student's knowledge state for a skill"""
        
        # Initialize if new student/skill
        if student_id not in self.knowledge_states:
            self.knowledge_states[student_id] = {}
        
        if skill not in self.knowledge_states[student_id]:
            self.knowledge_states[student_id][skill] = self.prior_knowledge
        
        current_prob = self.knowledge_states[student_id][skill]
        
        # Calculate probability of correctness given knowledge state
        if is_correct:
            # P(correct | learned) = 1 - slip, P(correct | not learned) = guess
            prob_correct_learned = 1 - self.slip_probability
            prob_correct_not_learned = self.guess_probability
            
            # Update using Bayes' theorem
            numerator = current_prob * prob_correct_learned
            denominator = (current_prob * prob_correct_learned + 
                          (1 - current_prob) * prob_correct_not_learned)
            
            updated_prob = numerator / denominator if denominator > 0 else current_prob
        else:
            # P(incorrect | learned) = slip, P(incorrect | not learned) = 1 - guess
            prob_incorrect_learned = self.slip_probability
            prob_incorrect_not_learned = 1 - self.guess_probability
            
            numerator = current_prob * prob_incorrect_learned
            denominator = (current_prob * prob_incorrect_learned + 
                          (1 - current_prob) * prob_incorrect_not_learned)
            
            updated_prob = numerator / denominator if denominator > 0 else current_prob
        
        # Apply learning opportunity
        final_prob = updated_prob + (1 - updated_prob) * self.learning_rate
        
        # Adjust based on response time (faster responses indicate higher confidence)
        time_factor = self._calculate_time_factor(response_time)
        final_prob = final_prob * time_factor
        
        # Ensure probability bounds
        final_prob = max(0.01, min(0.99, final_prob))
        
        self.knowledge_states[student_id][skill] = final_prob
        
        return final_prob
    
    def _calculate_time_factor(self, response_time: float) -> float:
        """Calculate time-based confidence factor"""
        # Optimal response time is around 30 seconds for environmental questions
        optimal_time = 30.0
        
        if response_time < 5:  # Too fast, might be guessing
            return 0.8
        elif response_time < optimal_time:  # Good response time
            return 1.0 + (optimal_time - response_time) / optimal_time * 0.1
        elif response_time < 120:  # Reasonable time
            return 1.0
        else:  # Too slow, might indicate uncertainty
            return 0.9
    
    def get_knowledge_state(self, student_id: str, skill: str) -> float:
        """Get current knowledge probability for a skill"""
        if student_id in self.knowledge_states and skill in self.knowledge_states[student_id]:
            return self.knowledge_states[student_id][skill]
        return self.prior_knowledge


class ItemResponseTheory:
    """
    Item Response Theory for adaptive testing
    
    Uses 3-parameter logistic model for item difficulty and student ability estimation
    """
    
    def __init__(self):
        self.student_abilities = {}  # student_id -> ability estimate (theta)
        self.ability_standard_errors = {}  # student_id -> standard error
    
    def calculate_probability(self, ability: float, difficulty: float, 
                            discrimination: float, guessing: float) -> float:
        """Calculate probability of correct response using 3PL model"""
        
        # 3-parameter logistic model: P(θ) = c + (1-c) / (1 + exp(-a(θ-b)))
        # where θ = ability, a = discrimination, b = difficulty, c = guessing
        
        try:
            exponent = -discrimination * (ability - difficulty)
            if exponent > 700:  # Prevent overflow
                probability = guessing
            elif exponent < -700:
                probability = guessing + (1 - guessing)
            else:
                probability = guessing + (1 - guessing) / (1 + math.exp(exponent))
            
            return max(0.001, min(0.999, probability))
        except (OverflowError, ValueError):
            return 0.5  # Default probability
    
    def estimate_ability(self, student_id: str, responses: List[StudentResponse], 
                        items: List[AssessmentItem]) -> Tuple[float, float]:
        """Estimate student ability using Maximum Likelihood Estimation"""
        
        if not responses or not items:
            return 0.0, 1.0
        
        # Create item lookup
        item_dict = {item.item_id: item for item in items}
        
        # Filter responses that have corresponding items
        valid_responses = [r for r in responses if r.item_id in item_dict]
        
        if not valid_responses:
            return 0.0, 1.0
        
        # Initial ability estimate
        theta = self.student_abilities.get(student_id, 0.0)
        
        # Newton-Raphson method for MLE
        for iteration in range(20):  # Maximum 20 iterations
            first_derivative = 0.0
            second_derivative = 0.0
            
            for response in valid_responses:
                item = item_dict[response.item_id]
                
                # Calculate probability
                prob = self.calculate_probability(
                    theta, item.difficulty, item.discrimination, item.guessing
                )
                
                # Calculate derivatives
                q = 1 - prob
                p_star = (prob - item.guessing) / (1 - item.guessing)
                q_star = 1 - p_star
                
                # First derivative (score function)
                if response.is_correct:
                    first_derivative += item.discrimination * q_star
                else:
                    first_derivative -= item.discrimination * p_star
                
                # Second derivative (information function)
                second_derivative += (item.discrimination ** 2) * p_star * q_star / (prob * q)
            
            # Newton-Raphson update
            if abs(second_derivative) > 1e-10:
                theta_new = theta + first_derivative / second_derivative
                
                # Bound theta to reasonable range
                theta_new = max(-4.0, min(4.0, theta_new))
                
                # Check convergence
                if abs(theta_new - theta) < 0.001:
                    break
                
                theta = theta_new
            else:
                break
        
        # Calculate standard error
        information = max(second_derivative, 0.1)  # Prevent division by zero
        standard_error = 1.0 / math.sqrt(information)
        
        # Update stored values
        self.student_abilities[student_id] = theta
        self.ability_standard_errors[student_id] = standard_error
        
        return theta, standard_error
    
    def select_next_item(self, student_id: str, available_items: List[AssessmentItem], 
                        administered_items: List[str]) -> Optional[AssessmentItem]:
        """Select next item using Maximum Information criterion"""
        
        current_ability = self.student_abilities.get(student_id, 0.0)
        
        # Filter out already administered items
        candidate_items = [item for item in available_items 
                          if item.item_id not in administered_items]
        
        if not candidate_items:
            return None
        
        best_item = None
        max_information = 0.0
        
        for item in candidate_items:
            # Calculate Fisher Information at current ability level
            prob = self.calculate_probability(
                current_ability, item.difficulty, item.discrimination, item.guessing
            )
            
            q = 1 - prob
            p_star = (prob - item.guessing) / (1 - item.guessing)
            q_star = 1 - p_star
            
            # Fisher Information
            information = (item.discrimination ** 2) * p_star * q_star / (prob * q)
            
            if information > max_information:
                max_information = information
                best_item = item
        
        return best_item


class AssessmentAgent:
    """
    Assessment Agent - Core MARL Agent #3
    
    Responsibilities:
    - Create adaptive assessments using Item Response Theory
    - Provide real-time feedback and skill evaluation
    - Track learning progress with Bayesian Knowledge Tracing
    - Generate personalized assessment items
    - Evaluate multi-modal responses (text, voice, image, action)
    - Maintain mastery-based progression
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or self._get_default_config()
        
        # Initialize assessment engines
        self.bkt = BayesianKnowledgeTracing()
        self.irt = ItemResponseTheory()
        self.nlp_service = NLPService()
        
        # Neural network components for response evaluation
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self._initialize_models()
        
        # Assessment item bank
        self.item_bank = {}
        self.environmental_skills = self._define_environmental_skills()
        
        # Active assessment sessions
        self.active_sessions = {}
        
        # Performance metrics
        self.performance_metrics = {
            'total_assessments_created': 0,
            'total_responses_evaluated': 0,
            'average_assessment_accuracy': 0.0,
            'adaptive_efficiency': 0.0,
            'skill_tracking_accuracy': 0.0
        }
        
        logger.info("Assessment Agent initialized")

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration"""
        return {
            'max_assessment_items': 20,
            'min_assessment_items': 5,
            'target_standard_error': 0.3,
            'mastery_threshold': 0.8,
            'adaptive_termination_criteria': {
                'max_items': 15,
                'min_items': 5,
                'target_se': 0.3,
                'confidence_level': 0.95
            },
            'cognitive_levels': [
                'remember', 'understand', 'apply', 
                'analyze', 'evaluate', 'create'
            ],
            'environmental_domains': [
                'climate_science', 'biodiversity', 'renewable_energy',
                'waste_management', 'water_conservation', 'sustainable_agriculture'
            ]
        }

    def _initialize_models(self):
        """Initialize neural network models for response evaluation"""
        try:
            # Text response evaluation model
            self.text_evaluator = nn.Sequential(
                nn.Linear(768, 256),  # BERT embedding size
                nn.ReLU(),
                nn.Dropout(0.3),
                nn.Linear(256, 128),
                nn.ReLU(),
                nn.Dropout(0.3),
                nn.Linear(128, 1),
                nn.Sigmoid()
            ).to(self.device)
            
            # Multi-modal response fusion model
            self.multimodal_evaluator = nn.Sequential(
                nn.Linear(1024, 512),  # Combined features
                nn.ReLU(),
                nn.Dropout(0.3),
                nn.Linear(512, 256),
                nn.ReLU(),
                nn.Dropout(0.3),
                nn.Linear(256, 1),
                nn.Sigmoid()
            ).to(self.device)
            
            logger.info("✅ Assessment models initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize assessment models: {e}")
            raise

    def _define_environmental_skills(self) -> Dict[str, Dict[str, Any]]:
        """Define environmental skills taxonomy"""
        return {
            'climate_science': {
                'subskills': [
                    'greenhouse_effect_understanding',
                    'carbon_cycle_knowledge',
                    'climate_change_impacts',
                    'mitigation_strategies',
                    'adaptation_planning'
                ],
                'prerequisites': [],
                'difficulty_range': (1, 5)
            },
            'biodiversity': {
                'subskills': [
                    'ecosystem_components',
                    'species_interactions',
                    'habitat_requirements',
                    'conservation_strategies',
                    'human_impact_assessment'
                ],
                'prerequisites': [],
                'difficulty_range': (1, 4)
            },
            'renewable_energy': {
                'subskills': [
                    'energy_types_identification',
                    'efficiency_calculations',
                    'technology_comparison',
                    'implementation_planning',
                    'economic_analysis'
                ],
                'prerequisites': ['basic_physics', 'mathematics'],
                'difficulty_range': (2, 5)
            },
            'water_conservation': {
                'subskills': [
                    'water_cycle_understanding',
                    'conservation_techniques',
                    'quality_assessment',
                    'management_strategies',
                    'policy_analysis'
                ],
                'prerequisites': [],
                'difficulty_range': (1, 4)
            }
        }

    async def create_assessment(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create adaptive assessment based on request
        
        Args:
            request: Assessment creation request with student and content info
            
        Returns:
            Created assessment with adaptive parameters
        """
        try:
            student_id = request['student_id']
            content_id = request.get('content_id')
            learning_objectives = request.get('learning_objectives', [])
            difficulty_level = request.get('difficulty_level', 0.5)
            assessment_type = AssessmentType(request.get('assessment_type', 'adaptive_quiz'))
            
            assessment_logger.log_agent_action(
                agent_type="assessment",
                action="create_assessment",
                student_id=student_id,
                content_id=content_id
            )
            
            # Analyze learning objectives to determine skills
            target_skills = await self._extract_skills_from_objectives(learning_objectives)
            
            # Get student's current ability estimates
            student_abilities = self._get_student_abilities(student_id, target_skills)
            
            # Generate assessment items
            assessment_items = await self._generate_assessment_items(
                target_skills, difficulty_level, assessment_type, student_abilities
            )
            
            # Create assessment session
            session_id = f"assessment_{student_id}_{datetime.now().timestamp()}"
            
            session = AssessmentSession(
                session_id=session_id,
                student_id=student_id,
                assessment_type=assessment_type,
                items_administered=[],
                responses=[],
                current_ability_estimate=np.mean(list(student_abilities.values())),
                ability_standard_error=1.0,
                start_time=datetime.now(),
                adaptive_parameters={
                    'target_skills': target_skills,
                    'difficulty_level': difficulty_level,
                    'termination_criteria': self.config['adaptive_termination_criteria']
                }
            )
            
            self.active_sessions[session_id] = session
            
            # Select first item for adaptive assessment
            if assessment_type == AssessmentType.ADAPTIVE_QUIZ:
                first_item = self.irt.select_next_item(
                    student_id, assessment_items, []
                )
                next_items = [first_item] if first_item else []
            else:
                # For non-adaptive assessments, return all items
                next_items = assessment_items[:self.config['max_assessment_items']]
            
            # Update performance metrics
            self.performance_metrics['total_assessments_created'] += 1
            
            assessment_result = {
                'session_id': session_id,
                'assessment_type': assessment_type.value,
                'target_skills': target_skills,
                'total_items_available': len(assessment_items),
                'next_items': [self._serialize_item(item) for item in next_items],
                'adaptive_mode': assessment_type == AssessmentType.ADAPTIVE_QUIZ,
                'estimated_duration': self._estimate_assessment_duration(next_items),
                'instructions': self._generate_assessment_instructions(assessment_type, target_skills)
            }
            
            logger.info(f"Assessment created successfully: {session_id}")
            
            return assessment_result
            
        except Exception as e:
            logger.error(f"Assessment creation failed: {e}")
            raise 

    async def _extract_skills_from_objectives(self, learning_objectives: List[str]) -> List[str]:
        """Extract environmental skills from learning objectives"""
        skills = []
        
        for objective in learning_objectives:
            objective_lower = objective.lower()
            
            # Map objectives to skills using keyword matching
            for skill, skill_info in self.environmental_skills.items():
                skill_keywords = skill.replace('_', ' ').split()
                if any(keyword in objective_lower for keyword in skill_keywords):
                    if skill not in skills:
                        skills.append(skill)
                
                # Check subskills
                for subskill in skill_info['subskills']:
                    subskill_keywords = subskill.replace('_', ' ').split()
                    if any(keyword in objective_lower for keyword in subskill_keywords):
                        if skill not in skills:
                            skills.append(skill)
        
        # Default to basic environmental skills if none detected
        if not skills:
            skills = ['climate_science', 'biodiversity']
        
        return skills[:3]  # Limit to 3 main skills per assessment

    def _get_student_abilities(self, student_id: str, skills: List[str]) -> Dict[str, float]:
        """Get student's current ability estimates for target skills"""
        abilities = {}
        
        for skill in skills:
            # Get from BKT knowledge state
            knowledge_prob = self.bkt.get_knowledge_state(student_id, skill)
            
            # Convert probability to ability scale (-3 to 3)
            if knowledge_prob <= 0.01:
                ability = -3.0
            elif knowledge_prob >= 0.99:
                ability = 3.0
            else:
                # Logit transformation
                ability = math.log(knowledge_prob / (1 - knowledge_prob))
                ability = max(-3.0, min(3.0, ability))
            
            abilities[skill] = ability
        
        return abilities

    async def _generate_assessment_items(self, skills: List[str], difficulty_level: float,
                                       assessment_type: AssessmentType, 
                                       student_abilities: Dict[str, float]) -> List[AssessmentItem]:
        """Generate assessment items for target skills"""
        items = []
        
        for skill in skills:
            skill_items = await self._generate_skill_items(
                skill, difficulty_level, assessment_type, student_abilities.get(skill, 0.0)
            )
            items.extend(skill_items)
        
        # Shuffle items to avoid skill clustering
        random.shuffle(items)
        
        return items

    async def _generate_skill_items(self, skill: str, difficulty_level: float,
                                  assessment_type: AssessmentType, 
                                  student_ability: float) -> List[AssessmentItem]:
        """Generate items for a specific skill"""
        items = []
        skill_info = self.environmental_skills.get(skill, {})
        
        # Generate items for each cognitive level
        cognitive_levels = ['remember', 'understand', 'apply', 'analyze']
        
        for i, cognitive_level in enumerate(cognitive_levels):
            # Adjust difficulty based on cognitive level
            base_difficulty = (difficulty_level - 0.5) * 4  # Scale to -2 to 2
            cognitive_adjustment = (i - 1) * 0.5  # Increase difficulty with cognitive level
            item_difficulty = base_difficulty + cognitive_adjustment
            
            # Generate item based on skill and cognitive level
            item = await self._create_environmental_item(
                skill, cognitive_level, item_difficulty, assessment_type
            )
            
            if item:
                items.append(item)
        
        return items

    async def _create_environmental_item(self, skill: str, cognitive_level: str,
                                       difficulty: float, assessment_type: AssessmentType) -> Optional[AssessmentItem]:
        """Create a specific environmental assessment item"""
        
        item_templates = {
            'climate_science': {
                'remember': {
                    'question': "What is the primary cause of the greenhouse effect?",
                    'options': [
                        "Solar radiation absorption by greenhouse gases",
                        "Reflection of sunlight by clouds",
                        "Ocean current circulation",
                        "Volcanic emissions"
                    ],
                    'correct': 0
                },
                'understand': {
                    'question': "Explain how deforestation contributes to climate change in India.",
                    'type': 'short_answer',
                    'rubric': {
                        'carbon_storage': 'Mentions trees storing carbon',
                        'carbon_release': 'Explains CO2 release when trees are cut',
                        'local_impact': 'Discusses impact on local climate'
                    }
                },
                'apply': {
                    'question': "Calculate the carbon footprint reduction if a school in Punjab switches from coal to solar energy for 50% of its electricity needs.",
                    'type': 'calculation',
                    'data': {
                        'coal_emission_factor': '0.82 kg CO2/kWh',
                        'solar_emission_factor': '0.05 kg CO2/kWh',
                        'monthly_consumption': '1000 kWh'
                    }
                }
            },
            'biodiversity': {
                'remember': {
                    'question': "Which of these is an endemic species of the Western Ghats?",
                    'options': [
                        "Lion-tailed Macaque",
                        "Bengal Tiger",
                        "Indian Elephant",
                        "Asiatic Lion"
                    ],
                    'correct': 0
                },
                'understand': {
                    'question': "Describe the relationship between habitat fragmentation and species extinction.",
                    'type': 'short_answer',
                    'rubric': {
                        'habitat_definition': 'Defines habitat fragmentation',
                        'species_impact': 'Explains impact on species survival',
                        'extinction_link': 'Connects to extinction risk'
                    }
                }
            }
        }
        
        # Get template for skill and cognitive level
        skill_templates = item_templates.get(skill, {})
        template = skill_templates.get(cognitive_level)
        
        if not template:
            return None
        
        # Create item ID
        item_id = f"{skill}_{cognitive_level}_{abs(hash(template['question'])) % 10000}"
        
        # Determine assessment type
        if 'options' in template:
            question_type = AssessmentType.MULTIPLE_CHOICE
            options = template['options']
            correct_answer = str(template['correct'])
        elif template.get('type') == 'short_answer':
            question_type = AssessmentType.SHORT_ANSWER
            options = None
            correct_answer = None
        else:
            question_type = assessment_type
            options = template.get('options')
            correct_answer = template.get('correct_answer')
        
        # Calculate IRT parameters
        discrimination = 1.0 + random.uniform(-0.3, 0.3)  # Typical range 0.7-1.3
        guessing = 0.2 if question_type == AssessmentType.MULTIPLE_CHOICE else 0.0
        
        item = AssessmentItem(
            item_id=item_id,
            question=template['question'],
            question_type=question_type,
            difficulty=difficulty,
            discrimination=discrimination,
            guessing=guessing,
            options=options,
            correct_answer=correct_answer,
            rubric=template.get('rubric'),
            environmental_topic=skill,
            cognitive_level=cognitive_level,
            estimated_time=self._estimate_item_time(question_type, cognitive_level)
        )
        
        return item

    def _estimate_item_time(self, question_type: AssessmentType, cognitive_level: str) -> int:
        """Estimate time needed for an item in seconds"""
        base_times = {
            AssessmentType.MULTIPLE_CHOICE: 30,
            AssessmentType.SHORT_ANSWER: 120,
            AssessmentType.ESSAY: 600,
            AssessmentType.PRACTICAL: 300
        }
        
        cognitive_multipliers = {
            'remember': 0.8,
            'understand': 1.0,
            'apply': 1.3,
            'analyze': 1.5,
            'evaluate': 1.8,
            'create': 2.0
        }
        
        base_time = base_times.get(question_type, 60)
        multiplier = cognitive_multipliers.get(cognitive_level, 1.0)
        
        return int(base_time * multiplier)

    async def process_response(self, session_id: str, response_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process student response and provide feedback
        
        Args:
            session_id: Assessment session ID
            response_data: Student response data
            
        Returns:
            Feedback and next item (if adaptive)
        """
        try:
            if session_id not in self.active_sessions:
                raise ValueError(f"Assessment session {session_id} not found")
            
            session = self.active_sessions[session_id]
            
            # Create student response object
            student_response = StudentResponse(
                student_id=session.student_id,
                item_id=response_data['item_id'],
                response=response_data['response'],
                is_correct=False,  # Will be determined by evaluation
                response_time=response_data.get('response_time', 30.0),
                confidence=response_data.get('confidence'),
                timestamp=datetime.now()
            )
            
            # Evaluate response
            evaluation_result = await self._evaluate_response(
                student_response, response_data.get('item_data')
            )
            
            student_response.is_correct = evaluation_result['is_correct']
            
            # Add response to session
            session.responses.append(student_response)
            session.items_administered.append(student_response.item_id)
            
            # Update knowledge state using BKT
            item_skill = evaluation_result.get('skill', 'general')
            updated_knowledge = self.bkt.update_knowledge_state(
                session.student_id,
                item_skill,
                student_response.is_correct,
                student_response.response_time
            )
            
            # Update ability estimate using IRT
            if len(session.responses) >= 2:  # Need multiple responses for IRT
                ability, se = self.irt.estimate_ability(
                    session.student_id,
                    session.responses,
                    []  # Would need item bank here
                )
                session.current_ability_estimate = ability
                session.ability_standard_error = se
            
            # Generate feedback
            feedback = await self._generate_feedback(
                student_response, evaluation_result, updated_knowledge
            )
            
            # Determine if assessment should continue (for adaptive assessments)
            should_continue, next_item = await self._should_continue_assessment(session)
            
            # Update performance metrics
            self.performance_metrics['total_responses_evaluated'] += 1
            
            result = {
                'session_id': session_id,
                'is_correct': student_response.is_correct,
                'feedback': feedback,
                'knowledge_state': updated_knowledge,
                'ability_estimate': session.current_ability_estimate,
                'ability_standard_error': session.ability_standard_error,
                'continue_assessment': should_continue,
                'next_item': self._serialize_item(next_item) if next_item else None,
                'progress': {
                    'items_completed': len(session.responses),
                    'estimated_remaining': self._estimate_remaining_items(session)
                }
            }
            
            # End session if assessment is complete
            if not should_continue:
                session.end_time = datetime.now()
                result['final_results'] = await self._generate_final_results(session)
            
            assessment_logger.log_agent_action(
                agent_type="assessment",
                action="process_response",
                student_id=session.student_id,
                success=True,
                is_correct=student_response.is_correct,
                response_time=student_response.response_time
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Response processing failed: {e}")
            raise

    async def _evaluate_response(self, response: StudentResponse, 
                               item_data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Evaluate student response using appropriate method"""
        
        if not item_data:
            # Simple correctness check for multiple choice
            return {
                'is_correct': response.response.lower() in ['a', 'b', 'c', 'd'],
                'confidence': 0.5,
                'skill': 'general'
            }
        
        question_type = AssessmentType(item_data.get('question_type', 'multiple_choice'))
        
        if question_type == AssessmentType.MULTIPLE_CHOICE:
            return await self._evaluate_multiple_choice(response, item_data)
        elif question_type == AssessmentType.SHORT_ANSWER:
            return await self._evaluate_short_answer(response, item_data)
        elif question_type == AssessmentType.ESSAY:
            return await self._evaluate_essay(response, item_data)
        else:
            return await self._evaluate_generic(response, item_data)

    async def _evaluate_multiple_choice(self, response: StudentResponse, 
                                      item_data: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate multiple choice response"""
        correct_answer = item_data.get('correct_answer', '0')
        is_correct = response.response.strip() == str(correct_answer)
        
        return {
            'is_correct': is_correct,
            'confidence': 1.0,  # High confidence for MC
            'skill': item_data.get('environmental_topic', 'general'),
            'explanation': item_data.get('explanation', '')
        }

    async def _evaluate_short_answer(self, response: StudentResponse, 
                                   item_data: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate short answer response using NLP"""
        
        # Use NLP service to analyze response
        analysis = await self.nlp_service.analyze_text(response.response)
        
        # Get rubric if available
        rubric = item_data.get('rubric', {})
        
        if rubric:
            # Rubric-based evaluation
            score = await self._evaluate_with_rubric(response.response, rubric)
            is_correct = score >= 0.7  # 70% threshold
            confidence = score
        else:
            # Keyword-based evaluation
            keywords = item_data.get('keywords', [])
            keyword_score = self._calculate_keyword_score(response.response, keywords)
            is_correct = keyword_score >= 0.5
            confidence = keyword_score
        
        return {
            'is_correct': is_correct,
            'confidence': confidence,
            'skill': item_data.get('environmental_topic', 'general'),
            'analysis': {
                'complexity': analysis.complexity,
                'key_topics': analysis.key_topics,
                'sentiment': analysis.sentiment
            }
        }

    async def _evaluate_with_rubric(self, response: str, rubric: Dict[str, str]) -> float:
        """Evaluate response against rubric criteria"""
        
        total_score = 0.0
        criteria_count = len(rubric)
        
        response_lower = response.lower()
        
        for criterion, description in rubric.items():
            # Simple keyword matching for rubric criteria
            criterion_keywords = description.lower().split()
            matches = sum(1 for keyword in criterion_keywords if keyword in response_lower)
            criterion_score = min(matches / len(criterion_keywords), 1.0)
            total_score += criterion_score
        
        return total_score / criteria_count if criteria_count > 0 else 0.0

    def _calculate_keyword_score(self, response: str, keywords: List[str]) -> float:
        """Calculate score based on keyword presence"""
        if not keywords:
            return 0.5  # Default score if no keywords
        
        response_lower = response.lower()
        matches = sum(1 for keyword in keywords if keyword.lower() in response_lower)
        
        return matches / len(keywords)

    async def _generate_feedback(self, response: StudentResponse, 
                               evaluation: Dict[str, Any], 
                               knowledge_state: float) -> Dict[str, Any]:
        """Generate personalized feedback for student response"""
        
        feedback = {
            'immediate': '',
            'explanatory': '',
            'encouraging': '',
            'next_steps': []
        }
        
        if evaluation['is_correct']:
            feedback['immediate'] = "Correct! Well done."
            feedback['encouraging'] = "You're showing good understanding of this topic."
            
            if knowledge_state > 0.8:
                feedback['next_steps'].append("You've mastered this skill! Ready for more advanced topics.")
            else:
                feedback['next_steps'].append("Keep practicing to strengthen your understanding.")
        else:
            feedback['immediate'] = "Not quite right. Let's learn from this."
            feedback['encouraging'] = "Learning from mistakes helps us grow!"
            
            # Provide hints based on the type of error
            if response.response_time < 10:
                feedback['explanatory'] = "Take more time to think through the question carefully."
            else:
                feedback['explanatory'] = "Consider reviewing the key concepts for this topic."
            
            feedback['next_steps'].append("Review the related learning materials.")
            feedback['next_steps'].append("Try a similar practice question.")
        
        # Add skill-specific feedback
        skill = evaluation.get('skill', 'general')
        if skill in self.environmental_skills:
            skill_feedback = self._get_skill_specific_feedback(skill, evaluation['is_correct'])
            feedback['explanatory'] += f" {skill_feedback}"
        
        return feedback

    def _get_skill_specific_feedback(self, skill: str, is_correct: bool) -> str:
        """Get skill-specific feedback messages"""
        
        feedback_messages = {
            'climate_science': {
                True: "Great understanding of climate science concepts!",
                False: "Climate science involves complex interactions - review the greenhouse effect and carbon cycle."
            },
            'biodiversity': {
                True: "Excellent grasp of biodiversity concepts!",
                False: "Biodiversity is about the variety of life - consider ecosystem relationships and species interactions."
            },
            'renewable_energy': {
                True: "Strong knowledge of renewable energy systems!",
                False: "Renewable energy involves various technologies - review solar, wind, and other sustainable sources."
            }
        }
        
        return feedback_messages.get(skill, {}).get(is_correct, "Keep learning about environmental topics!")

    async def _should_continue_assessment(self, session: AssessmentSession) -> Tuple[bool, Optional[AssessmentItem]]:
        """Determine if adaptive assessment should continue"""
        
        if session.assessment_type != AssessmentType.ADAPTIVE_QUIZ:
            # Non-adaptive assessments continue until all items are done
            return False, None
        
        criteria = session.adaptive_parameters['termination_criteria']
        
        # Check minimum items
        if len(session.responses) < criteria['min_items']:
            return True, await self._get_next_adaptive_item(session)
        
        # Check maximum items
        if len(session.responses) >= criteria['max_items']:
            return False, None
        
        # Check standard error criterion
        if session.ability_standard_error <= criteria['target_se']:
            return False, None
        
        # Continue assessment
        return True, await self._get_next_adaptive_item(session)

    async def _get_next_adaptive_item(self, session: AssessmentSession) -> Optional[AssessmentItem]:
        """Get next item for adaptive assessment"""
        
        # Generate new items based on current ability estimate
        target_skills = session.adaptive_parameters['target_skills']
        student_abilities = {skill: session.current_ability_estimate for skill in target_skills}
        
        available_items = await self._generate_assessment_items(
            target_skills,
            0.5,  # Default difficulty
            AssessmentType.ADAPTIVE_QUIZ,
            student_abilities
        )
        
        # Select best item using IRT
        next_item = self.irt.select_next_item(
            session.student_id,
            available_items,
            session.items_administered
        )
        
        return next_item

    async def _generate_final_results(self, session: AssessmentSession) -> Dict[str, Any]:
        """Generate final assessment results and recommendations"""
        
        # Calculate overall performance
        correct_responses = sum(1 for r in session.responses if r.is_correct)
        total_responses = len(session.responses)
        accuracy = correct_responses / total_responses if total_responses > 0 else 0.0
        
        # Calculate skill-specific performance
        skill_performance = {}
        target_skills = session.adaptive_parameters['target_skills']
        
        for skill in target_skills:
            skill_knowledge = self.bkt.get_knowledge_state(session.student_id, skill)
            skill_performance[skill] = {
                'knowledge_probability': skill_knowledge,
                'mastery_level': self._determine_mastery_level(skill_knowledge),
                'recommendations': self._get_skill_recommendations(skill, skill_knowledge)
            }
        
        # Calculate time efficiency
        total_time = sum(r.response_time for r in session.responses)
        avg_response_time = total_time / total_responses if total_responses > 0 else 0.0
        
        # Determine next learning steps
        next_steps = self._recommend_next_steps(skill_performance, session.current_ability_estimate)
        
        return {
            'session_summary': {
                'total_items': total_responses,
                'correct_responses': correct_responses,
                'accuracy': accuracy,
                'total_time_minutes': total_time / 60,
                'average_response_time': avg_response_time,
                'ability_estimate': session.current_ability_estimate,
                'ability_standard_error': session.ability_standard_error
            },
            'skill_performance': skill_performance,
            'overall_grade': self._calculate_overall_grade(accuracy, skill_performance),
            'strengths': self._identify_strengths(skill_performance),
            'areas_for_improvement': self._identify_improvement_areas(skill_performance),
            'next_steps': next_steps,
            'estimated_study_time': self._estimate_study_time(skill_performance)
        }

    def _determine_mastery_level(self, knowledge_probability: float) -> str:
        """Determine mastery level from knowledge probability"""
        if knowledge_probability >= 0.9:
            return "Expert"
        elif knowledge_probability >= 0.8:
            return "Advanced"
        elif knowledge_probability >= 0.6:
            return "Proficient"
        elif knowledge_probability >= 0.4:
            return "Developing"
        else:
            return "Beginner"

    def _get_skill_recommendations(self, skill: str, knowledge_probability: float) -> List[str]:
        """Get recommendations for improving a specific skill"""
        recommendations = []
        
        if knowledge_probability < 0.6:
            recommendations.append(f"Review fundamental concepts in {skill.replace('_', ' ')}")
            recommendations.append("Practice with easier questions to build confidence")
            recommendations.append("Watch educational videos on this topic")
        elif knowledge_probability < 0.8:
            recommendations.append(f"Practice more challenging problems in {skill.replace('_', ' ')}")
            recommendations.append("Apply concepts to real-world scenarios")
        else:
            recommendations.append(f"Explore advanced topics in {skill.replace('_', ' ')}")
            recommendations.append("Help teach others to reinforce your understanding")
        
        return recommendations

    def _recommend_next_steps(self, skill_performance: Dict[str, Any], ability_estimate: float) -> List[str]:
        """Recommend next learning steps based on performance"""
        next_steps = []
        
        # Find weakest skills
        weak_skills = [
            skill for skill, perf in skill_performance.items()
            if perf['knowledge_probability'] < 0.6
        ]
        
        # Find strong skills
        strong_skills = [
            skill for skill, perf in skill_performance.items()
            if perf['knowledge_probability'] >= 0.8
        ]
        
        if weak_skills:
            next_steps.append(f"Focus on improving: {', '.join(weak_skills)}")
            next_steps.append("Complete additional practice exercises")
        
        if strong_skills:
            next_steps.append(f"Build on your strengths in: {', '.join(strong_skills)}")
            next_steps.append("Try more advanced challenges")
        
        if ability_estimate > 1.0:
            next_steps.append("You're ready for advanced environmental topics")
        elif ability_estimate < -1.0:
            next_steps.append("Focus on building foundational knowledge")
        
        return next_steps

    def _calculate_overall_grade(self, accuracy: float, skill_performance: Dict[str, Any]) -> str:
        """Calculate overall grade based on performance"""
        
        # Weight accuracy and skill mastery
        avg_knowledge = np.mean([
            perf['knowledge_probability'] for perf in skill_performance.values()
        ]) if skill_performance else 0.0
        
        overall_score = (accuracy * 0.6 + avg_knowledge * 0.4)
        
        if overall_score >= 0.9:
            return "A+"
        elif overall_score >= 0.8:
            return "A"
        elif overall_score >= 0.7:
            return "B"
        elif overall_score >= 0.6:
            return "C"
        else:
            return "D"

    def _identify_strengths(self, skill_performance: Dict[str, Any]) -> List[str]:
        """Identify student's strengths"""
        strengths = []
        
        for skill, perf in skill_performance.items():
            if perf['knowledge_probability'] >= 0.8:
                strengths.append(f"Strong understanding of {skill.replace('_', ' ')}")
        
        if not strengths:
            strengths.append("Shows engagement with environmental topics")
        
        return strengths

    def _identify_improvement_areas(self, skill_performance: Dict[str, Any]) -> List[str]:
        """Identify areas needing improvement"""
        improvements = []
        
        for skill, perf in skill_performance.items():
            if perf['knowledge_probability'] < 0.6:
                improvements.append(f"Needs more practice with {skill.replace('_', ' ')}")
        
        return improvements

    def _estimate_study_time(self, skill_performance: Dict[str, Any]) -> Dict[str, int]:
        """Estimate recommended study time for each skill"""
        study_times = {}
        
        for skill, perf in skill_performance.items():
            knowledge_prob = perf['knowledge_probability']
            
            if knowledge_prob < 0.4:
                study_times[skill] = 120  # 2 hours
            elif knowledge_prob < 0.6:
                study_times[skill] = 60   # 1 hour
            elif knowledge_prob < 0.8:
                study_times[skill] = 30   # 30 minutes
            else:
                study_times[skill] = 15   # 15 minutes review
        
        return study_times

    def _serialize_item(self, item: Optional[AssessmentItem]) -> Optional[Dict[str, Any]]:
        """Serialize assessment item for API response"""
        if not item:
            return None
        
        return {
            'item_id': item.item_id,
            'question': item.question,
            'question_type': item.question_type.value,
            'options': item.options,
            'estimated_time': item.estimated_time,
            'environmental_topic': item.environmental_topic,
            'cognitive_level': item.cognitive_level
        }

    def _estimate_assessment_duration(self, items: List[AssessmentItem]) -> int:
        """Estimate total assessment duration in minutes"""
        total_seconds = sum(item.estimated_time or 60 for item in items)
        return max(5, total_seconds // 60)  # Minimum 5 minutes

    def _estimate_remaining_items(self, session: AssessmentSession) -> int:
        """Estimate remaining items in adaptive assessment"""
        if session.assessment_type != AssessmentType.ADAPTIVE_QUIZ:
            return 0
        
        criteria = session.adaptive_parameters['termination_criteria']
        completed = len(session.responses)
        
        # Estimate based on current standard error
        if session.ability_standard_error > criteria['target_se']:
            # Rough estimate: need about 2-3 more items per 0.1 SE reduction
            se_reduction_needed = session.ability_standard_error - criteria['target_se']
            estimated_items = int(se_reduction_needed * 25)  # Rough conversion
            return min(estimated_items, criteria['max_items'] - completed)
        
        return 0

    def _generate_assessment_instructions(self, assessment_type: AssessmentType, 
                                        skills: List[str]) -> str:
        """Generate instructions for the assessment"""
        
        skill_names = [skill.replace('_', ' ').title() for skill in skills]
        
        if assessment_type == AssessmentType.ADAPTIVE_QUIZ:
            return f"""
            This is an adaptive assessment focusing on {', '.join(skill_names)}.
            
            Instructions:
            • Answer each question to the best of your ability
            • The difficulty will adjust based on your responses
            • Take your time to think through each question
            • The assessment will end when we have enough information about your knowledge level
            
            Good luck!
            """
        else:
            return f"""
            This assessment covers {', '.join(skill_names)}.
            
            Instructions:
            • Read each question carefully
            • Provide complete answers for short-answer questions
            • You can review and change your answers before submitting
            • Manage your time effectively across all questions
            
            Good luck!
            """

    def get_metrics(self) -> Dict[str, Any]:
        """Get agent performance metrics"""
        return {
            'agent_type': 'assessment',
            'performance_metrics': self.performance_metrics,
            'active_sessions': len(self.active_sessions),
            'environmental_skills': len(self.environmental_skills),
            'model_info': {
                'device': str(self.device),
                'bkt_students': len(self.bkt.knowledge_states),
                'irt_students': len(self.irt.student_abilities)
            }
        }

    async def get_student_progress(self, student_id: str) -> Dict[str, Any]:
        """Get detailed progress information for a student"""
        
        # Get knowledge states from BKT
        knowledge_states = {}
        if student_id in self.bkt.knowledge_states:
            knowledge_states = self.bkt.knowledge_states[student_id].copy()
        
        # Get ability estimates from IRT
        ability_estimate = self.irt.student_abilities.get(student_id, 0.0)
        ability_se = self.irt.ability_standard_errors.get(student_id, 1.0)
        
        # Calculate overall progress
        avg_knowledge = np.mean(list(knowledge_states.values())) if knowledge_states else 0.1
        
        return {
            'student_id': student_id,
            'overall_progress': avg_knowledge,
            'ability_estimate': ability_estimate,
            'ability_standard_error': ability_se,
            'skill_knowledge': knowledge_states,
            'mastery_levels': {
                skill: self._determine_mastery_level(prob)
                for skill, prob in knowledge_states.items()
            },
            'recommendations': self._get_overall_recommendations(knowledge_states, ability_estimate)
        }

    def _get_overall_recommendations(self, knowledge_states: Dict[str, float], 
                                   ability_estimate: float) -> List[str]:
        """Get overall recommendations for a student"""
        recommendations = []
        
        if not knowledge_states:
            recommendations.append("Take an initial assessment to establish your knowledge level")
            return recommendations
        
        # Find areas needing work
        weak_areas = [skill for skill, prob in knowledge_states.items() if prob < 0.6]
        strong_areas = [skill for skill, prob in knowledge_states.items() if prob >= 0.8]
        
        if weak_areas:
            recommendations.append(f"Focus on: {', '.join(weak_areas)}")
        
        if strong_areas:
            recommendations.append(f"Continue building on: {', '.join(strong_areas)}")
        
        if ability_estimate > 1.0:
            recommendations.append("Ready for advanced environmental challenges")
        elif ability_estimate < -1.0:
            recommendations.append("Build foundational environmental knowledge")
        
        return recommendations
