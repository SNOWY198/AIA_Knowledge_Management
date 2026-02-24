"""
Telegram Bot Service for IntelliKnow KMS
"""
import logging
from typing import Optional, Dict, Any
import asyncio

from core.config import settings

logger = logging.getLogger(__name__)

# Try to import telegram bot
try:
    from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
    from telegram.ext import (
        Application, CommandHandler, MessageHandler, 
        CallbackQueryHandler, ContextTypes, filters
    )
    TELEGRAM_AVAILABLE = True
except ImportError:
    TELEGRAM_AVAILABLE = False
    logger.warning("python-telegram-bot not installed. Telegram integration will not be available.")


class TelegramService:
    """Telegram Bot service for handling messages"""
    
    def __init__(self):
        self.token = settings.TELEGRAM_BOT_TOKEN
        self.webhook_url = settings.TELEGRAM_WEBHOOK_URL
        self.application: Optional[Any] = None
        self.is_running = False
        self._query_handler = None
    
    def set_query_handler(self, handler_func):
        """Set the function to handle queries"""
        self._query_handler = handler_func
    
    async def initialize(self) -> bool:
        """Initialize the Telegram bot"""
        if not TELEGRAM_AVAILABLE:
            logger.error("python-telegram-bot not installed")
            return False
        
        if not self.token:
            logger.error("Telegram bot token not configured")
            return False
        
        try:
            self.application = Application.builder().token(self.token).build()
            
            # Add handlers
            self.application.add_handler(CommandHandler("start", self._start_command))
            self.application.add_handler(CommandHandler("help", self._help_command))
            self.application.add_handler(CommandHandler("status", self._status_command))
            self.application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self._handle_message))
            self.application.add_handler(CallbackQueryHandler(self._handle_callback))
            
            # Initialize
            await self.application.initialize()
            
            logger.info("Telegram bot initialized")
            return True
            
        except Exception as e:
            logger.error(f"Error initializing Telegram bot: {e}")
            return False
    
    async def start(self) -> bool:
        """Start the bot"""
        if not self.application:
            if not await self.initialize():
                return False
        
        try:
            if self.webhook_url:
                # Use webhook
                await self.application.start()
                await self.application.bot.set_webhook(self.webhook_url)
                logger.info(f"Telegram bot started with webhook: {self.webhook_url}")
            else:
                # Use polling
                await self.application.start()
                await self.application.updater.start_polling()
                logger.info("Telegram bot started with polling")
            
            self.is_running = True
            return True
            
        except Exception as e:
            logger.error(f"Error starting Telegram bot: {e}")
            return False
    
    async def stop(self):
        """Stop the bot"""
        if self.application:
            try:
                if self.webhook_url:
                    await self.application.bot.delete_webhook()
                await self.application.stop()
                self.is_running = False
                logger.info("Telegram bot stopped")
            except Exception as e:
                logger.error(f"Error stopping Telegram bot: {e}")
    
    async def process_update(self, update_data: Dict[str, Any]):
        """Process a webhook update"""
        if not self.application:
            logger.error("Telegram application not initialized")
            return
        
        try:
            update = Update.de_json(update_data, self.application.bot)
            await self.application.process_update(update)
        except Exception as e:
            logger.error(f"Error processing Telegram update: {e}")
    
    async def send_message(self, chat_id: int, text: str, 
                          reply_markup: Optional[Any] = None) -> bool:
        """Send a message to a chat"""
        if not self.application:
            return False
        
        try:
            await self.application.bot.send_message(
                chat_id=chat_id,
                text=text[:4096],  # Telegram message limit
                reply_markup=reply_markup,
                parse_mode='Markdown'
            )
            return True
        except Exception as e:
            logger.error(f"Error sending Telegram message: {e}")
            return False
    
    async def test_connection(self) -> Dict[str, Any]:
        """Test the bot connection"""
        if not TELEGRAM_AVAILABLE:
            return {'success': False, 'error': 'python-telegram-bot not installed'}
        
        if not self.token:
            return {'success': False, 'error': 'Bot token not configured'}
        
        try:
            from telegram import Bot
            bot = Bot(token=self.token)
            me = await bot.get_me()
            return {
                'success': True,
                'bot_name': me.first_name,
                'bot_username': me.username,
                'is_bot': me.is_bot
            }
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    # ============== Handlers ==============
    
    async def _start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /start command"""
        welcome_message = """
