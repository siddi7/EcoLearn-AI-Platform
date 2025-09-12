import numpy as np
import torch
import torch.nn as nn
from typing import Dict, List, Any, Optional, Tuple
import asyncio
import json
import openai
from datetime import datetime, timedelta
import spacy
from transformers import (
    AutoTokenizer, AutoModelForSeq2SeqLM, 
    pipeline, AutoModel
)
import logging
from dataclasses import dataclass
from enum import Enum
import random

from ..models.dqn import DQN, ReplayBuffer
from ..services.nlp_service import NLPService
from ..services.content_templates import ContentTemplateEngine
from ..utils.logger import setup_logger

logger = setup_logger(__name__)

class ContentType(Enum):
    """Types of environmental content"""
    LESSON = "lesson"
    CHALLENGE = "challenge"
    SIMULATION = "simulation"
    ASSESSMENT = "assessment"
    PROJECT = "project"
    STORY = "story"
    INFOGRAPHIC = "infographic"

@dataclass
class ContentRequest:
    """Content generation request structure"""
    student_id: str
    difficulty_level: float  # 0.0 to 1.0
    learning_style: str  # visual, auditory, kinesthetic, mixed
    interests: List[str]
    location: Dict[str, Any]  # city, state, region, coordinates
    season: str
    content_type: ContentType
    duration_minutes: int
    language: str = "english"
    cultural_context: Dict[str, Any] = None
    previous_content: List[str] = None

@dataclass
class GeneratedContent:
    """Generated content structure"""
    content_id: str
    title: str
    description: str
    content_body: str
    learning_objectives: List[str]
    difficulty_level: float
    estimated_duration: int
    content_type: ContentType
    multimedia_suggestions: List[Dict[str, Any]]
    assessment_questions: List[Dict[str, Any]]
    environmental_focus: List[str]
    location_relevance: Dict[str, Any]
    cultural_elements: List[str]
    quality_score: float
    engagement_predictions: Dict[str, float]

