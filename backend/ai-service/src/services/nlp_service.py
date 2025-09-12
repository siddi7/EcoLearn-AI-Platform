import spacy
import nltk
from textblob import TextBlob
from transformers import (
    AutoTokenizer, AutoModel, AutoModelForSequenceClassification,
    pipeline, AutoModelForSeq2SeqLM
)
import torch
import numpy as np
from typing import Dict, List, Any, Optional, Tuple
import re
import asyncio
from datetime import datetime
import logging
from dataclasses import dataclass

from ..utils.logger import setup_logger

logger = setup_logger(__name__)

@dataclass
class TextAnalysis:
    """Text analysis result structure"""
    sentiment: Dict[str, float]
    complexity: float
    readability: float
    key_topics: List[str]
    named_entities: List[Dict[str, Any]]
    language: str
    educational_level: str
    engagement_score: float

@dataclass
class ContentSuggestion:
    """Content improvement suggestion"""
    type: str  # 'simplify', 'elaborate', 'add_examples', 'improve_structure'
    description: str
    priority: int  # 1-5, 5 being highest
    specific_text: Optional[str] = None

class NLPService:
    """
    Natural Language Processing Service for EcoLearn AI
    
    Provides comprehensive NLP capabilities including:
    - Multilingual text analysis and processing
    - Content quality assessment
    - Readability and complexity analysis
    - Sentiment analysis for engagement
    - Educational level detection
    - Content improvement suggestions
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or self._get_default_config()
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        
        # Initialize models
        self._initialize_models()
        
        # Language detection patterns
        self.language_patterns = self._load_language_patterns()
        
        # Educational level indicators
        self.complexity_indicators = self._load_complexity_indicators()
        
        logger.info("NLP Service initialized")

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration"""
        return {
            'supported_languages': [
                'english', 'hindi', 'punjabi', 'tamil', 'bengali',
                'gujarati', 'marathi', 'telugu', 'kannada', 'malayalam'
            ],
            'max_text_length': 5000,
            'min_sentence_length': 5,
            'complexity_levels': {
                'elementary': (0.0, 0.3),
                'middle_school': (0.3, 0.5),
                'high_school': (0.5, 0.7),
                'college': (0.7, 0.9),
                'graduate': (0.9, 1.0)
            }
        }

    def _initialize_models(self):
        """Initialize NLP models"""
        try:
            # Load spaCy models
            self.nlp_models = {}
            try:
                self.nlp_models['english'] = spacy.load("en_core_web_sm")
            except OSError:
                logger.warning("English spaCy model not found, using basic tokenization")
                self.nlp_models['english'] = None
            
            # Load multilingual model for other languages
            try:
                self.nlp_models['multilingual'] = spacy.load("xx_ent_wiki_sm")
            except OSError:
                logger.warning("Multilingual spaCy model not found")
                self.nlp_models['multilingual'] = None
            
            # Load transformer models
            self.sentiment_analyzer = pipeline(
                "sentiment-analysis",
                model="cardiffnlp/twitter-roberta-base-sentiment-latest",
                device=0 if torch.cuda.is_available() else -1
            )
            
            # Load multilingual BERT for embeddings
            self.tokenizer = AutoTokenizer.from_pretrained("bert-base-multilingual-cased")
            self.embedding_model = AutoModel.from_pretrained("bert-base-multilingual-cased")
            self.embedding_model.to(self.device)
            
            # Load text classification model for educational level
            self.complexity_classifier = pipeline(
                "text-classification",
                model="microsoft/DialoGPT-medium",
                device=0 if torch.cuda.is_available() else -1
            )
            
            # Download NLTK data
            try:
                nltk.download('punkt', quiet=True)
                nltk.download('stopwords', quiet=True)
                nltk.download('wordnet', quiet=True)
            except Exception as e:
                logger.warning(f"NLTK download failed: {e}")
            
            logger.info("✅ NLP models initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize NLP models: {e}")
            raise

    def _load_language_patterns(self) -> Dict[str, List[str]]:
        """Load language detection patterns"""
        return {
            'hindi': ['है', 'में', 'का', 'की', 'के', 'और', 'या', 'से', 'को', 'पर'],
            'punjabi': ['ਹੈ', 'ਵਿੱਚ', 'ਦਾ', 'ਦੀ', 'ਦੇ', 'ਅਤੇ', 'ਜਾਂ', 'ਤੋਂ', 'ਨੂੰ', 'ਤੇ'],
            'tamil': ['உள்ளது', 'இல்', 'ஆன', 'ஆக', 'மற்றும்', 'அல்லது', 'இருந்து', 'க்கு', 'மேல்'],
            'bengali': ['আছে', 'এ', 'র', 'এর', 'দের', 'এবং', 'বা', 'থেকে', 'কে', 'উপর'],
            'gujarati': ['છે', 'માં', 'ના', 'ની', 'ને', 'અને', 'અથવા', 'થી', 'ને', 'પર'],
            'marathi': ['आहे', 'मध्ये', 'चा', 'ची', 'चे', 'आणि', 'किंवा', 'पासून', 'ला', 'वर'],
            'telugu': ['ఉంది', 'లో', 'యొక్క', 'కు', 'మరియు', 'లేదా', 'నుండి', 'కి', 'మీద'],
            'kannada': ['ಇದೆ', 'ನಲ್ಲಿ', 'ದ', 'ಮತ್ತು', 'ಅಥವಾ', 'ಇಂದ', 'ಗೆ', 'ಮೇಲೆ'],
            'malayalam': ['ഉണ്ട്', 'ൽ', 'ന്റെ', 'ഉം', 'അല്ലെങ്കിൽ', 'ൽ നിന്ന്', 'ക്ക്', 'മേൽ']
        }

    def _load_complexity_indicators(self) -> Dict[str, List[str]]:
        """Load complexity indicators for educational level detection"""
        return {
            'elementary': [
                'simple', 'easy', 'basic', 'fun', 'play', 'game', 'story',
                'picture', 'color', 'animal', 'tree', 'water', 'air'
            ],
            'middle_school': [
                'ecosystem', 'environment', 'pollution', 'conservation', 'recycle',
                'energy', 'climate', 'habitat', 'species', 'natural'
            ],
            'high_school': [
                'biodiversity', 'sustainability', 'greenhouse', 'carbon', 'renewable',
                'fossil', 'deforestation', 'urbanization', 'agriculture', 'technology'
            ],
            'college': [
                'anthropogenic', 'mitigation', 'adaptation', 'biogeochemical',
                'photosynthesis', 'eutrophication', 'acidification', 'sequestration'
            ],
            'graduate': [
                'phenology', 'biogeography', 'phylogenetics', 'stoichiometry',
                'thermodynamics', 'geomorphology', 'paleoclimatology', 'ecotoxicology'
            ]
        }

    async def analyze_text(self, text: str, language: Optional[str] = None) -> TextAnalysis:
        """
        Comprehensive text analysis
        
        Args:
            text: Text to analyze
            language: Optional language hint
            
        Returns:
            TextAnalysis object with comprehensive analysis
        """
        try:
            # Detect language if not provided
            if not language:
                language = await self.detect_language(text)
            
            # Perform various analyses
            sentiment = await self.analyze_sentiment(text)
            complexity = await self.calculate_complexity(text)
            readability = await self.calculate_readability(text)
            key_topics = await self.extract_key_topics(text)
            named_entities = await self.extract_named_entities(text, language)
            educational_level = await self.detect_educational_level(text)
            engagement_score = await self.calculate_engagement_score(text)
            
            analysis = TextAnalysis(
                sentiment=sentiment,
                complexity=complexity,
                readability=readability,
                key_topics=key_topics,
                named_entities=named_entities,
                language=language,
                educational_level=educational_level,
                engagement_score=engagement_score
            )
            
            return analysis
            
        except Exception as e:
            logger.error(f"Text analysis failed: {e}")
            raise

    async def detect_language(self, text: str) -> str:
        """Detect the language of the text"""
        try:
            # Use TextBlob for basic language detection
            blob = TextBlob(text)
            detected_lang = blob.detect_language()
            
            # Map common language codes to our supported languages
            language_mapping = {
                'en': 'english',
                'hi': 'hindi',
                'pa': 'punjabi',
                'ta': 'tamil',
                'bn': 'bengali',
                'gu': 'gujarati',
                'mr': 'marathi',
                'te': 'telugu',
                'kn': 'kannada',
                'ml': 'malayalam'
            }
            
            mapped_language = language_mapping.get(detected_lang, 'english')
            
            # Verify with pattern matching for Indian languages
            if mapped_language != 'english':
                pattern_score = self._calculate_pattern_score(text, mapped_language)
                if pattern_score < 0.1:  # Low confidence, fallback to English
                    mapped_language = 'english'
            
            return mapped_language
            
        except Exception as e:
            logger.warning(f"Language detection failed: {e}, defaulting to English")
            return 'english'

    def _calculate_pattern_score(self, text: str, language: str) -> float:
        """Calculate pattern matching score for language detection"""
        if language not in self.language_patterns:
            return 0.0
        
        patterns = self.language_patterns[language]
        matches = sum(1 for pattern in patterns if pattern in text)
        
        return matches / len(patterns)

    async def analyze_sentiment(self, text: str) -> Dict[str, float]:
        """Analyze sentiment of the text"""
        try:
            # Use transformer-based sentiment analysis
            result = self.sentiment_analyzer(text[:512])  # Limit length for model
            
            # Convert to standardized format
            sentiment_scores = {
                'positive': 0.0,
                'negative': 0.0,
                'neutral': 0.0
            }
            
            for item in result:
                label = item['label'].lower()
                score = item['score']
                
                if 'positive' in label or 'pos' in label:
                    sentiment_scores['positive'] = score
                elif 'negative' in label or 'neg' in label:
                    sentiment_scores['negative'] = score
                else:
                    sentiment_scores['neutral'] = score
            
            return sentiment_scores
            
        except Exception as e:
            logger.error(f"Sentiment analysis failed: {e}")
            return {'positive': 0.5, 'negative': 0.3, 'neutral': 0.2}

    async def calculate_complexity(self, text: str) -> float:
        """Calculate text complexity score (0.0 to 1.0)"""
        try:
            complexity_factors = []
            
            # Sentence length factor
            sentences = nltk.sent_tokenize(text)
            if sentences:
                avg_sentence_length = sum(len(s.split()) for s in sentences) / len(sentences)
                sentence_complexity = min(avg_sentence_length / 25.0, 1.0)  # Normalize to 25 words
                complexity_factors.append(sentence_complexity)
            
            # Word length factor
            words = text.split()
            if words:
                avg_word_length = sum(len(word) for word in words) / len(words)
                word_complexity = min(avg_word_length / 8.0, 1.0)  # Normalize to 8 characters
                complexity_factors.append(word_complexity)
            
            # Vocabulary sophistication
            sophisticated_words = self._count_sophisticated_words(text)
            vocab_complexity = min(sophisticated_words / len(words) * 5, 1.0) if words else 0.0
            complexity_factors.append(vocab_complexity)
            
            # Syntactic complexity (simplified)
            syntactic_complexity = self._calculate_syntactic_complexity(text)
            complexity_factors.append(syntactic_complexity)
            
            # Calculate overall complexity
            overall_complexity = sum(complexity_factors) / len(complexity_factors)
            
            return overall_complexity
            
        except Exception as e:
            logger.error(f"Complexity calculation failed: {e}")
            return 0.5  # Default medium complexity

    def _count_sophisticated_words(self, text: str) -> int:
        """Count sophisticated/complex words in text"""
        sophisticated_patterns = [
            r'\w{8,}',  # Words with 8+ characters
            r'\w*tion\b', r'\w*sion\b',  # -tion, -sion endings
            r'\w*ment\b', r'\w*ness\b',  # -ment, -ness endings
            r'\w*ology\b', r'\w*graphy\b'  # -ology, -graphy endings
        ]
        
        count = 0
        for pattern in sophisticated_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            count += len(matches)
        
        return count

    def _calculate_syntactic_complexity(self, text: str) -> float:
        """Calculate syntactic complexity based on sentence structure"""
        try:
            # Count complex punctuation
            complex_punct = text.count(';') + text.count(':') + text.count('—')
            
            # Count subordinating conjunctions
            subordinating_words = ['because', 'although', 'while', 'whereas', 'since', 'unless']
            subordination_count = sum(text.lower().count(word) for word in subordinating_words)
            
            # Normalize by text length
            text_length = len(text.split())
            if text_length == 0:
                return 0.0
            
            syntactic_score = (complex_punct + subordination_count) / text_length
            
            return min(syntactic_score * 10, 1.0)  # Scale and cap at 1.0
            
        except Exception as e:
            logger.error(f"Syntactic complexity calculation failed: {e}")
            return 0.3

    async def calculate_readability(self, text: str) -> float:
        """Calculate readability score using multiple metrics"""
        try:
            # Flesch Reading Ease (simplified implementation)
            sentences = nltk.sent_tokenize(text)
            words = text.split()
            syllables = sum(self._count_syllables(word) for word in words)
            
            if len(sentences) == 0 or len(words) == 0:
                return 0.5
            
            avg_sentence_length = len(words) / len(sentences)
            avg_syllables_per_word = syllables / len(words)
            
            # Simplified Flesch formula
            flesch_score = 206.835 - (1.015 * avg_sentence_length) - (84.6 * avg_syllables_per_word)
            
            # Normalize to 0-1 scale (Flesch scores typically range from 0-100)
            normalized_score = max(0, min(flesch_score / 100, 1))
            
            return normalized_score
            
        except Exception as e:
            logger.error(f"Readability calculation failed: {e}")
            return 0.5

    def _count_syllables(self, word: str) -> int:
        """Count syllables in a word (simplified)"""
        word = word.lower()
        vowels = 'aeiouy'
        syllable_count = 0
        prev_was_vowel = False
        
        for char in word:
            is_vowel = char in vowels
            if is_vowel and not prev_was_vowel:
                syllable_count += 1
            prev_was_vowel = is_vowel
        
        # Handle silent 'e'
        if word.endswith('e') and syllable_count > 1:
            syllable_count -= 1
        
        return max(1, syllable_count)

    async def extract_key_topics(self, text: str) -> List[str]:
        """Extract key environmental topics from text"""
        try:
            environmental_keywords = {
                'climate_change': ['climate', 'global warming', 'greenhouse', 'carbon', 'emissions'],
                'biodiversity': ['biodiversity', 'species', 'ecosystem', 'habitat', 'wildlife'],
                'pollution': ['pollution', 'contamination', 'toxic', 'waste', 'smog'],
                'conservation': ['conservation', 'protection', 'preserve', 'sustainable', 'renewable'],
                'energy': ['energy', 'solar', 'wind', 'fossil', 'electricity', 'power'],
                'water': ['water', 'ocean', 'river', 'lake', 'aquatic', 'marine'],
                'forest': ['forest', 'tree', 'deforestation', 'logging', 'woodland'],
                'agriculture': ['agriculture', 'farming', 'crop', 'soil', 'pesticide']
            }
            
            text_lower = text.lower()
            detected_topics = []
            
            for topic, keywords in environmental_keywords.items():
                if any(keyword in text_lower for keyword in keywords):
                    detected_topics.append(topic)
            
            return detected_topics
            
        except Exception as e:
            logger.error(f"Topic extraction failed: {e}")
            return []

    async def extract_named_entities(self, text: str, language: str) -> List[Dict[str, Any]]:
        """Extract named entities from text"""
        try:
            entities = []
            
            # Use appropriate spaCy model
            nlp_model = None
            if language == 'english' and self.nlp_models.get('english'):
                nlp_model = self.nlp_models['english']
            elif self.nlp_models.get('multilingual'):
                nlp_model = self.nlp_models['multilingual']
            
            if nlp_model:
                doc = nlp_model(text[:1000])  # Limit text length
                
                for ent in doc.ents:
                    entities.append({
                        'text': ent.text,
                        'label': ent.label_,
                        'start': ent.start_char,
                        'end': ent.end_char,
                        'confidence': 0.8  # Default confidence
                    })
            
            return entities
            
        except Exception as e:
            logger.error(f"Named entity extraction failed: {e}")
            return []

    async def detect_educational_level(self, text: str) -> str:
        """Detect the educational level of the text"""
        try:
            text_lower = text.lower()
            level_scores = {}
            
            # Count indicators for each level
            for level, indicators in self.complexity_indicators.items():
                score = sum(1 for indicator in indicators if indicator in text_lower)
                level_scores[level] = score
            
            # Find the level with the highest score
            if level_scores:
                best_level = max(level_scores, key=level_scores.get)
                
                # If no clear winner, use complexity score
                if level_scores[best_level] == 0:
                    complexity = await self.calculate_complexity(text)
                    
                    for level, (min_comp, max_comp) in self.config['complexity_levels'].items():
                        if min_comp <= complexity < max_comp:
                            return level
                
                return best_level
            
            return 'middle_school'  # Default level
            
        except Exception as e:
            logger.error(f"Educational level detection failed: {e}")
            return 'middle_school'

    async def calculate_engagement_score(self, text: str) -> float:
        """Calculate engagement score based on text characteristics"""
        try:
            engagement_factors = []
            
            # Question presence (encourages interaction)
            question_count = text.count('?')
            question_factor = min(question_count / 5.0, 1.0)
            engagement_factors.append(question_factor)
            
            # Exclamation presence (shows enthusiasm)
            exclamation_count = text.count('!')
            exclamation_factor = min(exclamation_count / 3.0, 1.0)
            engagement_factors.append(exclamation_factor)
            
            # Action words presence
            action_words = ['discover', 'explore', 'learn', 'find', 'create', 'build', 'solve', 'help']
            action_count = sum(1 for word in action_words if word in text.lower())
            action_factor = min(action_count / 5.0, 1.0)
            engagement_factors.append(action_factor)
            
            # Personal pronouns (creates connection)
            personal_pronouns = ['you', 'your', 'we', 'our', 'us']
            pronoun_count = sum(text.lower().count(pronoun) for pronoun in personal_pronouns)
            pronoun_factor = min(pronoun_count / 10.0, 1.0)
            engagement_factors.append(pronoun_factor)
            
            # Sentiment positivity
            sentiment = await self.analyze_sentiment(text)
            sentiment_factor = sentiment.get('positive', 0.5)
            engagement_factors.append(sentiment_factor)
            
            # Calculate overall engagement score
            engagement_score = sum(engagement_factors) / len(engagement_factors)
            
            return engagement_score
            
        except Exception as e:
            logger.error(f"Engagement score calculation failed: {e}")
            return 0.5

    async def suggest_improvements(self, text: str, target_level: str = 'middle_school') -> List[ContentSuggestion]:
        """Suggest improvements for the content"""
        try:
            suggestions = []
            
            # Analyze current text
            analysis = await self.analyze_text(text)
            
            # Complexity suggestions
            if analysis.complexity > 0.8 and target_level in ['elementary', 'middle_school']:
                suggestions.append(ContentSuggestion(
                    type='simplify',
                    description='Consider simplifying complex sentences and vocabulary',
                    priority=4
                ))
            
            elif analysis.complexity < 0.3 and target_level in ['high_school', 'college']:
                suggestions.append(ContentSuggestion(
                    type='elaborate',
                    description='Add more detailed explanations and advanced concepts',
                    priority=3
                ))
            
            # Engagement suggestions
            if analysis.engagement_score < 0.5:
                suggestions.append(ContentSuggestion(
                    type='improve_engagement',
                    description='Add more questions, examples, and interactive elements',
                    priority=5
                ))
            
            # Length suggestions
            word_count = len(text.split())
            if word_count < 100:
                suggestions.append(ContentSuggestion(
                    type='elaborate',
                    description='Content is quite short, consider adding more examples and details',
                    priority=3
                ))
            
            elif word_count > 1000:
                suggestions.append(ContentSuggestion(
                    type='condense',
                    description='Content is quite long, consider breaking into smaller sections',
                    priority=2
                ))
            
            # Structure suggestions
            if '?' not in text:
                suggestions.append(ContentSuggestion(
                    type='add_questions',
                    description='Add questions to encourage student thinking and engagement',
                    priority=4
                ))
            
            return sorted(suggestions, key=lambda x: x.priority, reverse=True)
            
        except Exception as e:
            logger.error(f"Improvement suggestions failed: {e}")
            return []

    async def get_text_embeddings(self, text: str) -> np.ndarray:
        """Get text embeddings using multilingual BERT"""
        try:
            # Tokenize text
            inputs = self.tokenizer(
                text,
                return_tensors="pt",
                max_length=512,
                truncation=True,
                padding=True
            )
            
            # Move to device
            inputs = {k: v.to(self.device) for k, v in inputs.items()}
            
            # Get embeddings
            with torch.no_grad():
                outputs = self.embedding_model(**inputs)
                embeddings = outputs.last_hidden_state.mean(dim=1)  # Average pooling
            
            return embeddings.cpu().numpy().flatten()
            
        except Exception as e:
            logger.error(f"Text embedding failed: {e}")
            return np.zeros(768)  # Default BERT embedding size

    async def compare_texts(self, text1: str, text2: str) -> Dict[str, float]:
        """Compare two texts for similarity and differences"""
        try:
            # Get embeddings
            emb1 = await self.get_text_embeddings(text1)
            emb2 = await self.get_text_embeddings(text2)
            
            # Calculate cosine similarity
            cosine_sim = np.dot(emb1, emb2) / (np.linalg.norm(emb1) * np.linalg.norm(emb2))
            
            # Analyze both texts
            analysis1 = await self.analyze_text(text1)
            analysis2 = await self.analyze_text(text2)
            
            # Compare characteristics
            complexity_diff = abs(analysis1.complexity - analysis2.complexity)
            readability_diff = abs(analysis1.readability - analysis2.readability)
            engagement_diff = abs(analysis1.engagement_score - analysis2.engagement_score)
            
            return {
                'semantic_similarity': float(cosine_sim),
                'complexity_difference': complexity_diff,
                'readability_difference': readability_diff,
                'engagement_difference': engagement_diff,
                'overall_similarity': (float(cosine_sim) + (1 - complexity_diff) + (1 - readability_diff)) / 3
            }
            
        except Exception as e:
            logger.error(f"Text comparison failed: {e}")
            return {
                'semantic_similarity': 0.0,
                'complexity_difference': 1.0,
                'readability_difference': 1.0,
                'engagement_difference': 1.0,
                'overall_similarity': 0.0
            }

    def get_supported_languages(self) -> List[str]:
        """Get list of supported languages"""
        return self.config['supported_languages']

    def get_service_stats(self) -> Dict[str, Any]:
        """Get service statistics"""
        return {
            'supported_languages': len(self.config['supported_languages']),
            'loaded_models': len(self.nlp_models),
            'device': str(self.device),
            'max_text_length': self.config['max_text_length']
        }