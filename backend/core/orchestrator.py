"""
Orchestrator module for query intent classification and routing
"""
import os
import json
import logging
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from datetime import datetime

from core.config import settings
from core.vector_store import vector_store

logger = logging.getLogger(__name__)


@dataclass
class ClassificationResult:
    """Result of intent classification"""
    intent_space_id: Optional[str]
    intent_space_name: Optional[str]
    confidence: float
    method: str  # 'ai', 'keyword', 'fallback'
    reasoning: Optional[str] = None


class IntentClassifier:
    """AI-powered intent classifier"""
    
    def __init__(self):
        self.api_key = settings.OPENAI_API_KEY
        self.confidence_threshold = settings.INTENT_CONFIDENCE_THRESHOLD
        self._use_mock = not self.api_key
        
        if not self._use_mock:
            try:
                from openai import OpenAI
                self.client = OpenAI(api_key=self.api_key)
                logger.info("OpenAI intent classifier initialized")
            except Exception as e:
                logger.warning(f"Failed to initialize OpenAI client: {e}")
                self._use_mock = True
    
    def classify(self, query: str, intent_spaces: List[Dict[str, Any]]) -> ClassificationResult:
        """
        Classify query intent using AI
        
        Args:
            query: User query
            intent_spaces: List of available intent spaces
            
        Returns:
            ClassificationResult with intent and confidence
        """
        if not intent_spaces:
            return ClassificationResult(
                intent_space_id=None,
                intent_space_name="通用",
                confidence=0.0,
                method="fallback",
                reasoning="No intent spaces configured"
            )
        
        # Try keyword matching first
        keyword_result = self._keyword_classify(query, intent_spaces)
        if keyword_result and keyword_result.confidence >= self.confidence_threshold:
            return keyword_result
        
        # Use AI classification
        if not self._use_mock:
            ai_result = self._ai_classify(query, intent_spaces)
            if ai_result.confidence >= self.confidence_threshold:
                return ai_result
        
        # Return best result or fallback
        best_result = keyword_result or (ai_result if not self._use_mock else None)
        
        if best_result and best_result.confidence >= 0.3:
            return best_result
        
        # Fallback to general
        return ClassificationResult(
            intent_space_id=None,
            intent_space_name="通用",
            confidence=0.0,
            method="fallback",
            reasoning="Could not confidently classify intent"
        )
    
    def _keyword_classify(self, query: str, intent_spaces: List[Dict[str, Any]]) -> Optional[ClassificationResult]:
        """Classify based on keywords"""
        query_lower = query.lower()
        best_match = None
        best_score = 0.0
        
        for space in intent_spaces:
            keywords = space.get('keywords', [])
            if not keywords:
                continue
            
            # Count matching keywords
            matches = sum(1 for kw in keywords if kw.lower() in query_lower)
            
            if matches > 0:
                # Calculate score based on matches and keyword coverage
                score = min(matches / len(keywords) * 2, 1.0)  # Cap at 1.0
                
                if score > best_score:
                    best_score = score
                    best_match = space
        
        if best_match:
            return ClassificationResult(
                intent_space_id=best_match['id'],
                intent_space_name=best_match['name'],
                confidence=best_score,
                method="keyword",
                reasoning=f"Matched keywords in intent space"
            )
        
        return None
    
    def _ai_classify(self, query: str, intent_spaces: List[Dict[str, Any]]) -> ClassificationResult:
        """Classify using OpenAI API"""
        try:
            # Build prompt
            spaces_text = "\n".join([
                f"{i+1}. {space['name']}: {space.get('description', 'No description')}"
                for i, space in enumerate(intent_spaces)
            ])
            
            prompt = f"""You are an intent classification system for a knowledge management system.

Available intent spaces:
{spaces_text}

User query: "{query}"

Classify this query into one of the intent spaces above. Respond with ONLY a JSON object in this exact format:
{{
    "intent_space_name": "name of the intent space",
    "confidence": 0.85,
    "reasoning": "brief explanation of why this intent was chosen"
}}

Confidence should be between 0 and 1. If the query doesn't clearly match any intent space, use "通用" (general) with low confidence."""

            response = self.client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=[
                    {"role": "system", "content": "You are an intent classification assistant."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=200
            )
            
            content = response.choices[0].message.content.strip()
            
            # Extract JSON from response
            try:
                result = json.loads(content)
            except json.JSONDecodeError:
                # Try to extract JSON from markdown code block
                import re
                json_match = re.search(r'```json\s*(.*?)\s*```', content, re.DOTALL)
                if json_match:
                    result = json.loads(json_match.group(1))
                else:
                    raise
            
            intent_name = result.get('intent_space_name', '通用')
            confidence = result.get('confidence', 0.0)
            
            # Find matching intent space
            intent_space_id = None
            for space in intent_spaces:
                if space['name'] == intent_name:
                    intent_space_id = space['id']
                    break
            
            return ClassificationResult(
                intent_space_id=intent_space_id,
                intent_space_name=intent_name,
                confidence=confidence,
                method="ai",
                reasoning=result.get('reasoning')
            )
            
        except Exception as e:
            logger.error(f"AI classification error: {e}")
            return ClassificationResult(
                intent_space_id=None,
                intent_space_name="通用",
                confidence=0.0,
                method="fallback",
                reasoning=f"AI classification failed: {str(e)}"
            )


class ResponseGenerator:
    """Generate responses based on retrieved knowledge"""
    
    def __init__(self):
        self.api_key = settings.OPENAI_API_KEY
        self._use_mock = not self.api_key
        
        if not self._use_mock:
            try:
                from openai import OpenAI
                self.client = OpenAI(api_key=self.api_key)
                logger.info("OpenAI response generator initialized")
            except Exception as e:
                logger.warning(f"Failed to initialize OpenAI client: {e}")
                self._use_mock = True
    
    def generate_response(self, query: str, context: List[Dict[str, Any]], 
                         intent_space: Optional[str] = None) -> str:
        """
        Generate a response based on retrieved context
        
        Args:
            query: User query
            context: Retrieved document chunks with metadata
            intent_space: Classified intent space
            
        Returns:
            Generated response
        """
        if not context:
            return self._generate_no_match_response(query)
        
        if self._use_mock:
            return self._generate_mock_response(query, context, intent_space)
        
        try:
            # Build context text
            context_text = "\n\n".join([
                f"[Source {i+1}]\n{item['text'][:1000]}"
                for i, item in enumerate(context[:5])
            ])
            
            intent_hint = f"The query is related to {intent_space}. " if intent_space else ""
            
            prompt = f"""You are a helpful knowledge management assistant. Answer the user's question based on the provided context.

Context:
{context_text}

User Question: {query}

{intent_hint}Provide a clear, concise answer. If the context doesn't fully answer the question, acknowledge this. Include references to the sources used.

Format your response in a clear, professional manner suitable for a business knowledge management system."""

            response = self.client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=[
                    {"role": "system", "content": "You are a helpful knowledge management assistant."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=1000
            )
            
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            logger.error(f"Response generation error: {e}")
            return self._generate_mock_response(query, context, intent_space)
    
    def _generate_no_match_response(self, query: str) -> str:
        """Generate response when no relevant documents found"""
        return f"""抱歉，我在知识库中没有找到与"{query}"相关的信息。

建议您：
1. 尝试使用不同的关键词重新查询
2. 联系相关部门获取更多信息
3. 管理员可以上传相关文档到知识库

如果您需要紧急帮助，请联系人力资源或IT支持部门。"""
    
    def _generate_mock_response(self, query: str, context: List[Dict[str, Any]], 
                               intent_space: Optional[str] = None) -> str:
        """Generate a mock response for testing without API"""
        intent_text = f"【{intent_space}】" if intent_space else ""
        
        response_parts = [
            f"{intent_text}根据知识库中的信息，以下是对您问题的回答：\n"
        ]
        
        for i, item in enumerate(context[:3], 1):
            text = item['text'][:300] + "..." if len(item['text']) > 300 else item['text']
            response_parts.append(f"\n{i}. {text}")
        
        response_parts.append(f"\n\n如需更详细的信息，请参考上述来源文档或联系相关部门。")
        
        return "\n".join(response_parts)


class Orchestrator:
    """
    Main orchestrator that coordinates query classification, 
    retrieval, and response generation
    """
    
    def __init__(self):
        self.classifier = IntentClassifier()
        self.response_generator = ResponseGenerator()
    
    def process_query(self, query: str, intent_spaces: List[Dict[str, Any]], 
                     source: str = "api", user_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Process a complete query through the pipeline
        
        Args:
            query: User query
            intent_spaces: Available intent spaces
            source: Query source (telegram, teams, web, api)
            user_id: Optional user identifier
            
        Returns:
            Dict with response, classification, and sources
        """
        import time
        start_time = time.time()
        
        # Step 1: Classify intent
        classification = self.classifier.classify(query, intent_spaces)
        
        # Step 2: Retrieve relevant documents
        filter_doc_ids = None
        if classification.intent_space_id:
            # Filter by intent space if available
            # This would require storing intent_space_id with documents
            pass
        
        retrieved_docs = vector_store.search(query, top_k=settings.TOP_K_RESULTS, 
                                            filter_doc_ids=filter_doc_ids)
        
        # Step 3: Generate response
        response_text = self.response_generator.generate_response(
            query, retrieved_docs, classification.intent_space_name
        )
        
        response_time_ms = int((time.time() - start_time) * 1000)
        
        return {
            'query': query,
            'response': response_text,
            'intent_classification': {
                'intent_space_id': classification.intent_space_id,
                'intent_space_name': classification.intent_space_name,
                'confidence': classification.confidence,
                'method': classification.method
            },
            'sources': [
                {
                    'doc_id': doc['doc_id'],
                    'text': doc['text'][:200] + "..." if len(doc['text']) > 200 else doc['text'],
                    'score': doc['score'],
                    'metadata': doc['metadata']
                }
                for doc in retrieved_docs
            ],
            'response_time_ms': response_time_ms,
            'source': source,
            'user_id': user_id
        }


# Global orchestrator instance
orchestrator = Orchestrator()