👋 欢迎使用 *IntelliKnow KMS* 智能知识管理系统！

我是您的企业知识助手，可以帮助您：
• 📚 查询公司政策与流程
• 👥 获取人力资源信息
• ⚖️ 了解法务合规要求
• 💰 查询财务相关规定
• 🔧 获取运营支持信息

直接输入您的问题，我会从知识库中为您找到答案。

可用命令：
/start - 开始对话
/help - 获取帮助
/status - 查看系统状态
        """
        await update.message.reply_text(welcome_message, parse_mode='Markdown')
    
    async def _help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /help command"""
        help_message = """
🤖 *IntelliKnow KMS 使用帮助*

*如何提问：*
直接输入您的问题，例如：
• "公司的年假政策是什么？"
• "如何申请报销？"
• "IT支持联系方式"

*提问技巧：*
• 使用清晰、具体的语言
• 包含关键词（如"政策"、"流程"、"申请"）
• 如果找不到答案，尝试不同的关键词

*隐私说明：*
您的查询将被记录用于改进服务质量，但不会与第三方共享。
        """
        await update.message.reply_text(help_message, parse_mode='Markdown')
    
    async def _status_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /status command"""
        from core.vector_store import vector_store
        
        doc_count = vector_store.get_document_count()
        
        status_message = f"""
📊 *系统状态*

✅ 知识库服务：在线
📚 知识库文档：{doc_count} 份
🤖 AI 服务：{'可用' if not settings.OPENAI_API_KEY else '模拟模式'}

如有问题，请联系 IT 支持团队。
        """
        await update.message.reply_text(status_message, parse_mode='Markdown')
    
    async def _handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle text messages"""
        if not update.message or not update.message.text:
            return
        
        query = update.message.text
        user_id = str(update.effective_user.id) if update.effective_user else None
        chat_id = update.effective_chat.id
        
        # Show typing indicator
        await context.bot.send_chat_action(chat_id=chat_id, action='typing')
        
        # Process query if handler is set
        if self._query_handler:
            try:
                result = await self._query_handler(query, 'telegram', user_id)
                
                # Format response
                response = result.get('response', '抱歉，处理您的请求时出现问题。')
                
                # Add source info
                sources = result.get('sources', [])
                if sources:
                    response += f"\n\n📚 *参考来源：* {len(sources)} 个相关文档"
                
                # Add confidence info
                classification = result.get('intent_classification', {})
                confidence = classification.get('confidence', 0)
                intent_name = classification.get('intent_space_name', '通用')
                
                if confidence > 0.7:
                    response += f"\n✅ 分类：{intent_name}（置信度：{confidence:.0%}）"
                
                await update.message.reply_text(response, parse_mode='Markdown')
                
            except Exception as e:
                logger.error(f"Error processing Telegram query: {e}")
                await update.message.reply_text(
                    "抱歉，处理您的请求时出现问题。请稍后重试。"
                )
        else:
            await update.message.reply_text(
                "系统正在初始化中，请稍后再试。"
            )
    
    async def _handle_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle callback queries"""
        query = update.callback_query
        await query.answer()
        
        # Handle different callback data
        if query.data == "feedback_helpful":
            await query.edit_message_text("感谢您的反馈！😊")
        elif query.data == "feedback_not_helpful":
            await query.edit_message_text("抱歉没有帮到您。请尝试用不同的方式提问，或联系人工支持。")


# Global service instance
telegram_service = TelegramService()
