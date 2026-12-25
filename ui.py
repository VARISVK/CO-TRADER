import json

import time
import pathlib
from app_paths import resource_path
from production_config import get_logger
import tkinter as tk
import threading
import webbrowser

TRIGGER_FILE = pathlib.Path("trigger.json")
log = get_logger("popup-ui")

def open_learning_page(event_type):
    """Open learning page for SL or TP events"""
    if event_type == "SL":
        # Open Stop Loss learning page
        webbrowser.open(pathlib.Path(resource_path("sl_learning.html")).as_uri())
    elif event_type == "TP":
        # Open Take Profit learning page
        webbrowser.open(pathlib.Path(resource_path("tp_learning.html")).as_uri())

def show_popup(title, message, popup_type="default"):
    """Show a large custom popup window with different styles for SL/TP"""
    def create_popup():
        # Create main window
        popup = tk.Tk()
        popup.title(title)
        popup.geometry("500x400")  # Larger window
        popup.attributes('-topmost', True)
        
        # Different styles for SL vs TP
        if popup_type == "SL":
            # Stop Loss - Red warning style
            bg_color = '#dc3545'  # Red background
            title_color = 'white'
            message_color = 'white'
            button_color = '#8b0000'  # Dark red
            title_font = ('Arial', 28, 'bold')
            message_font = ('Arial', 16, 'bold')
        elif popup_type == "TP":
            # Take Profit - Green with warning message
            bg_color = '#28a745'  # Green background
            title_color = 'white'
            message_color = 'white'
            button_color = '#1e7e34'  # Dark green
            title_font = ('Arial', 28, 'bold')
            message_font = ('Arial', 16, 'bold')
        else:
            # Default style
            bg_color = '#2c3e50'
            title_color = '#e74c3c'
            message_color = '#ecf0f1'
            button_color = '#e74c3c'
            title_font = ('Arial', 18, 'bold')
            message_font = ('Arial', 14)
        
        popup.configure(bg=bg_color)
        
        # Center the window on screen
        popup.update_idletasks()
        x = (popup.winfo_screenwidth() // 2) - (500 // 2)
        y = (popup.winfo_screenheight() // 2) - (400 // 2)
        popup.geometry(f"500x400+{x}+{y}")
        
        # Create main frame
        main_frame = tk.Frame(popup, bg=bg_color, padx=30, pady=30)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Title label with larger font
        title_label = tk.Label(
            main_frame, 
            text=title, 
            font=title_font,
            fg=title_color,
            bg=bg_color
        )
        title_label.pack(pady=(0, 30))
        
        # Message label with larger font
        message_label = tk.Label(
            main_frame, 
            text=message, 
            font=message_font,
            fg=message_color,
            bg=bg_color,
            wraplength=450,
            justify=tk.CENTER
        )
        message_label.pack(pady=(0, 30))
        
        # Time label
        from datetime import datetime
        time_str = datetime.now().strftime("%H:%M:%S")
        time_label = tk.Label(
            main_frame, 
            text=f"Triggered at: {time_str}", 
            font=('Arial', 12),
            fg='#95a5a6',
            bg=bg_color
        )
        time_label.pack(pady=(0, 30))
        
        # Action buttons frame
        buttons_frame = tk.Frame(main_frame, bg=bg_color)
        buttons_frame.pack(pady=(0, 20))
        
        # Learning button (different for SL vs TP)
        if popup_type == "SL":
            learn_button = tk.Button(
                buttons_frame,
                text="Learn Why You Lost",
                font=('Arial', 12, 'bold'),
                bg='#ff6b6b',  # Light red
                fg='white',
                command=lambda: open_learning_page("SL"),
                width=15,
                height=2
            )
        elif popup_type == "TP":
            learn_button = tk.Button(
                buttons_frame,
                text="Learn Why It Worked",
                font=('Arial', 12, 'bold'),
                bg='#51cf66',  # Light green
                fg='white',
                command=lambda: open_learning_page("TP"),
                width=15,
                height=2
            )
        else:
            learn_button = None
            
        if learn_button:
            learn_button.pack(side=tk.LEFT, padx=(0, 10))
        
        # Close button
        close_button = tk.Button(
            buttons_frame,
            text="Close",
            font=('Arial', 12, 'bold'),
            bg=button_color,
            fg='white',
            command=popup.destroy,
            width=12,
            height=2
        )
        close_button.pack(side=tk.LEFT)
        
        # Auto-close after 12 seconds
        popup.after(12000, popup.destroy)
        
        # Start the popup
        popup.mainloop()
    
    # Run popup in a separate thread to avoid blocking
    thread = threading.Thread(target=create_popup)
    thread.daemon = True
    thread.start()

def monitor_trigger():
    log.info("Monitoring trigger.json for LIVE events only...")
    last_event = None
    last_timestamp = None
    
    while True:
        if TRIGGER_FILE.exists():
            try:
                # Check file modification time to ensure it's a fresh event
                file_mtime = TRIGGER_FILE.stat().st_mtime
                current_time = time.time()
                
                # Only process events that are less than 30 seconds old
                if current_time - file_mtime < 30:
                    data = json.loads(TRIGGER_FILE.read_text())
                    event = data.get("event")
                    event_timestamp = data.get("timestamp", file_mtime)
                    
                    # Only process if this is a new event (different timestamp)
                    if event and event_timestamp != last_timestamp:
                        log.info(f"LIVE trigger detected: {event}")
                        if event == "TAKE_PROFIT" or event == "TP":
                            show_popup("💰 TAKE PROFIT!", "Don't be greedy.", popup_type="TP")
                        elif event == "STOP_LOSS" or event == "SL":
                            show_popup("🛑 STOP LOSS!", "Control your emotions. Don't over-trade!", popup_type="SL")
                        
                        last_event = event
                        last_timestamp = event_timestamp
                else:
                    log.debug("Ignoring old trigger file (age: %.1fs)", current_time - file_mtime)
                    
            except Exception as e:
                log.warning(f"Error reading trigger file: {e}")
        time.sleep(1)  # Check more frequently for live events

if __name__ == "__main__":
    monitor_trigger()
