"""
AI service for integrating with Ollama Qwen3:1.7b model.
Handles AI query processing, response generation, and caching.
"""

import httpx
import asyncio
import time
import hashlib
import structlog
from typing import Optional, Dict, Any, List
from datetime import datetime

from app.core.config import settings
from app.core.redis import get_redis, CacheKeys

logger = structlog.get_logger()


class AIService:
    """Service for AI model interactions."""
    
    def __init__(self):
        self.model = settings.OLLAMA_MODEL
        self.api_url = settings.OLLAMA_API_URL
        self.timeout = settings.OLLAMA_TIMEOUT
        self.max_retries = settings.OLLAMA_MAX_RETRIES
        self.redis = get_redis()
    
    async def generate_response(
        self, 
        query: str, 
        user_id: int, 
        conversation_id: Optional[int] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> Optional[Dict[str, Any]]:
        """Generate AI response for user query."""
        
        start_time = time.time()
        
        try:
            # Check cache first
            query_hash = hashlib.md5(query.encode()).hexdigest()
            cache_key = CacheKeys.ai_response_cache(query_hash)
            
            if settings.ENABLE_CACHING:
                cached_response = await self.redis.get(cache_key)
                if cached_response:
                    logger.info("AI response served from cache", user_id=user_id, query_hash=query_hash)
                    return {
                        **cached_response,
                        "cached": True,
                        "processing_time": int((time.time() - start_time) * 1000)
                    }
            
            # Prepare context for AI
            ai_context = await self._prepare_context(query, user_id, conversation_id, context)
            
            # Generate response from Ollama
            response_data = await self._call_ollama(query, ai_context)
            
            if not response_data:
                return None
            
            processing_time = int((time.time() - start_time) * 1000)
            
            result = {
                "content": response_data["response"],
                "model": self.model,
                "confidence": response_data.get("confidence", 85),
                "processing_time": processing_time,
                "cached": False,
                "context_used": bool(ai_context),
                "suggestions": response_data.get("suggestions", [])
            }
            
            # Cache the response
            if settings.ENABLE_CACHING:
                await self.redis.set(cache_key, result, expire=3600)  # Cache for 1 hour
            
            logger.info(
                "AI response generated", 
                user_id=user_id, 
                processing_time=processing_time,
                confidence=result["confidence"]
            )
            
            return result
            
        except Exception as e:
            logger.error(f"AI response generation failed: {e}")
            return None
    
    async def _call_ollama(self, query: str, context: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Make API call to Ollama."""
        
        for attempt in range(self.max_retries):
            try:
                # Prepare the prompt
                prompt = self._build_prompt(query, context)
                
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.post(
                        f"{self.api_url}/api/generate",
                        json={
                            "model": self.model,
                            "prompt": prompt,
                            "stream": False,
                            "options": {
                                "temperature": 0.7,
                                "top_p": 0.9,
                                "top_k": 40,
                                "num_predict": 500,
                                "stop": ["Human:", "Assistant:", "\n\nHuman:", "\n\nAssistant:"]
                            }
                        }
                    )
                    
                    if response.status_code == 200:
                        data = response.json()
                        
                        # Extract and clean the response
                        ai_response = data.get("response", "").strip()
                        
                        if ai_response:
                            return {
                                "response": ai_response,
                                "confidence": self._calculate_confidence(ai_response),
                                "suggestions": self._extract_suggestions(ai_response)
                            }
                    
                    logger.warning(f"Ollama API returned status {response.status_code}")
                    
            except httpx.TimeoutException:
                logger.warning(f"Ollama API timeout on attempt {attempt + 1}")
            except Exception as e:
                logger.error(f"Ollama API call failed on attempt {attempt + 1}: {e}")
            
            if attempt < self.max_retries - 1:
                await asyncio.sleep(2 ** attempt)  # Exponential backoff
        
        return None
    
    def _build_prompt(self, query: str, context: Optional[str] = None) -> str:
        """Build prompt for the AI model."""
        
        system_prompt = """You are a helpful AI customer support assistant. Your role is to:
1. Provide accurate and helpful responses to customer inquiries
2. Be polite, professional, and empathetic
3. If you don't know something, admit it and suggest contacting a human agent
4. Keep responses concise but informative
5. Focus on solving the customer's problem

Guidelines:
- Always be courteous and understanding
- Provide step-by-step solutions when applicable
- Ask clarifying questions if needed
- Escalate complex issues to human agents
- Never make promises about things you cannot control"""

        prompt_parts = [system_prompt]
        
        if context:
            prompt_parts.append(f"\nContext from previous conversation:\n{context}")
        
        prompt_parts.append(f"\nCustomer Query: {query}")
        prompt_parts.append("\nAssistant Response:")
        
        return "\n".join(prompt_parts)
    
    async def _prepare_context(
        self, 
        query: str, 
        user_id: int, 
        conversation_id: Optional[int], 
        additional_context: Optional[Dict[str, Any]]
    ) -> Optional[str]:
        """Prepare context for AI from conversation history and user data."""
        
        context_parts = []
        
        try:
            # Add conversation context if available
            if conversation_id:
                # Get recent messages from the conversation
                # This would typically query the database for recent messages
                # For now, we'll use a placeholder
                context_parts.append("Previous conversation context available")
            
            # Add user context
            if additional_context:
                if "user_type" in additional_context:
                    context_parts.append(f"User type: {additional_context['user_type']}")
                
                if "previous_issues" in additional_context:
                    context_parts.append(f"Previous issues: {additional_context['previous_issues']}")
            
            # Add query analysis context
            query_lower = query.lower()
            if any(word in query_lower for word in ["billing", "payment", "invoice", "charge"]):
                context_parts.append("This appears to be a billing-related inquiry")
            elif any(word in query_lower for word in ["technical", "error", "bug", "not working"]):
                context_parts.append("This appears to be a technical support inquiry")
            elif any(word in query_lower for word in ["account", "login", "password", "access"]):
                context_parts.append("This appears to be an account-related inquiry")
            
            return "\n".join(context_parts) if context_parts else None
            
        except Exception as e:
            logger.error(f"Failed to prepare AI context: {e}")
            return None
    
    def _calculate_confidence(self, response: str) -> int:
        """Calculate confidence score for AI response."""
        
        confidence = 85  # Base confidence
        
        # Adjust based on response characteristics
        if len(response) < 20:
            confidence -= 20  # Very short responses are less confident
        elif len(response) > 500:
            confidence -= 10  # Very long responses might be rambling
        
        # Check for uncertainty indicators
        uncertainty_phrases = [
            "i'm not sure", "i don't know", "maybe", "perhaps", 
            "it might be", "possibly", "i think", "could be"
        ]
        
        response_lower = response.lower()
        uncertainty_count = sum(1 for phrase in uncertainty_phrases if phrase in response_lower)
        confidence -= uncertainty_count * 15
        
        # Check for definitive language
        definitive_phrases = [
            "you need to", "the solution is", "here's how", "follow these steps",
            "the answer is", "this will", "you should"
        ]
        
        definitive_count = sum(1 for phrase in definitive_phrases if phrase in response_lower)
        confidence += definitive_count * 5
        
        # Ensure confidence is within bounds
        return max(10, min(100, confidence))
    
    def _extract_suggestions(self, response: str) -> List[str]:
        """Extract action suggestions from AI response."""
        
        suggestions = []
        
        # Look for numbered steps or bullet points
        lines = response.split('\n')
        for line in lines:
            line = line.strip()
            if line and (line.startswith(('1.', '2.', '3.', '4.', '5.')) or 
                        line.startswith(('•', '-', '*'))):
                # Clean up the suggestion
                suggestion = line[2:].strip() if line[1] == '.' else line[1:].strip()
                if suggestion and len(suggestion) > 10:
                    suggestions.append(suggestion)
        
        # If no structured suggestions found, look for imperative sentences
        if not suggestions:
            sentences = response.split('.')
            for sentence in sentences:
                sentence = sentence.strip()
                if sentence and (sentence.lower().startswith(('try', 'check', 'contact', 'visit', 
                                                             'click', 'go to', 'update', 'restart'))):
                    suggestions.append(sentence)
        
        return suggestions[:3]  # Return at most 3 suggestions
    
    async def get_suggested_responses(self, query: str, count: int = 3) -> List[str]:
        """Get suggested responses for agents."""
        
        try:
            # Build prompt for generating suggestions
            prompt = f"""Generate {count} brief, professional response suggestions for this customer query:

Query: {query}

Provide {count} different response options that an agent could use or modify:"""

            response_data = await self._call_ollama(prompt)
            
            if response_data and response_data.get("response"):
                # Parse suggestions from response
                suggestions = []
                lines = response_data["response"].split('\n')
                
                for line in lines:
                    line = line.strip()
                    if line and (line.startswith(('1.', '2.', '3.', '4.', '5.')) or 
                                line.startswith(('•', '-', '*'))):
                        suggestion = line[2:].strip() if line[1] == '.' else line[1:].strip()
                        if suggestion and len(suggestion) > 20:
                            suggestions.append(suggestion)
                
                return suggestions[:count]
            
            return []
            
        except Exception as e:
            logger.error(f"Failed to get suggested responses: {e}")
            return []
    
    async def analyze_sentiment(self, text: str) -> Dict[str, Any]:
        """Analyze sentiment of customer message."""
        
        try:
            prompt = f"""Analyze the sentiment and urgency of this customer message:

Message: {text}

Respond with just the sentiment (positive/neutral/negative) and urgency level (low/medium/high):"""

            response_data = await self._call_ollama(prompt)
            
            if response_data and response_data.get("response"):
                response_text = response_data["response"].lower()
                
                # Extract sentiment
                sentiment = "neutral"
                if "positive" in response_text:
                    sentiment = "positive"
                elif "negative" in response_text:
                    sentiment = "negative"
                
                # Extract urgency
                urgency = "medium"
                if "high" in response_text:
                    urgency = "high"
                elif "low" in response_text:
                    urgency = "low"
                
                return {
                    "sentiment": sentiment,
                    "urgency": urgency,
                    "confidence": response_data.get("confidence", 75)
                }
            
            # Fallback analysis
            text_lower = text.lower()
            
            # Simple sentiment analysis
            negative_words = ["angry", "frustrated", "terrible", "awful", "hate", "worst"]
            positive_words = ["great", "excellent", "wonderful", "amazing", "love", "perfect"]
            urgent_words = ["urgent", "immediately", "asap", "emergency", "critical", "now"]
            
            negative_count = sum(1 for word in negative_words if word in text_lower)
            positive_count = sum(1 for word in positive_words if word in text_lower)
            urgent_count = sum(1 for word in urgent_words if word in text_lower)
            
            if negative_count > positive_count:
                sentiment = "negative"
            elif positive_count > negative_count:
                sentiment = "positive"
            else:
                sentiment = "neutral"
            
            urgency = "high" if urgent_count > 0 else "medium"
            
            return {
                "sentiment": sentiment,
                "urgency": urgency,
                "confidence": 60
            }
            
        except Exception as e:
            logger.error(f"Sentiment analysis failed: {e}")
            return {
                "sentiment": "neutral",
                "urgency": "medium",
                "confidence": 50
            }
    
    async def health_check(self) -> bool:
        """Check if AI service is healthy."""
        
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.get(f"{self.api_url}/api/tags")
                return response.status_code == 200
                
        except Exception as e:
            logger.error(f"AI service health check failed: {e}")
            return False
