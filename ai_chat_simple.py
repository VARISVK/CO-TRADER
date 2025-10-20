#!/usr/bin/env python3
"""
Simple AI Chat Window - Clean & Functional
- Basic input field that actually works
- Real AI integration
- No complex styling that breaks
"""

import tkinter as tk
from tkinter import scrolledtext, messagebox
import threading
import logging
from typing import Dict, Optional
from gemini_ai_integration import GeminiAIIntegration
from trade_summary_generator import TradeSummaryGenerator

# Setup logging
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("ai-chat-simple")

class SimpleAIChat:
    def __init__(self, parent, session_id="default"):
        self.parent = parent
        self.session_id = session_id
        self.gemini_ai = GeminiAIIntegration()
        self.summary_generator = TradeSummaryGenerator()
        
        # Create popup window
        self.window = tk.Toplevel(parent)
        self.window.title("AI Trading Assistant")
        self.window.geometry("600x500")
        self.window.configure(bg="white")
        
        # Make it modal
        self.window.transient(parent)
        self.window.grab_set()
        
        # Load trade summary
        self.trade_summary = self.load_trade_summary()
        
        # Create simple interface
        self.create_simple_interface()
        
        # Add welcome message
        self.add_message("AI", "Hello! I can help analyze your trading performance.")
        if self.trade_summary:
            self.add_message("System", f"Loaded: {self.trade_summary['total_trades']} trades, {self.trade_summary['total_profit']} USDT profit")
        else:
            self.add_message("System", "No trading data found. Please load your data first.")

        # If API key missing, show a single clear instruction and disable sending
        if not self.gemini_ai.api_key:
            self.add_message("AI", "❌ Gemini is not configured. Add GEMINI_API_KEY=YOUR_KEY to .env, then restart.")
            # Keep UI usable but guide the user

    def create_simple_interface(self):
        """Create a simple, working interface"""
        
        # Title
        title = tk.Label(
            self.window,
            text="AI Trading Assistant",
            font=("Arial", 16, "bold"),
            bg="white",
            fg="blue"
        )
        title.pack(pady=10)
        
        # Chat Display (Simple)
        chat_frame = tk.Frame(self.window, bg="white")
        chat_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        self.chat_display = scrolledtext.ScrolledText(
            chat_frame,
            height=15,
            font=("Arial", 10),
            bg="white",
            fg="black",
            wrap=tk.WORD,
            state=tk.DISABLED
        )
        self.chat_display.pack(fill="both", expand=True)
        
        # Input Area (SIMPLE - This will work!)
        input_frame = tk.Frame(self.window, bg="white")
        input_frame.pack(fill="x", padx=10, pady=5)
        
        # Input label
        input_label = tk.Label(
            input_frame,
            text="Ask your question:",
            font=("Arial", 10, "bold"),
            bg="white",
            fg="black"
        )
        input_label.pack(anchor="w")
        
        # Input field (SIMPLE)
        self.user_input = tk.Entry(
            input_frame,
            font=("Arial", 12),
            bg="white",
            fg="black",
            relief="solid",
            borderwidth=1,
            width=50
        )
        self.user_input.pack(fill="x", pady=5)
        self.user_input.bind("<Return>", self.send_message)
        self.user_input.focus_set()  # Set focus immediately
        
        # Send button (SIMPLE)
        send_btn = tk.Button(
            input_frame,
            text="Send",
            font=("Arial", 10, "bold"),
            bg="green",
            fg="white",
            command=self.send_message,
            width=10
        )
        send_btn.pack(pady=5)

    def load_trade_summary(self) -> Optional[Dict]:
        """Load trade summary from database"""
        try:
            summary = self.summary_generator.get_summary(self.session_id)
            return summary if summary else None
        except Exception as e:
            log.error(f"Failed to load trade summary: {e}")
            return None

    def add_message(self, sender: str, message: str):
        """Add message to chat display"""
        self.chat_display.config(state=tk.NORMAL)
        self.chat_display.insert(tk.END, f"{sender}: {message}\n\n")
        self.chat_display.see(tk.END)
        self.chat_display.config(state=tk.DISABLED)

    def send_message(self, event=None):
        """Handle message sending"""
        msg = self.user_input.get().strip()
        if not msg:
            return

        if not self.trade_summary:
            self.add_message("System", "No trading data available. Please load your data first.")
            return

        self.add_message("You", msg)
        self.user_input.delete(0, tk.END)

        # Process AI request
        thread = threading.Thread(
            target=self._process_ai_request,
            args=(msg, "custom"),
            daemon=True
        )
        thread.start()


    def _process_ai_request(self, question: str, question_type: str):
        """Process AI request in separate thread"""
        try:
            # Only custom questions now
            response = self.gemini_ai.ask_custom_question(question, self.trade_summary)
            
            # Update UI in main thread
            self.window.after(0, self._display_ai_response, response)
            
        except Exception as e:
            log.error(f"AI request failed: {e}")
            self.window.after(0, self._display_ai_response, f"Error: {str(e)}")
    
    def _display_ai_response(self, response: str):
        """Display AI response"""
        self.add_message("AI", response)

def main():
    """Test the simple AI chat"""
    root = tk.Tk()
    root.withdraw()
    
    # Create test session
    generator = TradeSummaryGenerator()
    sample_trades = [
        {"pnl": 10.5, "timestamp": "2024-01-01"},
        {"pnl": -5.2, "timestamp": "2024-01-02"},
        {"pnl": 15.8, "timestamp": "2024-01-03"},
        {"pnl": -2.1, "timestamp": "2024-01-04"},
        {"pnl": 8.3, "timestamp": "2024-01-05"}
    ]
    generator.generate_summary_from_trades(sample_trades, "test_session")
    
    # Open chat window
    chat = SimpleAIChat(root, "test_session")
    root.mainloop()

if __name__ == "__main__":
    main()