class ContentGenerationAgent:
    """
    Content Generation Agent - Core MARL Agent #2
    
    Responsibilities:
    - Generate personalized environmental content using GPT-4
    - Adapt content to location, season, and cultural context
    - Create multilingual content in 15+ Indian languages
    - Optimize content for different learning styles
    - Generate multimedia suggestions and assessments
    - Maintain content quality and educational effectiveness
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or self._get_default_config()
        
        # Initialize NLP services
        self.nlp_service = NLPService()
        self.template_engine = ContentTemplateEngine()
        
        # Initialize language models
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self._initialize_models()
        
        # Content generation state
        self.generated_content_cache = {}
        self.content_quality_models = {}
        self.performance_metrics = {
            'total_content_generated': 0,
            'average_quality_score': 0.0,
            'multilingual_content_count': 0,
            'location_specific_content': 0,
            'successful_personalizations': 0
        }
        
        # Environmental knowledge base
        self.environmental_knowledge = self._load_environmental_knowledge()
        
        # Regional and cultural data
        self.regional_data = self._load_regional_data()
        self.cultural_contexts = self._load_cultural_contexts()
        
        logger.info("Content Generation Agent initialized")

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration"""
        return {
            'openai_api_key': None,  # Set from environment
            'max_content_length': 2000,
            'min_content_length': 200,
            'quality_threshold': 0.7,
            'creativity_temperature': 0.8,
            'content_cache_size': 1000,
            'supported_languages': [
                'english', 'hindi', 'punjabi', 'tamil', 'bengali', 
                'gujarati', 'marathi', 'telugu', 'kannada', 'malayalam',
                'odia', 'assamese', 'urdu', 'nepali', 'sanskrit'
            ],
            'environmental_topics': [
                'climate_change', 'biodiversity', 'renewable_energy',
                'waste_management', 'water_conservation', 'sustainable_agriculture',
                'forest_conservation', 'marine_conservation', 'air_pollution',
                'green_technology', 'environmental_policy', 'eco_tourism'
            ]
        }

    def _initialize_models(self):
        """Initialize NLP models and services"""
        try:
            # Initialize OpenAI
            openai.api_key = self.config.get('openai_api_key')
            
            # Load multilingual models
            self.tokenizer = AutoTokenizer.from_pretrained("google/mt5-base")
            self.translation_model = AutoModelForSeq2SeqLM.from_pretrained("google/mt5-base")
            
            # Load content quality assessment model
            self.quality_pipeline = pipeline(
                "text-classification",
                model="microsoft/DialoGPT-medium",
                device=0 if torch.cuda.is_available() else -1
            )
            
            # Load spaCy models for different languages
            self.nlp_models = {
                'english': spacy.load("en_core_web_sm"),
                'hindi': spacy.load("xx_ent_wiki_sm"),  # Multilingual model
            }
            
            logger.info("✅ NLP models initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize NLP models: {e}")
            raise

    def _load_environmental_knowledge(self) -> Dict[str, Any]:
        """Load environmental knowledge base"""
        return {
            'climate_change': {
                'key_concepts': ['greenhouse_gases', 'global_warming', 'carbon_footprint', 'climate_adaptation'],
                'indian_context': ['monsoon_patterns', 'himalayan_glaciers', 'coastal_vulnerability'],
                'solutions': ['renewable_energy', 'energy_efficiency', 'sustainable_transport']
            },
            'biodiversity': {
                'key_concepts': ['ecosystem_services', 'species_conservation', 'habitat_protection'],
                'indian_context': ['western_ghats', 'sundarbans', 'tiger_reserves', 'endemic_species'],
                'solutions': ['protected_areas', 'community_conservation', 'wildlife_corridors']
            },
            'water_conservation': {
                'key_concepts': ['water_cycle', 'watershed_management', 'water_quality'],
                'indian_context': ['monsoon_dependency', 'groundwater_depletion', 'river_pollution'],
                'solutions': ['rainwater_harvesting', 'drip_irrigation', 'wastewater_treatment']
            },
            'renewable_energy': {
                'key_concepts': ['solar_power', 'wind_energy', 'hydroelectric', 'biomass'],
                'indian_context': ['solar_mission', 'wind_corridors', 'rural_electrification'],
                'solutions': ['distributed_generation', 'energy_storage', 'smart_grids']
            }
        }

    def _load_regional_data(self) -> Dict[str, Any]:
        """Load regional environmental data for Indian states"""
        return {
            'punjab': {
                'climate': 'semi_arid',
                'main_issues': ['air_pollution', 'groundwater_depletion', 'stubble_burning'],
                'ecosystems': ['agricultural_plains', 'wetlands'],
                'species': ['blackbuck', 'sarus_crane', 'indian_pangolin'],
                'conservation_areas': ['harike_wetland', 'bir_moti_bagh_sanctuary'],
                'renewable_potential': ['solar', 'biomass'],
                'cultural_practices': ['baisakhi', 'lohri', 'guru_nanak_jayanti']
            },
            'kerala': {
                'climate': 'tropical_monsoon',
                'main_issues': ['coastal_erosion', 'deforestation', 'water_pollution'],
                'ecosystems': ['western_ghats', 'backwaters', 'coastal_plains'],
                'species': ['asian_elephant', 'nilgiri_tahr', 'lion_tailed_macaque'],
                'conservation_areas': ['periyar_national_park', 'silent_valley'],
                'renewable_potential': ['hydroelectric', 'solar', 'wind'],
                'cultural_practices': ['onam', 'vishu', 'theyyam']
            },
            'rajasthan': {
                'climate': 'arid_desert',
                'main_issues': ['water_scarcity', 'desertification', 'sand_mining'],
                'ecosystems': ['thar_desert', 'aravalli_hills'],
                'species': ['great_indian_bustard', 'blackbuck', 'desert_fox'],
                'conservation_areas': ['ranthambore', 'keoladeo_ghana'],
                'renewable_potential': ['solar', 'wind'],
                'cultural_practices': ['holi', 'diwali', 'camel_festival']
            }
        }

    def _load_cultural_contexts(self) -> Dict[str, Any]:
        """Load cultural contexts for content personalization"""
        return {
            'festivals': {
                'diwali': {'environmental_angle': 'eco_friendly_celebrations', 'pollution_awareness': 'air_quality'},
                'holi': {'environmental_angle': 'natural_colors', 'water_conservation': 'dry_holi'},
                'ganesh_chaturthi': {'environmental_angle': 'clay_idols', 'water_pollution': 'immersion_alternatives'},
                'durga_puja': {'environmental_angle': 'biodegradable_decorations', 'waste_management': 'pandal_recycling'}
            },
            'traditional_practices': {
                'ayurveda': {'connection': 'medicinal_plants', 'conservation': 'herb_cultivation'},
                'yoga': {'connection': 'nature_connection', 'mindfulness': 'environmental_awareness'},
                'organic_farming': {'connection': 'traditional_agriculture', 'sustainability': 'chemical_free_farming'}
            }
        }

    async def generate_content(self, request: ContentRequest) -> GeneratedContent:
        """
        Generate personalized environmental content based on request
        
        Args:
            request: Content generation request with student preferences and context
            
        Returns:
            Generated content with all components
        """
        try:
            logger.info(f"Generating content for student {request.student_id}")
            
            # Step 1: Analyze request and build context
            content_context = await self._build_content_context(request)
            
            # Step 2: Generate core content using GPT-4
            core_content = await self._generate_core_content(request, content_context)
            
            # Step 3: Enhance with location-specific elements
            localized_content = await self._localize_content(core_content, request)
            
            # Step 4: Adapt for learning style
            adapted_content = await self._adapt_for_learning_style(localized_content, request)
            
            # Step 5: Generate multimedia suggestions
            multimedia_suggestions = await self._generate_multimedia_suggestions(adapted_content, request)
            
            # Step 6: Create assessment questions
            assessment_questions = await self._generate_assessment_questions(adapted_content, request)
            
            # Step 7: Translate if needed
            if request.language != 'english':
                adapted_content = await self._translate_content(adapted_content, request.language)
            
            # Step 8: Quality assessment
            quality_score = await self._assess_content_quality(adapted_content, request)
            
            # Step 9: Generate engagement predictions
            engagement_predictions = await self._predict_engagement(adapted_content, request)
            
            # Create final content object
            generated_content = GeneratedContent(
                content_id=f"content_{request.student_id}_{datetime.now().timestamp()}",
                title=adapted_content['title'],
                description=adapted_content['description'],
                content_body=adapted_content['body'],
                learning_objectives=adapted_content['learning_objectives'],
                difficulty_level=request.difficulty_level,
                estimated_duration=request.duration_minutes,
                content_type=request.content_type,
                multimedia_suggestions=multimedia_suggestions,
                assessment_questions=assessment_questions,
                environmental_focus=adapted_content['environmental_topics'],
                location_relevance=adapted_content['location_elements'],
                cultural_elements=adapted_content['cultural_elements'],
                quality_score=quality_score,
                engagement_predictions=engagement_predictions
            )
            
            # Cache the generated content
            self.generated_content_cache[generated_content.content_id] = generated_content
            
            # Update performance metrics
            self._update_performance_metrics(generated_content, request)
            
            logger.info(f"Content generated successfully: {generated_content.content_id}")
            
            return generated_content
            
        except Exception as e:
            logger.error(f"Content generation failed for student {request.student_id}: {e}")
            raise

    async def _build_content_context(self, request: ContentRequest) -> Dict[str, Any]:
        """Build comprehensive context for content generation"""
        context = {
            'student_profile': {
                'difficulty_level': request.difficulty_level,
                'learning_style': request.learning_style,
                'interests': request.interests,
                'language': request.language
            },
            'location_context': self._get_location_context(request.location),
            'seasonal_context': self._get_seasonal_context(request.season, request.location),
            'cultural_context': self._get_cultural_context(request.cultural_context, request.location),
            'content_requirements': {
                'type': request.content_type.value,
                'duration': request.duration_minutes,
                'educational_level': self._map_difficulty_to_level(request.difficulty_level)
            }
        }
        
        return context

    def _get_location_context(self, location: Dict[str, Any]) -> Dict[str, Any]:
        """Get location-specific environmental context"""
        state = location.get('state', '').lower()
        
        if state in self.regional_data:
            regional_info = self.regional_data[state]
            return {
                'climate_type': regional_info['climate'],
                'environmental_issues': regional_info['main_issues'],
                'local_ecosystems': regional_info['ecosystems'],
                'native_species': regional_info['species'],
                'conservation_areas': regional_info['conservation_areas'],
                'renewable_potential': regional_info['renewable_potential']
            }
        
        # Default context for unknown locations
        return {
            'climate_type': 'tropical',
            'environmental_issues': ['pollution', 'deforestation'],
            'local_ecosystems': ['forests', 'rivers'],
            'native_species': ['various_wildlife'],
            'conservation_areas': ['national_parks'],
            'renewable_potential': ['solar', 'wind']
        }

    def _get_seasonal_context(self, season: str, location: Dict[str, Any]) -> Dict[str, Any]:
        """Get seasonal environmental context"""
        seasonal_contexts = {
            'spring': {
                'environmental_focus': ['biodiversity', 'flowering_plants', 'bird_migration'],
                'activities': ['tree_planting', 'nature_walks', 'bird_watching'],
                'challenges': ['water_conservation', 'forest_fire_prevention']
            },
            'summer': {
                'environmental_focus': ['water_conservation', 'heat_management', 'energy_efficiency'],
                'activities': ['rainwater_harvesting', 'solar_energy_projects'],
                'challenges': ['heat_waves', 'water_scarcity', 'air_conditioning_energy']
            },
            'monsoon': {
                'environmental_focus': ['water_cycle', 'flood_management', 'soil_conservation'],
                'activities': ['watershed_management', 'organic_farming'],
                'challenges': ['flooding', 'water_pollution', 'landslides']
            },
            'autumn': {
                'environmental_focus': ['harvest_sustainability', 'waste_management', 'air_quality'],
                'activities': ['composting', 'sustainable_agriculture'],
                'challenges': ['stubble_burning', 'air_pollution', 'crop_residue']
            },
            'winter': {
                'environmental_focus': ['air_pollution', 'energy_conservation', 'wildlife_protection'],
                'activities': ['energy_efficiency', 'wildlife_conservation'],
                'challenges': ['smog', 'heating_energy', 'migratory_species_protection']
            }
        }
        
        return seasonal_contexts.get(season, seasonal_contexts['summer'])

    def _get_cultural_context(self, cultural_context: Dict[str, Any], location: Dict[str, Any]) -> Dict[str, Any]:
        """Get cultural context for content personalization"""
        if not cultural_context:
            cultural_context = {}
        
        state = location.get('state', '').lower()
        if state in self.regional_data:
            cultural_practices = self.regional_data[state].get('cultural_practices', [])
            cultural_context['local_festivals'] = cultural_practices
        
        return cultural_context

    def _map_difficulty_to_level(self, difficulty: float) -> str:
        """Map difficulty level to educational level"""
        if difficulty < 0.3:
            return 'beginner'
        elif difficulty < 0.6:
            return 'intermediate'
        elif difficulty < 0.8:
            return 'advanced'
        else:
            return 'expert'

    async def _generate_core_content(self, request: ContentRequest, context: Dict[str, Any]) -> Dict[str, Any]:
        """Generate core content using GPT-4"""
        try:
            # Build comprehensive prompt
            prompt = self._build_content_prompt(request, context)
            
            # Generate content using OpenAI GPT-4
            response = await openai.ChatCompletion.acreate(
                model="gpt-4",
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert environmental educator creating personalized, engaging content for students in India. Focus on local relevance, cultural sensitivity, and practical applications."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                max_tokens=2000,
                temperature=self.config['creativity_temperature'],
                top_p=0.9
            )
            
            content_text = response.choices[0].message.content
            
            # Parse and structure the generated content
            structured_content = self._parse_generated_content(content_text, request, context)
            
            return structured_content
            
        except Exception as e:
            logger.error(f"GPT-4 content generation failed: {e}")
            # Fallback to template-based generation
            return await self._generate_template_content(request, context)

    def _build_content_prompt(self, request: ContentRequest, context: Dict[str, Any]) -> str:
        """Build comprehensive prompt for GPT-4"""
        location_info = context['location_context']
        seasonal_info = context['seasonal_context']
        
        prompt = f"""
        Create engaging environmental education content with the following specifications:

        STUDENT PROFILE:
        - Difficulty Level: {request.difficulty_level:.1f}/1.0 ({context['content_requirements']['educational_level']})
        - Learning Style: {request.learning_style}
        - Interests: {', '.join(request.interests)}
        - Duration: {request.duration_minutes} minutes
        - Content Type: {request.content_type.value}

        LOCATION CONTEXT (India):
        - State/Region: {request.location.get('state', 'India')}
        - Climate: {location_info['climate_type']}
        - Local Environmental Issues: {', '.join(location_info['environmental_issues'])}
        - Local Ecosystems: {', '.join(location_info['local_ecosystems'])}
        - Native Species: {', '.join(location_info['native_species'][:3])}

        SEASONAL CONTEXT:
        - Season: {request.season}
        - Environmental Focus: {', '.join(seasonal_info['environmental_focus'])}
        - Seasonal Activities: {', '.join(seasonal_info['activities'])}
        - Current Challenges: {', '.join(seasonal_info['challenges'])}

        REQUIREMENTS:
        1. Create content that is locally relevant and culturally appropriate
        2. Include practical, actionable environmental solutions
        3. Connect to Indian environmental policies and initiatives
        4. Use examples from the specified region
        5. Incorporate seasonal environmental phenomena
        6. Make it engaging for the specified learning style
        7. Include real-world applications and case studies
        8. Ensure scientific accuracy while maintaining accessibility

        Please structure your response as:
        TITLE: [Engaging title]
        DESCRIPTION: [Brief description]
        LEARNING_OBJECTIVES: [3-5 specific learning objectives]
        CONTENT: [Main educational content]
        LOCAL_EXAMPLES: [Region-specific examples]
        PRACTICAL_ACTIVITIES: [Hands-on activities students can do]
        ENVIRONMENTAL_IMPACT: [How this knowledge helps the environment]
        """
        
        return prompt

    def _parse_generated_content(self, content_text: str, request: ContentRequest, context: Dict[str, Any]) -> Dict[str, Any]:
        """Parse GPT-4 generated content into structured format"""
        sections = {}
        current_section = None
        current_content = []
        
        lines = content_text.split('\n')
        
        for line in lines:
            line = line.strip()
            if line.startswith('TITLE:'):
                current_section = 'title'
                sections[current_section] = line.replace('TITLE:', '').strip()
            elif line.startswith('DESCRIPTION:'):
                current_section = 'description'
                sections[current_section] = line.replace('DESCRIPTION:', '').strip()
            elif line.startswith('LEARNING_OBJECTIVES:'):
                current_section = 'learning_objectives'
                current_content = []
            elif line.startswith('CONTENT:'):
                current_section = 'body'
                current_content = []
            elif line.startswith('LOCAL_EXAMPLES:'):
                current_section = 'local_examples'
                current_content = []
            elif line.startswith('PRACTICAL_ACTIVITIES:'):
                current_section = 'practical_activities'
                current_content = []
            elif line.startswith('ENVIRONMENTAL_IMPACT:'):
                current_section = 'environmental_impact'
                current_content = []
            elif line and current_section:
                if current_section in ['title', 'description']:
                    continue  # Already processed
                else:
                    current_content.append(line)
                    sections[current_section] = current_content
        
        # Structure the final content
        structured_content = {
            'title': sections.get('title', f"Environmental Learning: {request.content_type.value.title()}"),
            'description': sections.get('description', 'Engaging environmental education content'),
            'learning_objectives': self._extract_objectives(sections.get('learning_objectives', [])),
            'body': '\n'.join(sections.get('body', [])),
            'local_examples': '\n'.join(sections.get('local_examples', [])),
            'practical_activities': '\n'.join(sections.get('practical_activities', [])),
            'environmental_impact': '\n'.join(sections.get('environmental_impact', [])),
            'environmental_topics': self._extract_environmental_topics(content_text),
            'location_elements': context['location_context'],
            'cultural_elements': self._extract_cultural_elements(content_text, context)
        }
        
        return structured_content

    def _extract_objectives(self, objectives_lines: List[str]) -> List[str]:
        """Extract learning objectives from content"""
        objectives = []
        for line in objectives_lines:
            if line.strip():
                # Remove bullet points and numbering
                clean_line = line.strip().lstrip('•-*123456789. ')
                if clean_line:
                    objectives.append(clean_line)
        
        return objectives[:5]  # Limit to 5 objectives

    def _extract_environmental_topics(self, content_text: str) -> List[str]:
        """Extract environmental topics mentioned in content"""
        topics = []
        content_lower = content_text.lower()
        
        for topic in self.config['environmental_topics']:
            if topic.replace('_', ' ') in content_lower:
                topics.append(topic)
        
        return topics

    def _extract_cultural_elements(self, content_text: str, context: Dict[str, Any]) -> List[str]:
        """Extract cultural elements mentioned in content"""
        cultural_elements = []
        content_lower = content_text.lower()
        
        # Check for festivals
        for festival in self.cultural_contexts['festivals']:
            if festival in content_lower:
                cultural_elements.append(festival)
        
        # Check for traditional practices
        for practice in self.cultural_contexts['traditional_practices']:
            if practice in content_lower:
                cultural_elements.append(practice)
        
        return cultural_elements

    async def _generate_template_content(self, request: ContentRequest, context: Dict[str, Any]) -> Dict[str, Any]:
        """Fallback template-based content generation"""
        logger.info("Using template-based content generation as fallback")
        
        template_content = self.template_engine.generate_content(
            content_type=request.content_type,
            difficulty_level=request.difficulty_level,
            location_context=context['location_context'],
            seasonal_context=context['seasonal_context'],
            interests=request.interests
        )
        
        return template_content

    async def _localize_content(self, content: Dict[str, Any], request: ContentRequest) -> Dict[str, Any]:
        """Enhance content with location-specific elements"""
        location_context = self._get_location_context(request.location)
        
        # Add local species examples
        if location_context['native_species']:
            species_examples = f"\n\nLocal Wildlife Examples:\n"
            for species in location_context['native_species'][:3]:
                species_examples += f"• {species.replace('_', ' ').title()}\n"
            content['body'] += species_examples
        
        # Add conservation areas
        if location_context['conservation_areas']:
            conservation_info = f"\n\nNearby Conservation Areas:\n"
            for area in location_context['conservation_areas'][:2]:
                conservation_info += f"• {area.replace('_', ' ').title()}\n"
            content['body'] += conservation_info
        
        return content

    async def _adapt_for_learning_style(self, content: Dict[str, Any], request: ContentRequest) -> Dict[str, Any]:
        """Adapt content for specific learning style"""
        if request.learning_style == 'visual':
            content['body'] += "\n\n📊 Visual Learning Tips:\n• Create mind maps of environmental concepts\n• Use diagrams to understand ecosystems\n• Draw before/after scenarios of environmental changes"
        
        elif request.learning_style == 'auditory':
            content['body'] += "\n\n🎧 Auditory Learning Tips:\n• Listen to nature sounds and identify patterns\n• Discuss environmental topics with peers\n• Record yourself explaining concepts"
        
        elif request.learning_style == 'kinesthetic':
            content['body'] += "\n\n🤲 Hands-on Activities:\n• Conduct simple environmental experiments\n• Visit local natural areas\n• Create physical models of environmental systems"
        
        return content

    async def _generate_multimedia_suggestions(self, content: Dict[str, Any], request: ContentRequest) -> List[Dict[str, Any]]:
        """Generate multimedia suggestions for the content"""
        suggestions = []
        
        # Video suggestions
        suggestions.append({
            'type': 'video',
            'title': f"Environmental Documentary: {content['title']}",
            'description': 'Educational video explaining key concepts',
            'duration': '5-10 minutes',
            'source': 'youtube_educational'
        })
        
        # Interactive simulation
        suggestions.append({
            'type': 'simulation',
            'title': 'Interactive Environmental Simulation',
            'description': 'Hands-on simulation of environmental processes',
            'platform': 'web_based',
            'engagement_level': 'high'
        })
        
        # Infographic
        suggestions.append({
            'type': 'infographic',
            'title': f"{content['title']} - Key Facts",
            'description': 'Visual summary of important information',
            'format': 'downloadable_pdf',
            'sharing': 'social_media_ready'
        })
        
        return suggestions

    async def _generate_assessment_questions(self, content: Dict[str, Any], request: ContentRequest) -> List[Dict[str, Any]]:
        """Generate assessment questions for the content"""
        questions = []
        
        # Multiple choice question
        questions.append({
            'type': 'multiple_choice',
            'question': f"What is the main environmental challenge discussed in relation to {request.location.get('state', 'your region')}?",
            'options': ['A) Air pollution', 'B) Water scarcity', 'C) Deforestation', 'D) All of the above'],
            'correct_answer': 'D',
            'explanation': 'Environmental challenges are often interconnected and require comprehensive solutions.'
        })
        
        # Short answer question
        questions.append({
            'type': 'short_answer',
            'question': 'Describe one practical action you can take to address the environmental issue discussed.',
            'sample_answer': 'Students should provide specific, actionable solutions relevant to their local context.',
            'points': 5
        })
        
        # Application question
        questions.append({
            'type': 'application',
            'question': 'Design a simple project to implement the environmental solution in your school or community.',
            'rubric': {
                'feasibility': 'Is the project realistic and achievable?',
                'impact': 'Will it create meaningful environmental benefit?',
                'engagement': 'Does it involve others in environmental action?'
            },
            'points': 10
        })
        
        return questions

    async def _translate_content(self, content: Dict[str, Any], target_language: str) -> Dict[str, Any]:
        """Translate content to target language"""
        if target_language == 'english':
            return content
        
        try:
            # Use translation model for key content
            translated_content = content.copy()
            
            # Translate title and description
            translated_content['title'] = await self._translate_text(content['title'], target_language)
            translated_content['description'] = await self._translate_text(content['description'], target_language)
            
            # Translate learning objectives
            translated_objectives = []
            for objective in content['learning_objectives']:
                translated_obj = await self._translate_text(objective, target_language)
                translated_objectives.append(translated_obj)
            translated_content['learning_objectives'] = translated_objectives
            
            # For body content, translate in chunks to maintain quality
            body_chunks = content['body'].split('\n\n')
            translated_chunks = []
            for chunk in body_chunks:
                if chunk.strip():
                    translated_chunk = await self._translate_text(chunk, target_language)
                    translated_chunks.append(translated_chunk)
            
            translated_content['body'] = '\n\n'.join(translated_chunks)
            
            return translated_content
            
        except Exception as e:
            logger.error(f"Translation failed for language {target_language}: {e}")
            return content  # Return original content if translation fails

    async def _translate_text(self, text: str, target_language: str) -> str:
        """Translate text to target language using MT5"""
        try:
            # Prepare input for MT5
            input_text = f"translate English to {target_language}: {text}"
            inputs = self.tokenizer(input_text, return_tensors="pt", max_length=512, truncation=True)
            
            # Generate translation
            with torch.no_grad():
                outputs = self.translation_model.generate(
                    inputs.input_ids,
                    max_length=512,
                    num_beams=4,
                    temperature=0.7,
                    do_sample=True
                )
            
            translated_text = self.tokenizer.decode(outputs[0], skip_special_tokens=True)
            return translated_text
            
        except Exception as e:
            logger.error(f"Text translation failed: {e}")
            return text  # Return original text if translation fails

    async def _assess_content_quality(self, content: Dict[str, Any], request: ContentRequest) -> float:
        """Assess the quality of generated content"""
        try:
            quality_factors = []
            
            # Length appropriateness
            content_length = len(content['body'])
            if self.config['min_content_length'] <= content_length <= self.config['max_content_length']:
                quality_factors.append(1.0)
            else:
                quality_factors.append(0.7)
            
            # Learning objectives presence
            if len(content['learning_objectives']) >= 3:
                quality_factors.append(1.0)
            else:
                quality_factors.append(0.6)
            
            # Local relevance
            if content['location_elements'] and len(content['environmental_topics']) > 0:
                quality_factors.append(1.0)
            else:
                quality_factors.append(0.8)
            
            # Educational structure
            if all(key in content for key in ['title', 'description', 'body', 'learning_objectives']):
                quality_factors.append(1.0)
            else:
                quality_factors.append(0.7)
            
            # Calculate overall quality score
            quality_score = sum(quality_factors) / len(quality_factors)
            
            return quality_score
            
        except Exception as e:
            logger.error(f"Quality assessment failed: {e}")
            return 0.7  # Default quality score

    async def _predict_engagement(self, content: Dict[str, Any], request: ContentRequest) -> Dict[str, float]:
        """Predict engagement levels for different aspects"""
        predictions = {
            'overall_engagement': 0.75,  # Base prediction
            'content_relevance': 0.8,
            'difficulty_match': 0.7,
            'cultural_connection': 0.6,
            'practical_applicability': 0.8
        }
        
        # Adjust based on content characteristics
        if len(content['environmental_topics']) > 2:
            predictions['content_relevance'] += 0.1
        
        if content['cultural_elements']:
            predictions['cultural_connection'] += 0.2
        
        if 'practical_activities' in content and content['practical_activities']:
            predictions['practical_applicability'] += 0.1
        
        # Normalize predictions
        for key in predictions:
            predictions[key] = min(1.0, predictions[key])
        
        return predictions

    def _update_performance_metrics(self, content: GeneratedContent, request: ContentRequest):
        """Update agent performance metrics"""
        self.performance_metrics['total_content_generated'] += 1
        
        # Update average quality score
        current_avg = self.performance_metrics['average_quality_score']
        total_content = self.performance_metrics['total_content_generated']
        new_avg = ((current_avg * (total_content - 1)) + content.quality_score) / total_content
        self.performance_metrics['average_quality_score'] = new_avg
        
        # Update language-specific metrics
        if request.language != 'english':
            self.performance_metrics['multilingual_content_count'] += 1
        
        # Update location-specific metrics
        if content.location_relevance:
            self.performance_metrics['location_specific_content'] += 1
        
        # Update personalization success
        if content.quality_score > self.config['quality_threshold']:
            self.performance_metrics['successful_personalizations'] += 1

    def get_metrics(self) -> Dict[str, Any]:
        """Get agent performance metrics"""
        return {
            'agent_type': 'content_generation',
            'performance_metrics': self.performance_metrics,
            'cache_size': len(self.generated_content_cache),
            'supported_languages': len(self.config['supported_languages']),
            'environmental_topics': len(self.config['environmental_topics']),
            'model_info': {
                'device': str(self.device),
                'models_loaded': len(self.nlp_models)
            }
        }

    async def get_content_suggestions(self, student_id: str, interests: List[str], location: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Get content suggestions for a student"""
        suggestions = []
        
        location_context = self._get_location_context(location)
        
        for interest in interests[:3]:  # Top 3 interests
            if interest in self.environmental_knowledge:
                topic_info = self.environmental_knowledge[interest]
                
                suggestion = {
                    'topic': interest,
                    'title': f"Explore {interest.replace('_', ' ').title()}",
                    'description': f"Learn about {interest} in the context of {location.get('state', 'your region')}",
                    'local_relevance': topic_info.get('indian_context', []),
                    'estimated_duration': 30,
                    'difficulty_levels': ['beginner', 'intermediate', 'advanced']
                }
                
                suggestions.append(suggestion)
        
        return suggestions