from typing import Dict, List, Any, Optional
import random
from datetime import datetime
from enum import Enum
import json

from ..agents.content_agent import ContentType

class TemplateCategory(Enum):
    """Categories of content templates"""
    INTRODUCTION = "introduction"
    EXPLANATION = "explanation"
    CASE_STUDY = "case_study"
    ACTIVITY = "activity"
    ASSESSMENT = "assessment"
    STORY = "story"
    INFOGRAPHIC = "infographic"

class ContentTemplateEngine:
    """
    Content Template Engine for EcoLearn AI
    
    Provides fallback content generation using structured templates
    when AI-based generation is not available or fails
    """
    
    def __init__(self):
        self.templates = self._load_templates()
        self.regional_adaptations = self._load_regional_adaptations()
        self.seasonal_content = self._load_seasonal_content()
        
    def _load_templates(self) -> Dict[str, Dict[str, Any]]:
        """Load content templates for different types and levels"""
        return {
            'lesson': {
                'beginner': {
                    'structure': [
                        'introduction',
                        'key_concepts',
                        'examples',
                        'activities',
                        'summary'
                    ],
                    'templates': {
                        'introduction': [
                            "Today we'll explore {topic} and learn how it affects our environment.",
                            "Let's discover the amazing world of {topic} and how we can help protect it.",
                            "Have you ever wondered about {topic}? Let's find out together!"
                        ],
                        'key_concepts': [
                            "{topic} is important because {reason}. Here are the main things to know:",
                            "Understanding {topic} helps us {benefit}. Let's learn the basics:",
                            "There are several key ideas about {topic} that everyone should know:"
                        ],
                        'examples': [
                            "Here are some examples of {topic} in {location}:",
                            "You can see {topic} in action when {example_situation}:",
                            "In {location}, we can observe {topic} through {local_examples}:"
                        ],
                        'activities': [
                            "Try this simple activity: {activity_description}",
                            "You can help by {action_suggestion}",
                            "Here's something fun you can do: {hands_on_activity}"
                        ],
                        'summary': [
                            "Remember, {topic} is important for {environmental_benefit}.",
                            "By understanding {topic}, you can help make a difference!",
                            "Every small action counts when it comes to {topic}."
                        ]
                    }
                },
                'intermediate': {
                    'structure': [
                        'introduction',
                        'background',
                        'detailed_explanation',
                        'local_context',
                        'solutions',
                        'call_to_action'
                    ],
                    'templates': {
                        'introduction': [
                            "{topic} plays a crucial role in environmental sustainability, particularly in {location}.",
                            "Understanding {topic} is essential for addressing environmental challenges in {region}.",
                            "The relationship between {topic} and environmental health is complex but important to grasp."
                        ],
                        'background': [
                            "Historically, {topic} has been influenced by {historical_factors} in {location}.",
                            "The current state of {topic} in {region} reflects both natural processes and human activities.",
                            "Scientific research shows that {topic} is connected to {related_concepts}."
                        ],
                        'detailed_explanation': [
                            "The mechanisms behind {topic} involve {scientific_processes}.",
                            "Several factors contribute to {topic}, including {contributing_factors}.",
                            "Research indicates that {topic} affects {environmental_systems} through {pathways}."
                        ],
                        'local_context': [
                            "In {location}, {topic} is particularly relevant because {local_relevance}.",
                            "Local communities in {region} experience {topic} through {local_impacts}.",
                            "The unique characteristics of {location} make {topic} especially important here."
                        ],
                        'solutions': [
                            "Effective approaches to addressing {topic} include {solution_strategies}.",
                            "Both individual and community actions can help with {topic} by {action_types}.",
                            "Innovative solutions for {topic} are being implemented in {location} through {initiatives}."
                        ],
                        'call_to_action': [
                            "You can contribute to positive change by {specific_actions}.",
                            "Join the effort to improve {topic} in your community through {participation_methods}.",
                            "Take the next step in environmental stewardship by {next_steps}."
                        ]
                    }
                },
                'advanced': {
                    'structure': [
                        'abstract',
                        'literature_review',
                        'methodology',
                        'analysis',
                        'implications',
                        'future_research'
                    ],
                    'templates': {
                        'abstract': [
                            "This comprehensive analysis examines {topic} within the context of {environmental_framework}.",
                            "Current research on {topic} reveals complex interactions between {system_components}.",
                            "The multifaceted nature of {topic} requires interdisciplinary approaches to {research_objectives}."
                        ],
                        'literature_review': [
                            "Extensive research has documented the relationship between {topic} and {environmental_outcomes}.",
                            "Peer-reviewed studies consistently demonstrate that {topic} influences {ecological_processes}.",
                            "The scientific consensus indicates that {topic} is a critical factor in {environmental_systems}."
                        ],
                        'methodology': [
                            "Systematic analysis of {topic} employs {research_methods} to evaluate {parameters}.",
                            "Data collection for {topic} studies utilizes {measurement_techniques} across {spatial_scales}.",
                            "Quantitative assessment of {topic} requires {analytical_approaches} and {statistical_methods}."
                        ],
                        'analysis': [
                            "Statistical analysis reveals significant correlations between {topic} and {outcome_variables}.",
                            "Modeling results indicate that {topic} contributes {percentage}% to {environmental_variance}.",
                            "Comparative analysis shows that {topic} varies significantly across {geographic_regions}."
                        ],
                        'implications': [
                            "These findings have important implications for {policy_areas} and {management_strategies}.",
                            "The results suggest that {topic} should be prioritized in {decision_making_contexts}.",
                            "Policy recommendations include {specific_recommendations} to address {topic} effectively."
                        ],
                        'future_research': [
                            "Future studies should investigate {research_gaps} to better understand {topic}.",
                            "Long-term monitoring of {topic} is essential for {research_objectives}.",
                            "Interdisciplinary collaboration is needed to address {complex_questions} about {topic}."
                        ]
                    }
                }
            },
            'challenge': {
                'all_levels': {
                    'structure': [
                        'challenge_introduction',
                        'problem_statement',
                        'constraints',
                        'success_criteria',
                        'resources',
                        'reflection'
                    ],
                    'templates': {
                        'challenge_introduction': [
                            "Welcome to the {challenge_name} challenge! Your mission is to {objective}.",
                            "Are you ready to tackle {environmental_issue}? This challenge will test your {skills}.",
                            "Join thousands of students worldwide in the {challenge_name} challenge!"
                        ],
                        'problem_statement': [
                            "The problem: {environmental_problem} is affecting {affected_area}.",
                            "Your community faces a challenge with {issue_description}.",
                            "Scientists have identified {problem_type} as a critical issue in {location}."
                        ],
                        'constraints': [
                            "You have {time_limit} to complete this challenge using {available_resources}.",
                            "Work within these parameters: {constraint_list}.",
                            "Remember these limitations as you develop your solution: {restrictions}."
                        ],
                        'success_criteria': [
                            "Success means achieving {measurable_outcomes}.",
                            "Your solution will be evaluated based on {criteria_list}.",
                            "To complete this challenge, you must demonstrate {required_achievements}."
                        ],
                        'resources': [
                            "Use these resources to help you: {resource_list}.",
                            "Available tools and materials include: {available_tools}.",
                            "Consult these references for additional information: {reference_materials}."
                        ],
                        'reflection': [
                            "After completing the challenge, reflect on {reflection_questions}.",
                            "Consider how your solution could be improved or scaled up.",
                            "Think about the real-world applications of what you've learned."
                        ]
                    }
                }
            },
            'story': {
                'all_levels': {
                    'structure': [
                        'setting',
                        'characters',
                        'conflict',
                        'resolution',
                        'moral'
                    ],
                    'templates': {
                        'setting': [
                            "In the beautiful region of {location}, where {environmental_features} create a unique ecosystem...",
                            "Long ago in {location}, the {local_community} lived in harmony with {natural_environment}...",
                            "The story begins in {location}, a place known for its {distinctive_characteristics}..."
                        ],
                        'characters': [
                            "Meet {character_name}, a young {character_role} who cares deeply about {environmental_cause}.",
                            "Our hero is {character_name}, who discovers {environmental_issue} in their community.",
                            "{character_name} is an ordinary {character_type} with an extraordinary passion for {environmental_topic}."
                        ],
                        'conflict': [
                            "But one day, {character_name} noticed that {environmental_problem} was threatening {what_is_threatened}.",
                            "The peaceful life in {location} was disrupted when {environmental_crisis} began to affect {community_impact}.",
                            "A serious challenge arose when {environmental_issue} started causing {negative_consequences}."
                        ],
                        'resolution': [
                            "Through {solution_approach}, {character_name} was able to {positive_outcome}.",
                            "Working together with {allies}, our hero implemented {environmental_solution} to address {problem}.",
                            "The community came together to {collective_action}, resulting in {environmental_improvement}."
                        ],
                        'moral': [
                            "The story teaches us that {environmental_lesson} and shows how {individual_action} can make a difference.",
                            "We learn that {key_message} and that everyone has a role in {environmental_stewardship}.",
                            "This tale reminds us that {moral_lesson} and inspires us to {call_to_action}."
                        ]
                    }
                }
            }
        }

    def _load_regional_adaptations(self) -> Dict[str, Dict[str, Any]]:
        """Load regional adaptations for different Indian states"""
        return {
            'punjab': {
                'environmental_features': ['fertile plains', 'five rivers', 'agricultural landscapes'],
                'local_issues': ['air pollution', 'groundwater depletion', 'stubble burning'],
                'local_species': ['blackbuck', 'sarus crane', 'indian pangolin'],
                'conservation_areas': ['Harike Wetland', 'Bir Moti Bagh Sanctuary'],
                'cultural_elements': ['Baisakhi celebrations', 'Gurudwara traditions', 'farming festivals'],
                'local_solutions': ['crop residue management', 'drip irrigation', 'solar farming']
            },
            'kerala': {
                'environmental_features': ['backwaters', 'western ghats', 'monsoon forests'],
                'local_issues': ['coastal erosion', 'deforestation', 'water pollution'],
                'local_species': ['asian elephant', 'nilgiri tahr', 'lion-tailed macaque'],
                'conservation_areas': ['Periyar National Park', 'Silent Valley'],
                'cultural_elements': ['Onam celebrations', 'boat races', 'spice traditions'],
                'local_solutions': ['mangrove restoration', 'eco-tourism', 'organic spice farming']
            },
            'rajasthan': {
                'environmental_features': ['thar desert', 'aravalli hills', 'sand dunes'],
                'local_issues': ['water scarcity', 'desertification', 'sand mining'],
                'local_species': ['great indian bustard', 'blackbuck', 'desert fox'],
                'conservation_areas': ['Ranthambore National Park', 'Keoladeo Ghana'],
                'cultural_elements': ['camel festivals', 'desert crafts', 'water harvesting traditions'],
                'local_solutions': ['rainwater harvesting', 'solar energy', 'desert conservation']
            },
            'tamil_nadu': {
                'environmental_features': ['eastern ghats', 'coromandel coast', 'river deltas'],
                'local_issues': ['water scarcity', 'coastal pollution', 'urban heat'],
                'local_species': ['nilgiri tahr', 'grizzled giant squirrel', 'olive ridley turtle'],
                'conservation_areas': ['Mudumalai National Park', 'Point Calimere'],
                'cultural_elements': ['temple festivals', 'classical arts', 'rice culture'],
                'local_solutions': ['temple tank restoration', 'urban forestry', 'coastal cleanup']
            }
        }

    def _load_seasonal_content(self) -> Dict[str, Dict[str, Any]]:
        """Load seasonal content adaptations"""
        return {
            'spring': {
                'themes': ['new growth', 'biodiversity', 'flowering plants', 'bird migration'],
                'activities': ['tree planting', 'nature walks', 'bird watching', 'garden creation'],
                'challenges': ['water conservation for new plants', 'protecting nesting birds'],
                'celebrations': ['Earth Day', 'World Environment Day preparation']
            },
            'summer': {
                'themes': ['water conservation', 'heat management', 'energy efficiency', 'drought adaptation'],
                'activities': ['rainwater harvesting setup', 'solar cooking', 'shade creation'],
                'challenges': ['extreme heat management', 'water scarcity solutions'],
                'celebrations': ['World Oceans Day', 'International Day of Yoga']
            },
            'monsoon': {
                'themes': ['water cycle', 'flood management', 'soil conservation', 'wetland ecology'],
                'activities': ['rain gauge monitoring', 'watershed management', 'flood preparedness'],
                'challenges': ['preventing water pollution', 'managing excess water'],
                'celebrations': ['World Water Day follow-up', 'monsoon festivals']
            },
            'autumn': {
                'themes': ['harvest sustainability', 'waste management', 'air quality', 'migration patterns'],
                'activities': ['composting', 'sustainable agriculture', 'air quality monitoring'],
                'challenges': ['crop residue management', 'festival pollution control'],
                'celebrations': ['Gandhi Jayanti', 'World Food Day']
            },
            'winter': {
                'themes': ['air pollution', 'energy conservation', 'wildlife protection', 'urban sustainability'],
                'activities': ['energy audits', 'wildlife feeding', 'pollution monitoring'],
                'challenges': ['smog management', 'heating alternatives', 'migratory species protection'],
                'celebrations': ['National Pollution Control Day', 'World Wildlife Day preparation']
            }
        }

    def generate_content(self, content_type: ContentType, difficulty_level: float, 
                        location_context: Dict[str, Any], seasonal_context: Dict[str, Any],
                        interests: List[str]) -> Dict[str, Any]:
        """
        Generate content using templates
        
        Args:
            content_type: Type of content to generate
            difficulty_level: Difficulty level (0.0 to 1.0)
            location_context: Location-specific context
            seasonal_context: Seasonal context
            interests: Student interests
            
        Returns:
            Generated content dictionary
        """
        
        # Determine educational level from difficulty
        if difficulty_level < 0.4:
            level = 'beginner'
        elif difficulty_level < 0.7:
            level = 'intermediate'
        else:
            level = 'advanced'
        
        # Get appropriate template
        content_templates = self.templates.get(content_type.value, {})
        level_template = content_templates.get(level, content_templates.get('all_levels', {}))
        
        if not level_template:
            return self._generate_fallback_content(content_type, difficulty_level)
        
        # Generate content sections
        structure = level_template.get('structure', [])
        templates = level_template.get('templates', {})
        
        content_sections = {}
        
        for section in structure:
            if section in templates:
                section_templates = templates[section]
                selected_template = random.choice(section_templates)
                
                # Fill template with context
                filled_content = self._fill_template(
                    selected_template, 
                    location_context, 
                    seasonal_context, 
                    interests
                )
                
                content_sections[section] = filled_content
        
        # Combine sections into final content
        final_content = self._combine_sections(content_sections, content_type, level)
        
        return final_content

    def _fill_template(self, template: str, location_context: Dict[str, Any], 
                      seasonal_context: Dict[str, Any], interests: List[str]) -> str:
        """Fill template with contextual information"""
        
        # Prepare replacement values
        replacements = {
            'topic': random.choice(interests) if interests else 'environmental conservation',
            'location': location_context.get('region', 'your area'),
            'region': location_context.get('region', 'your region'),
            'season': seasonal_context.get('current_season', 'current season'),
            'environmental_features': ', '.join(location_context.get('local_ecosystems', ['natural areas'])),
            'local_issues': ', '.join(location_context.get('environmental_issues', ['environmental challenges'])),
            'local_species': ', '.join(location_context.get('native_species', ['local wildlife'])[:3]),
            'seasonal_activities': ', '.join(seasonal_context.get('activities', ['outdoor activities'])),
            'seasonal_challenges': ', '.join(seasonal_context.get('challenges', ['environmental challenges']))
        }
        
        # Add more specific replacements based on content
        replacements.update({
            'reason': 'it helps protect our environment and future generations',
            'benefit': 'make better decisions about environmental protection',
            'example_situation': f"you observe {replacements['environmental_features']}",
            'local_examples': f"visiting {', '.join(location_context.get('conservation_areas', ['local parks']))}",
            'activity_description': f"observe and document {replacements['local_species']} in your area",
            'action_suggestion': f"participating in {random.choice(seasonal_context.get('activities', ['environmental activities']))}",
            'hands_on_activity': f"create a project to address {random.choice(location_context.get('environmental_issues', ['local environmental issues']))}",
            'environmental_benefit': f"protecting {replacements['environmental_features']} in {replacements['location']}"
        })
        
        # Replace placeholders in template
        filled_template = template
        for key, value in replacements.items():
            placeholder = '{' + key + '}'
            if placeholder in filled_template:
                filled_template = filled_template.replace(placeholder, str(value))
        
        return filled_template

    def _combine_sections(self, sections: Dict[str, str], content_type: ContentType, level: str) -> Dict[str, Any]:
        """Combine sections into final content structure"""
        
        # Create title
        if 'introduction' in sections:
            title_base = sections['introduction'].split('.')[0]
            title = title_base.replace('Today we\'ll explore', 'Exploring').replace('Let\'s discover', 'Discovering')
        else:
            title = f"{content_type.value.title()}: Environmental Learning"
        
        # Create description
        description = sections.get('introduction', f"Engaging {content_type.value} about environmental topics")
        
        # Combine body content
        body_parts = []
        for section_name, section_content in sections.items():
            if section_name not in ['introduction']:  # Introduction is used for description
                body_parts.append(f"## {section_name.replace('_', ' ').title()}\n\n{section_content}")
        
        body = '\n\n'.join(body_parts)
        
        # Extract learning objectives
        learning_objectives = self._extract_learning_objectives(sections, content_type)
        
        # Determine environmental topics
        environmental_topics = self._determine_environmental_topics(sections)
        
        return {
            'title': title,
            'description': description,
            'body': body,
            'learning_objectives': learning_objectives,
            'environmental_topics': environmental_topics,
            'location_elements': {},
            'cultural_elements': []
        }

    def _extract_learning_objectives(self, sections: Dict[str, str], content_type: ContentType) -> List[str]:
        """Extract learning objectives from content sections"""
        
        objectives = []
        
        if content_type == ContentType.LESSON:
            objectives = [
                "Understand key environmental concepts and their local relevance",
                "Identify environmental challenges in your region",
                "Develop practical solutions for environmental problems",
                "Connect environmental knowledge to daily life actions"
            ]
        elif content_type == ContentType.CHALLENGE:
            objectives = [
                "Apply environmental knowledge to solve real-world problems",
                "Develop critical thinking skills for environmental issues",
                "Create innovative solutions using available resources",
                "Collaborate effectively on environmental projects"
            ]
        elif content_type == ContentType.STORY:
            objectives = [
                "Connect emotionally with environmental themes",
                "Understand environmental issues through narrative",
                "Identify personal roles in environmental stewardship",
                "Develop empathy for environmental challenges"
            ]
        else:
            objectives = [
                "Engage with environmental content meaningfully",
                "Develop environmental awareness and knowledge",
                "Apply learning to real-world situations"
            ]
        
        return objectives[:4]  # Limit to 4 objectives

    def _determine_environmental_topics(self, sections: Dict[str, str]) -> List[str]:
        """Determine environmental topics covered in the content"""
        
        topics = []
        all_text = ' '.join(sections.values()).lower()
        
        topic_keywords = {
            'climate_change': ['climate', 'global warming', 'greenhouse', 'carbon'],
            'biodiversity': ['biodiversity', 'species', 'ecosystem', 'wildlife'],
            'water_conservation': ['water', 'conservation', 'river', 'lake'],
            'renewable_energy': ['solar', 'wind', 'renewable', 'energy'],
            'waste_management': ['waste', 'recycling', 'pollution', 'cleanup'],
            'forest_conservation': ['forest', 'tree', 'deforestation', 'woodland']
        }
        
        for topic, keywords in topic_keywords.items():
            if any(keyword in all_text for keyword in keywords):
                topics.append(topic)
        
        return topics[:3]  # Limit to top 3 topics

    def _generate_fallback_content(self, content_type: ContentType, difficulty_level: float) -> Dict[str, Any]:
        """Generate basic fallback content when templates are not available"""
        
        return {
            'title': f"Environmental {content_type.value.title()}",
            'description': f"Learn about important environmental topics through this {content_type.value}",
            'body': f"This {content_type.value} covers important environmental concepts that are relevant to your daily life and local community. Environmental awareness is crucial for creating a sustainable future.",
            'learning_objectives': [
                "Understand basic environmental concepts",
                "Recognize environmental challenges",
                "Identify personal actions for environmental protection"
            ],
            'environmental_topics': ['environmental_awareness'],
            'location_elements': {},
            'cultural_elements': []
        }

    def get_template_categories(self) -> List[str]:
        """Get available template categories"""
        return list(self.templates.keys())

    def get_supported_regions(self) -> List[str]:
        """Get supported regions for adaptation"""
        return list(self.regional_adaptations.keys())

    def get_seasonal_themes(self, season: str) -> Dict[str, Any]:
        """Get themes and content for a specific season"""
        return self.seasonal_content.get(season, {})

    def customize_for_festival(self, base_content: Dict[str, Any], festival: str) -> Dict[str, Any]:
        """Customize content for specific festivals"""
        
        festival_adaptations = {
            'diwali': {
                'environmental_angle': 'eco-friendly celebrations and air quality awareness',
                'activities': ['making clay diyas', 'using LED lights', 'avoiding firecrackers'],
                'message': 'Celebrate the festival of lights while protecting our environment'
            },
            'holi': {
                'environmental_angle': 'natural colors and water conservation',
                'activities': ['making natural colors', 'dry holi celebration', 'water-saving techniques'],
                'message': 'Enjoy the festival of colors with nature-friendly practices'
            },
            'ganesh_chaturthi': {
                'environmental_angle': 'eco-friendly idols and water body protection',
                'activities': ['clay idol making', 'home immersion', 'biodegradable decorations'],
                'message': 'Honor Lord Ganesha while protecting our water bodies'
            }
        }
        
        if festival in festival_adaptations:
            adaptation = festival_adaptations[festival]
            
            # Add festival-specific content
            festival_section = f"\n\n## {festival.title()} and Environment\n\n"
            festival_section += f"{adaptation['message']}. "
            festival_section += f"Focus on {adaptation['environmental_angle']} by "
            festival_section += f"engaging in activities like {', '.join(adaptation['activities'])}."
            
            base_content['body'] += festival_section
            base_content['cultural_elements'] = [festival]
        
        return base_content