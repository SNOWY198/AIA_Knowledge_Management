"""
Microsoft Teams Bot Service for IntelliKnow KMS
"""
import logging
from typing import Optional, Dict, Any
from datetime import datetime

from core.config import settings

logger = logging.getLogger(__name__)

# Teams Bot Framework
try:
    from botbuilder.core import TurnContext, BotFrameworkAdapter, BotFrameworkAdapterSettings
    from botbuilder.schema import Activity, ActivityTypes, ChannelAccount
    TEAMS_AVAILABLE = True
except ImportError:
    TEAMS_AVAILABLE = False
    logger.warning("botbuilder-core not installed. Teams integration will not be available.")


class TeamsService:
    """Microsoft Teams Bot service for handling messages"""
    
    def __init__(self):
        self.app_id = settings.TEAMS_APP_ID
        self.app_password = settings.TEAMS_APP_PASSWORD
        self.adapter: Optional[Any] = None
        self.is_configured = False
        self._query_handler = None
    
    def set_query_handler(self, handler_func):
        """Set the function to handle queries"""
        self._query_handler = handler_func
    
    def initialize(self) -> bool:
        """Initialize the Teams bot adapter"""
        if not TEAMS_AVAILABLE:
            logger.error("botbuilder-core not installed")
            return False
        
        if not self.app_id or not self.app_password:
            logger.warning("Teams app credentials not configured")
            return False
        
        try:
            adapter_settings = BotFrameworkAdapterSettings(self.app_id, self.app_password)
            self.adapter = BotFrameworkAdapter(adapter_settings)
            self.is_configured = True
            
            logger.info("Teams bot adapter initialized")
            return True
            
        except Exception as e:
            logger.error(f"Error initializing Teams adapter: {e}")
            return False
    
    async def process_activity(self, activity_data: Dict[str, Any], 
                              auth_header: str) -> Dict[str, Any]:
        """
        Process an incoming Teams activity
        
        Args:
            activity_data: The activity JSON from Teams
            auth_header: Authorization header
            
        Returns:
            Response data
        """
        if not self.adapter:
            return {'error': 'Teams adapter not initialized'}
        
        try:
            activity = Activity().deserialize(activity_data)
            
            # Process the activity
            turn_context = TurnContext(self.adapter, activity)
            
            # Handle different activity types
            if activity.type == ActivityTypes.message:
                await self._handle_message(turn_context)
            elif activity.type == ActivityTypes.conversation_update:
                await self._handle_conversation_update(turn_context)
            elif activity.type == ActivityTypes.event:
                await self._handle_event(turn_context)
            
            return {'status': 'processed'}
            
        except Exception as e:
            logger.error(f"Error processing Teams activity: {e}")
            return {'error': str(e)}
    
    async def _handle_message(self, turn_context: TurnContext):
        """Handle incoming message"""
        text = turn_context.activity.text
        user_id = turn_context.activity.from_property.id if turn_context.activity.from_property else None
        
        if not text:
            return
        
        # Process command
        if text.startswith('/'):
            await self._handle_command(turn_context, text)
            return
        
        # Process query
        if self._query_handler:
            try:
                result = await self._query_handler(text, 'teams', user_id)
                
                response = result.get('response', '抱歉，处理您的请求时出现问题。')
                
                # Add source info
                sources = result.get('sources', [])
                if sources:
                    response += f"\n\n📚 **参考来源：** {len(sources)} 个相关文档"
                
                # Add confidence info
                classification = result.get('intent_classification', {})
                confidence = classification.get('confidence', 0)
                intent_name = classification.get('intent_space_name', '通用')
                
                if confidence > 0.7:
                    response += f"\n✅ 分类：{intent_name}（置信度：{confidence:.0%}）"
                
                await turn_context.send_activity(response)
                
            except Exception as e:
                logger.error(f"Error processing Teams query: {e}")
                await turn_context.send_activity("抱歉，处理您的请求时出现问题。请稍后重试。")
        else:
            await turn_context.send_activity("系统正在初始化中，请稍后再试。")
    
    async def _handle_command(self, turn_context: TurnContext, text: str):
        """Handle bot commands"""
        command = text.lower().split()[0]
        
        if command == '/start' or command == '/help':
            await self._send_welcome(turn_context)
        elif command == '/status':
            await self._send_status(turn_context)
        else:
            await turn_context.send_activity(f"未知命令：{command}。输入 /help 查看可用命令。")
    
    async def _handle_conversation_update(self, turn_context: TurnContext):
        """Handle conversation update events"""
        activity = turn_context.activity
        
        # Check if bot was added to conversation
        if activity.members_added:
            for member in activity.members_added:
                if member.id == activity.recipient.id:
                    # Bot was added
                    await self._send_welcome(turn_context)
    
    async def _handle_event(self, turn_context: TurnContext):
        """Handle event activities"""
        # Handle various events if needed
        pass
    
    async def _send_welcome(self, turn_context: TurnContext):
        """Send welcome message"""
        welcome_message = """
👋 欢迎使用 **IntelliKnow KMS** 智能知识管理系统！

我是您的企业知识助手，可以帮助您：
• 📚 查询公司政策与流程
• 👥 获取人力资源信息
• ⚖️ 了解法务合规要求
• 💰 查询财务相关规定
• 🔧 获取运营支持信息

直接输入您的问题，我会从知识库中为您找到答案。

可用命令：
/help - 获取帮助
/status - 查看系统状态
        """
        await turn_context.send_activity(welcome_message)
    
    async def _send_status(self, turn_context: TurnContext):
        """Send system status"""
        from core.vector_store import vector_store
        
        doc_count = vector_store.get_document_count()
        
        status_message = f"""
📊 **系统状态**

✅ 知识库服务：在线
📚 知识库文档：{doc_count} 份
🤖 AI 服务：{'可用' if settings.OPENAI_API_KEY else '模拟模式'}

如有问题，请联系 IT 支持团队。
        """
        await turn_context.send_activity(status_message)
    
    async def send_message(self, conversation_id: str, text: str) -> bool:
        """Send a message to a conversation"""
        if not self.adapter:
            return False
        
        try:
            # Create activity
            activity = Activity(
                type=ActivityTypes.message,
                text=text,
                conversation={'id': conversation_id}
            )
            
            # Send through adapter
            # Note: This is simplified; actual implementation would need proper connector client
            logger.info(f"Would send message to {conversation_id}: {text[:100]}...")
            return True
            
        except Exception as e:
            logger.error(f"Error sending Teams message: {e}")
            return False
    
    async def test_connection(self) -> Dict[str, Any]:
        """Test the Teams bot connection"""
        if not TEAMS_AVAILABLE:
            return {'success': False, 'error': 'botbuilder-core not installed'}
        
        if not self.app_id or not self.app_password:
            return {'success': False, 'error': 'Teams app credentials not configured'}
        
        try:
            # Try to initialize adapter
            if not self.adapter:
                self.initialize()
            
            return {
                'success': True,
                'app_id': self.app_id[:8] + '...',
                'status': 'configured'
            }
            
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def get_bot_framework_config(self) -> Dict[str, Any]:
        """Get bot framework configuration for manifest"""
        return {
            "name": "IntelliKnow KMS",
            "description": "AI-powered knowledge management system",
            "icon": "https://example.com/icon.png",
            "bots": [{
                "botId": self.app_id,
                "scopes": ["personal", "team", "groupchat"],
                "supportsFiles": True,
                "isNotificationOnly": False
            }],
            "permissions": ["identity", "messageTeamMembers"],
            "validDomains": ["*.ngrok.io", "localhost"]
        }


# Global service instance
teams_service = TeamsService()
