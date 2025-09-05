import os
import json
import customtkinter as ctk
from tkinter import messagebox, scrolledtext, simpledialog
from datetime import datetime, timedelta, date
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import matplotlib.patches as patches
import numpy as np
from PIL import Image, ImageTk
import threading
from dotenv import load_dotenv
import os

# Load environment variables from .env
load_dotenv()

try:
    from openai import AzureOpenAI
    AZURE_SDK_AVAILABLE = True
except ImportError:
    AZURE_SDK_AVAILABLE = False

# Set appearance mode and color theme
ctk.set_appearance_mode("dark")  # Modes: "System", "Dark", "Light"
ctk.set_default_color_theme("blue")  # Themes: "blue", "green", "dark-blue"

# ===== Modern Color Schemes =====
DARK_THEME = {
    "bg": "#1a1a1a",
    "card_bg": "#2b2b2b",
    "header_bg": "#0066cc",
    "accent": "#0099ff",
    "text": "#ffffff",
    "text_secondary": "#cccccc",
    "success": "#00cc66",
    "warning": "#ff9933",
    "error": "#ff4444",
    "border": "#404040",
    "hover": "#333333",
    "gradient_start": "#0066cc",
    "gradient_end": "#0099ff"
}

LIGHT_THEME = {
    "bg": "#f5f5f5",
    "card_bg": "#ffffff",
    "header_bg": "#0066cc",
    "accent": "#0066cc",
    "text": "#333333",
    "text_secondary": "#666666",
    "success": "#00aa55",
    "warning": "#ff8800",
    "error": "#dd3333",
    "border": "#e0e0e0",
    "hover": "#f0f0f0",
    "gradient_start": "#0066cc",
    "gradient_end": "#4d8cff"
}

# ===== Configuration =====
SD_CARD_PATH = "F:/"
CHAT_HISTORY_DIR = "chat_sessions"
os.makedirs(CHAT_HISTORY_DIR, exist_ok=True)

# Azure OpenAI credentials
AZURE_OPENAI_API_KEY = os.getenv("AZURE_OPENAI_KEY")
AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT")
AZURE_OPENAI_DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME")
AZURE_OPENAI_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION")

# Tap colors for charts
TAP_COLORS = {
    "Kitchen": "#4CAF50",    # Green
    "Bathroom": "#2196F3",   # Blue
    "Basin": "#FFC107",      # Amber
    "Balcony": "#E91E63",    # Pink
    "Garden": "#9C27B0",     # Purple
    "Laundry": "#FF5722"     # Deep Orange
}

FALLBACK_PALETTE = [
    '#4a90e2', '#28a745', '#fd7e14', '#6610f2', 
    '#20c997', '#e83e8c', '#6c757d', '#17a2b8'
]

class ModernButton(ctk.CTkButton):
    """Enhanced button with hover animations"""
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.bind("<Enter>", self.on_enter)
        self.bind("<Leave>", self.on_leave)
        
    def on_enter(self, event):
        self.configure(cursor="hand2")
        
    def on_leave(self, event):
        self.configure(cursor="")

class ModernCard(ctk.CTkFrame):
    """Modern card component with shadow effect"""
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.configure(
            corner_radius=15,
            border_width=1,
            border_color=("#e0e0e0", "#404040")
        )

class LoadingSpinner(ctk.CTkFrame):
    """Loading spinner for async operations"""
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.configure(fg_color="transparent")
        
        self.spinner_label = ctk.CTkLabel(
            self, 
            text="⏳ Processing...", 
            font=ctk.CTkFont(size=14)
        )
        self.spinner_label.pack(pady=20)
        
    def start(self):
        self.pack(fill="both", expand=True)
        
    def stop(self):
        self.pack_forget()

class ModernWaterUsageApp:
    def __init__(self, root):
        self.root = root
        self.root.title("💧 Smart Water Usage Tracker")
        
        # Enable window controls and start in fullscreen - FIXED
        self.root.resizable(True, True)
        
        # Force fullscreen on startup - FIXED
        self.root.after(100, self.set_fullscreen)  # Delay to ensure proper initialization
        
        # Initialize theme
        self.is_dark_mode = True
        self.current_theme = DARK_THEME
        
        # Data attributes
        self.data = pd.DataFrame()
        self.filtered_data = pd.DataFrame()
        self.current_session_file = None
        self.loading_spinner = None
        
        # Build modern UI
        self.setup_modern_ui()
        
        # Apply initial theme
        self.apply_theme()
        
        # Load initial data if available
        self.auto_load_recent_data()
    
    def set_fullscreen(self):
        """Set window to fullscreen - FIXED"""
        try:
            # Try different methods for fullscreen
            self.root.state('zoomed')  # Windows fullscreen
        except:
            try:
                self.root.attributes('-zoomed', True)  # Alternative method
            except:
                # Fallback: maximize window
                self.root.geometry(f"{self.root.winfo_screenwidth()}x{self.root.winfo_screenheight()}+0+0")
    
    def auto_load_recent_data(self):
        """Automatically load recent data if SD card is available"""
        try:
            if os.path.exists(SD_CARD_PATH):
                csv_files = [f for f in os.listdir(SD_CARD_PATH) 
                           if f.lower().endswith(".csv")]
                if csv_files:
                    # Auto-load in background thread
                    threading.Thread(
                        target=self.background_load_data, 
                        daemon=True
                    ).start()
        except Exception as e:
            print(f"Auto-load failed: {e}")
    
    def background_load_data(self):
        """Load data in background thread"""
        try:
            self.root.after(0, self.show_loading, "Loading recent data...")
            self.read_sd_card_silent()
            self.root.after(0, self.hide_loading)
        except Exception as e:
            self.root.after(0, self.hide_loading)
            print(f"Background load error: {e}")
    
    def show_loading(self, message="Loading..."):
        """Show loading spinner"""
        if not self.loading_spinner:
            self.loading_spinner = LoadingSpinner(self.main_container)
        self.loading_spinner.spinner_label.configure(text=message)
        self.loading_spinner.start()
    
    def hide_loading(self):
        """Hide loading spinner"""
        if self.loading_spinner:
            self.loading_spinner.stop()
    
    def toggle_theme(self):
        """Toggle between dark and light mode with smooth transition"""
        self.is_dark_mode = not self.is_dark_mode
        
        if self.is_dark_mode:
            ctk.set_appearance_mode("dark")
            self.current_theme = DARK_THEME
            self.theme_btn.configure(text="☀️ Light Mode")
        else:
            ctk.set_appearance_mode("light") 
            self.current_theme = LIGHT_THEME
            self.theme_btn.configure(text="🌙 Dark Mode")
        
        self.apply_theme()
        
        # Show transition feedback
        self.show_notification("Theme switched successfully!")
    
    def show_notification(self, message, duration=2000):
        """Show temporary notification"""
        notification = ctk.CTkLabel(
            self.header_frame,
            text=f"✓ {message}",
            font=ctk.CTkFont(size=12),
            text_color=("#00cc66", "#00aa55")
        )
        notification.pack(side="right", padx=20)
        
        # Auto-remove after duration
        self.root.after(duration, notification.destroy)
    
    def apply_theme(self):
        """Apply current theme to all components"""
        # Update matplotlib theme
        if self.is_dark_mode:
            plt.style.use('dark_background')
        else:
            plt.style.use('default')
        
        # Refresh charts if data exists
        if not self.filtered_data.empty:
            self.generate_reports()
    
    def setup_modern_ui(self):
        """Setup the complete modern UI"""
        # Main container with padding
        self.main_container = ctk.CTkFrame(self.root, corner_radius=0)
        self.main_container.pack(fill="both", expand=True, padx=0, pady=0)
        
        # Modern header with gradient effect
        self.setup_header()
        
        # Modern tabview with enhanced styling
        self.setup_tabview()
        
        # Setup individual tabs
        self.setup_modern_summary_tab()
        self.setup_modern_assistant_tab()
        
        # Setup status bar
        self.setup_status_bar()
    
    def setup_header(self):
        """Setup modern header with gradient background"""
        self.header_frame = ctk.CTkFrame(
            self.main_container, 
            height=90,
            corner_radius=0,
            fg_color=("#0066cc", "#004499")
        )
        self.header_frame.pack(fill="x", padx=0, pady=0)
        self.header_frame.pack_propagate(False)
        
        # Header content container
        header_content = ctk.CTkFrame(self.header_frame, fg_color="transparent")
        header_content.pack(fill="both", expand=True, padx=30, pady=15)
        
        # Left side - Title and subtitle
        title_container = ctk.CTkFrame(header_content, fg_color="transparent")
        title_container.pack(side="left", fill="y")
        
        self.title_label = ctk.CTkLabel(
            title_container,
            text="💧 Smart Water Usage Tracker",
            font=ctk.CTkFont(size=32, weight="bold"),
            text_color="white"
        )
        self.title_label.pack(anchor="w")
        
        self.subtitle_label = ctk.CTkLabel(
            title_container,
            text="Water Management System",
            font=ctk.CTkFont(size=14),
            text_color=("#cccccc", "#e0e0e0")
        )
        self.subtitle_label.pack(anchor="w")
        
        # Right side - Controls (removed exit button)
        controls_container = ctk.CTkFrame(header_content, fg_color="transparent")
        controls_container.pack(side="right", fill="y")
        
        # Theme toggle button
        self.theme_btn = ModernButton(
            controls_container,
            text="☀️ Light Mode",
            command=self.toggle_theme,
            width=140,
            height=45,
            corner_radius=25,
            fg_color=("white", "#333333"),
            text_color=("#0066cc", "white"),
            hover_color=("#f0f0f0", "#444444"),
            font=ctk.CTkFont(size=13, weight="bold")
        )
        self.theme_btn.pack(side="right", padx=10)
    
    def setup_tabview(self):
        """Setup modern tabview with enhanced styling"""
        self.tabview = ctk.CTkTabview(
            self.main_container,
            corner_radius=15,
            border_width=2,
            segmented_button_fg_color=("#0066cc", "#004499"),
            segmented_button_selected_color=("#0088ff", "#0066cc"),
            segmented_button_selected_hover_color=("#0099ff", "#0077cc"),
            text_color=("white", "white"),
            text_color_disabled=("#888888", "#666666")
        )
        self.tabview.pack(fill="both", expand=True, padx=20, pady=(10, 20))
        
        # Create enhanced tabs
        self.summary_tab = self.tabview.add("📊 Usage Dashboard")
        self.assistant_tab = self.tabview.add("🤖 Smart Assistant")
    
    def setup_modern_summary_tab(self):
        """Setup enhanced summary tab with modern dashboard"""
        # Main container with responsive layout
        content_frame = ctk.CTkFrame(self.summary_tab, fg_color="transparent")
        content_frame.pack(fill="both", expand=True, padx=15, pady=15)
        
        # Left control panel with modern cards
        self.left_panel = ctk.CTkScrollableFrame(
            content_frame,
            width=380,
            corner_radius=15,
            label_text="🎛️ Control Center",
            label_font=ctk.CTkFont(size=16, weight="bold")
        )
        self.left_panel.pack(side="left", fill="y", padx=(0, 15))
        
        # Right visualization panel with enhanced layout
        self.right_panel = ctk.CTkFrame(
            content_frame,
            corner_radius=15
        )
        self.right_panel.pack(side="right", fill="both", expand=True)
        
        # Setup enhanced control panel and visualization
        self.setup_enhanced_control_panel()
        self.setup_enhanced_visualization_panel()
    
    def setup_enhanced_control_panel(self):
        """Setup enhanced control panel with modern cards"""
        # Filters Card
        self.setup_filters_card()
        
        # Actions Card
        self.setup_actions_card()
        
        # Report Card
        self.setup_report_card()
    
    def setup_filters_card(self):
        """Setup enhanced filters card"""
        filters_card = ModernCard(self.left_panel)
        filters_card.pack(fill="x", padx=10, pady=(10, 15))
        
        filters_label = ctk.CTkLabel(
            filters_card,
            text="🗂️ Data Filters",
            font=ctk.CTkFont(size=16, weight="bold")
        )
        filters_label.pack(pady=(15, 10))
        
        # Filters container
        dropdown_frame = ctk.CTkFrame(filters_card, fg_color="transparent")
        dropdown_frame.pack(fill="x", padx=15, pady=(0, 15))
        
        # Enhanced dropdowns with modern styling
        filter_configs = [
            ("Month", "month_var", "month_cb", 
             [datetime(2000, m, 1).strftime('%B') for m in range(1,13)]),
            ("Year", "year_var", "year_cb", 
             [str(y) for y in range(datetime.now().year - 5, datetime.now().year + 2)]),
            ("Sensor", "sensor_var", "sensor_cb", ['All Sensors'])
        ]
        
        for label, var_name, cb_name, values in filter_configs:
            # Label
            filter_label = ctk.CTkLabel(
                dropdown_frame, 
                text=f"{label}:", 
                font=ctk.CTkFont(size=12, weight="bold"),
                anchor="w"
            )
            filter_label.pack(fill="x", pady=(5, 2))
            
            # Variable and Combobox
            setattr(self, var_name, ctk.StringVar())
            combobox = ctk.CTkComboBox(
                dropdown_frame,
                variable=getattr(self, var_name),
                values=values,
                state="readonly",
                corner_radius=10,
                dropdown_hover_color=("#0088ff", "#0066cc"),
                button_hover_color=("#0088ff", "#0066cc")
            )
            combobox.pack(fill="x", pady=(0, 10))
            setattr(self, cb_name, combobox)
        
        # Set default sensor selection
        self.sensor_cb.set('All Sensors')
    
    def setup_actions_card(self):
        """Setup enhanced actions card"""
        actions_card = ModernCard(self.left_panel)
        actions_card.pack(fill="x", padx=10, pady=(0, 15))
        
        actions_label = ctk.CTkLabel(
            actions_card,
            text="⚡ Quick Actions",
            font=ctk.CTkFont(size=16, weight="bold")
        )
        actions_label.pack(pady=(15, 10))
        
        # Actions grid
        actions_grid = ctk.CTkFrame(actions_card, fg_color="transparent")
        actions_grid.pack(fill="x", padx=15, pady=(0, 15))
        
        # Modern button configurations
        btn_config = {
            "height": 50,
            "corner_radius": 12,
            "font": ctk.CTkFont(size=13, weight="bold")
        }
        
        # Action buttons with enhanced styling
        buttons_data = [
            ("📅 Today", self.filter_today, "#0066cc", "#0088ff", 0, 0),
            ("📊 Weekly ▼", self.show_week_menu, "#0066cc", "#0088ff", 0, 1),
            ("📆 Last Month", self.filter_last_month, "#0066cc", "#0088ff", 1, 0),
            ("💾 Read SD Card", self.read_sd_card, "#00aa55", "#00cc66", 1, 1),
            ("✅ Apply Filter", self.filter_by_selection, "#ff8800", "#ff9933", 2, None)
        ]
        
        for text, command, fg_color, hover_color, row, col in buttons_data:
            btn = ModernButton(
                actions_grid,
                text=text,
                command=command,
                fg_color=fg_color,
                hover_color=hover_color,
                **btn_config
            )
            
            if col is None:  # Span both columns
                btn.grid(row=row, column=0, columnspan=2, 
                        padx=5, pady=5, sticky="ew")
            else:
                btn.grid(row=row, column=col, padx=5, pady=5, sticky="ew")
        
        # Configure grid weights
        actions_grid.columnconfigure(0, weight=1)
        actions_grid.columnconfigure(1, weight=1)
    
    def setup_report_card(self):
        """Setup enhanced report card"""
        report_card = ModernCard(self.left_panel)
        report_card.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        
        report_label = ctk.CTkLabel(
            report_card,
            text="📋 Usage Report", 
            font=ctk.CTkFont(size=16, weight="bold")
        )
        report_label.pack(pady=(15, 10))
        
        # Enhanced text widget with modern styling
        self.report_text = ctk.CTkTextbox(
            report_card,
            corner_radius=10,
            font=ctk.CTkFont("JetBrains Mono", 11),
            wrap="word",
            scrollbar_button_color=("#0066cc", "#0088ff"),
            scrollbar_button_hover_color=("#0088ff", "#0099ff")
        )
        self.report_text.pack(fill="both", expand=True, padx=15, pady=(0, 15))
    
    def setup_enhanced_visualization_panel(self):
        """Setup enhanced visualization panel with FIXED mouse wheel scrollbar support"""
        # Header with controls
        viz_header_frame = ctk.CTkFrame(self.right_panel, fg_color="transparent", height=60)
        viz_header_frame.pack(fill="x", padx=15, pady=(20, 10))
        viz_header_frame.pack_propagate(False)
        
        viz_header = ctk.CTkLabel(
            viz_header_frame,
            text="📈 Visual Analytics Dashboard",
            font=ctk.CTkFont(size=20, weight="bold"),
            anchor="w"
        )
        viz_header.pack(side="left", fill="y")
        
        # Create main container for charts with scrollbars
        self.chart_container = ctk.CTkFrame(self.right_panel, corner_radius=10)
        self.chart_container.pack(fill="both", expand=True, padx=15, pady=(0, 15))
        
        # Create canvas with scrollbars
        self.chart_canvas = ctk.CTkCanvas(self.chart_container, highlightthickness=0)
        
        # Vertical scrollbar - FIXED
        self.v_scrollbar = ctk.CTkScrollbar(
            self.chart_container,
            orientation="vertical",
            command=self.chart_canvas.yview,
            button_color=("#0066cc", "#0088ff"),
            button_hover_color=("#0088ff", "#0099ff")
        )
        
        # Horizontal scrollbar - FIXED
        self.h_scrollbar = ctk.CTkScrollbar(
            self.chart_container,
            orientation="horizontal", 
            command=self.chart_canvas.xview,
            button_color=("#0066cc", "#0088ff"),
            button_hover_color=("#0088ff", "#0099ff")
        )
        
        self.chart_canvas.configure(
            yscrollcommand=self.v_scrollbar.set,
            xscrollcommand=self.h_scrollbar.set
        )
        
        # Pack scrollbars and canvas - FIXED
        self.v_scrollbar.pack(side="right", fill="y")
        self.h_scrollbar.pack(side="bottom", fill="x")
        self.chart_canvas.pack(side="left", fill="both", expand=True)
        
        # Create scrollable frame inside canvas
        self.chart_frame = ctk.CTkFrame(self.chart_canvas, fg_color="transparent")
        self.chart_window = self.chart_canvas.create_window((0, 0), window=self.chart_frame, anchor="nw")
        
        # Bind events for scrolling including mouse wheel support - FIXED
        self.chart_frame.bind("<Configure>", self.on_frame_configure)
        self.chart_canvas.bind("<Configure>", self.on_canvas_configure)
        
        # FIXED: Add comprehensive mouse wheel support
        self.bind_mousewheel_to_widget(self.chart_canvas)
        self.bind_mousewheel_to_widget(self.chart_container)
        self.bind_mousewheel_to_widget(self.chart_frame)
        self.bind_mousewheel_to_widget(self.right_panel)
    
    def bind_mousewheel_to_widget(self, widget):
        """Bind mouse wheel events to a widget - FIXED"""
        # Windows and MacOS
        widget.bind("<MouseWheel>", self.on_mousewheel)
        # Linux
        widget.bind("<Button-4>", self.on_mousewheel)
        widget.bind("<Button-5>", self.on_mousewheel)
        # Also bind to focus events for better wheel handling
        widget.bind("<Enter>", lambda e: widget.focus_set())
    
    def on_mousewheel(self, event):
        """Handle mouse wheel scrolling - FIXED"""
        # Determine scroll direction and amount
        if event.num == 4 or event.delta > 0:
            delta = -1
        elif event.num == 5 or event.delta < 0:
            delta = 1
        else:
            # For Windows, event.delta is typically 120 or -120
            delta = -int(event.delta / 120) if hasattr(event, 'delta') else 0
        
        # Check if we can scroll
        try:
            # Get current scroll position
            top, bottom = self.chart_canvas.yview()
            
            # Only scroll if there's content to scroll
            if (delta < 0 and top > 0) or (delta > 0 and bottom < 1):
                self.chart_canvas.yview_scroll(delta, "units")
        except:
            # Fallback: just try to scroll
            try:
                self.chart_canvas.yview_scroll(delta, "units")
            except:
                pass
    
    def on_frame_configure(self, event):
        """Update scroll region when frame changes - FIXED"""
        # Update the scroll region to encompass the inner frame
        self.chart_canvas.configure(scrollregion=self.chart_canvas.bbox("all"))
        
        # Also update the canvas window size if needed
        canvas_width = self.chart_canvas.winfo_width()
        if canvas_width > 1:  # Make sure canvas is properly sized
            self.chart_canvas.itemconfig(self.chart_window, width=canvas_width)
    
    def on_canvas_configure(self, event):
        """Update canvas window size - FIXED"""
        # Update the inner frame's width to match the canvas
        canvas_width = event.width
        if canvas_width > 1:
            self.chart_canvas.itemconfig(self.chart_window, width=canvas_width)
    
    def setup_modern_assistant_tab(self):
        """Setup enhanced AI assistant tab"""
        assistant_container = ctk.CTkFrame(self.assistant_tab, fg_color="transparent")
        assistant_container.pack(fill="both", expand=True, padx=15, pady=15)
        
        # Left chat history panel with modern styling
        self.setup_chat_history_panel(assistant_container)
        
        # Right chat interface with enhanced features
        self.setup_chat_interface_panel(assistant_container)
    
    def setup_chat_history_panel(self, parent):
        """Setup modern chat history panel"""
        self.chat_left_panel = ModernCard(parent, width=300)
        self.chat_left_panel.pack(side="left", fill="y", padx=(0, 15))
        self.chat_left_panel.pack_propagate(False)
        
        # Header
        chat_history_header = ctk.CTkFrame(
            self.chat_left_panel,
            height=60,
            corner_radius=10,
            fg_color=("#0066cc", "#004499")
        )
        chat_history_header.pack(fill="x", padx=15, pady=(15, 10))
        chat_history_header.pack_propagate(False)
        
        ctk.CTkLabel(
            chat_history_header,
            text="💬 Chat Sessions",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color="white"
        ).pack(expand=True)
        
        # Chat sessions list
        self.chat_sessions_frame = ctk.CTkScrollableFrame(
            self.chat_left_panel,
            corner_radius=10
        )
        self.chat_sessions_frame.pack(
            fill="both", expand=True, 
            padx=15, pady=(0, 15)
        )
        
        # Action buttons
        self.setup_chat_action_buttons()
        
        # Load existing chat sessions
        self.load_chat_sessions_modern()
    
    def setup_chat_action_buttons(self):
        """Setup chat action buttons"""
        btn_frame = ctk.CTkFrame(self.chat_left_panel, fg_color="transparent")
        btn_frame.pack(fill="x", padx=15, pady=(0, 15))
        
        new_chat_btn = ModernButton(
            btn_frame,
            text="➕ New Chat",
            command=self.start_new_chat,
            height=45,
            corner_radius=12,
            fg_color="#00aa55",
            hover_color="#00cc66",
            font=ctk.CTkFont(size=13, weight="bold")
        )
        new_chat_btn.pack(fill="x", pady=(0, 10))
        
        delete_chat_btn = ModernButton(
            btn_frame,
            text="🗑️ Delete Chat",
            command=self.delete_selected_chat,
            height=45,
            corner_radius=12,
            fg_color="#dd3333",
            hover_color="#ff4444",
            font=ctk.CTkFont(size=13, weight="bold")
        )
        delete_chat_btn.pack(fill="x")
    
    def setup_chat_interface_panel(self, parent):
        """Setup enhanced chat interface"""
        self.chat_right_panel = ModernCard(parent)
        self.chat_right_panel.pack(side="right", fill="both", expand=True)
        
        # Chat header with status
        self.setup_chat_header()
        
        # Chat display with modern styling
        self.setup_chat_display()
        
        # Enhanced input section
        self.setup_chat_input()
    
    def setup_chat_header(self):
        """Setup chat interface header"""
        chat_header = ctk.CTkFrame(
            self.chat_right_panel,
            height=80,
            corner_radius=15,
            fg_color=("#0066cc", "#004499")
        )
        chat_header.pack(fill="x")
        chat_header.pack_propagate(False)
        
        header_content = ctk.CTkFrame(chat_header, fg_color="transparent")
        header_content.pack(fill="both", expand=True, padx=20, pady=15)
        
        # Title and status
        title_frame = ctk.CTkFrame(header_content, fg_color="transparent")
        title_frame.pack(side="left", fill="y")
        
        ctk.CTkLabel(
            title_frame,
            text="🤖 AI Water Usage Assistant",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color="white",
            anchor="w"
        ).pack(anchor="w")
        
        self.chat_status_label = ctk.CTkLabel(
            title_frame,
            text="Ready to help with water usage analysis",
            font=ctk.CTkFont(size=12),
            text_color=("#cccccc", "#e0e0e0"),
            anchor="w"
        )
        self.chat_status_label.pack(anchor="w")
        
        # Clear chat button
        clear_btn = ModernButton(
            header_content,
            text="🧹 Clear",
            command=self.clear_current_chat,
            width=80,
            height=35,
            corner_radius=10,
            fg_color=("white", "#333333"),
            text_color=("#0066cc", "white"),
            hover_color=("#f0f0f0", "#444444")
        )
        clear_btn.pack(side="right")
    
    def setup_chat_display(self):
        """Setup enhanced chat display"""
        self.chat_display = ctk.CTkTextbox(
            self.chat_right_panel,
            corner_radius=0,
            font=ctk.CTkFont(size=12),
            wrap="word",
            state="disabled",
            scrollbar_button_color=("#0066cc", "#0088ff"),
            scrollbar_button_hover_color=("#0088ff", "#0099ff")
        )
        self.chat_display.pack(fill="both", expand=True, padx=15, pady=15)
    
    def setup_chat_input(self):
        """Setup enhanced chat input section"""
        input_frame = ctk.CTkFrame(self.chat_right_panel, fg_color="transparent")
        input_frame.pack(fill="x", padx=15, pady=(0, 15))
        
        input_container = ModernCard(input_frame)
        input_container.pack(fill="x")
        
        # Input field with modern styling
        self.chat_entry = ctk.CTkEntry(
            input_container,
            placeholder_text="Ask me about your water usage... (e.g., 'Show me today's usage')",
            font=ctk.CTkFont(size=12),
            height=50,
            corner_radius=12,
            border_width=2,
            border_color=("#0066cc", "#0088ff")
        )
        self.chat_entry.pack(side="left", fill="x", expand=True, 
                           padx=(15, 10), pady=15)
        self.chat_entry.bind("<Return>", self.handle_chat_query)
        self.chat_entry.bind("<KeyRelease>", self.on_chat_typing)
        
        # Send button with modern styling
        send_btn = ModernButton(
            input_container,
            text="💬 Send",
            command=self.handle_chat_query,
            width=120,
            height=50,
            corner_radius=12,
            fg_color="#0066cc",
            hover_color="#0088ff",
            font=ctk.CTkFont(size=13, weight="bold")
        )
        send_btn.pack(side="right", padx=(0, 15), pady=15)
        
        # Suggested questions
        self.setup_suggested_questions(input_frame)
    
    def setup_suggested_questions(self, parent):
        """Setup suggested questions for better UX"""
        suggestions_frame = ctk.CTkFrame(parent, fg_color="transparent")
        suggestions_frame.pack(fill="x", pady=(10, 0))
        
        ctk.CTkLabel(
            suggestions_frame,
            text="💡 Try asking:",
            font=ctk.CTkFont(size=11, weight="bold"),
            anchor="w"
        ).pack(anchor="w", pady=(0, 5))
        
        suggestions = [
            "What's my total usage this month?",
            "Which tap uses the most water?",
            "Show me yesterday's consumption",
            "Compare this week vs last week"
        ]
        
        for suggestion in suggestions:
            suggestion_btn = ctk.CTkButton(
                suggestions_frame,
                text=suggestion,
                command=lambda s=suggestion: self.use_suggestion(s),
                height=25,
                corner_radius=15,
                fg_color="transparent",
                text_color=("#0066cc", "#0088ff"),
                hover_color=("#f0f0f0", "#333333"),
                font=ctk.CTkFont(size=10)
            )
            suggestion_btn.pack(side="left", padx=(0, 10), pady=2)
    
    def setup_status_bar(self):
        """Setup modern status bar"""
        self.status_bar = ctk.CTkFrame(
            self.main_container,
            height=30,
            corner_radius=0,
            fg_color=("#f0f0f0", "#2b2b2b")
        )
        self.status_bar.pack(fill="x", side="bottom")
        self.status_bar.pack_propagate(False)
        
        # Status information
        status_content = ctk.CTkFrame(self.status_bar, fg_color="transparent")
        status_content.pack(fill="both", expand=True, padx=10)
        
        self.status_label = ctk.CTkLabel(
            status_content,
            text="Ready",
            font=ctk.CTkFont(size=10),
            anchor="w"
        )
        self.status_label.pack(side="left", fill="y")
        
        # Data status
        self.data_status_label = ctk.CTkLabel(
            status_content,
            text="No data loaded",
            font=ctk.CTkFont(size=10),
            anchor="e"
        )
        self.data_status_label.pack(side="right", fill="y")
    
    # ============ Enhanced Data Functions ============
    
    def read_sd_card(self):
        """Enhanced SD card reading with progress feedback"""
        self.show_loading("Reading SD card...")
        self.update_status("Reading SD card data...")
        
        try:
            threading.Thread(
                target=self._read_sd_card_thread,
                daemon=True
            ).start()
        except Exception as e:
            self.hide_loading()
            messagebox.showerror("Error", f"Failed to start SD card reading: {e}")
    
    def _read_sd_card_thread(self):
        """Thread function for reading SD card"""
        try:
            success = self.read_sd_card_silent()
            if success:
                self.root.after(0, lambda: self._on_sd_read_success())
            else:
                self.root.after(0, lambda: self._on_sd_read_error("No data found"))
        except Exception as e:
            self.root.after(0, lambda: self._on_sd_read_error(str(e)))
    
    def _on_sd_read_success(self):
        """Handle successful SD card read"""
        self.hide_loading()
        self.update_status("SD card data loaded successfully")
        # Show success message
        messagebox.showinfo("Success", "SD card data loaded successfully!")
        self.show_notification("SD card data loaded!")
        self.update_data_status()
    
    def _on_sd_read_error(self, error_msg):
        """Handle SD card read error"""
        self.hide_loading()
        self.update_status("Failed to read SD card")
        messagebox.showerror("Error", f"SD card reading failed: {error_msg}")
    
    def read_sd_card_silent(self):
        """Silent SD card reading for background operations"""
        if not os.path.exists(SD_CARD_PATH):
            return False
            
        csv_files = [f for f in os.listdir(SD_CARD_PATH) 
                    if f.lower().endswith(".csv")]
        if not csv_files:
            return False
            
        new_data = []
        for file in csv_files:
            path = os.path.join(SD_CARD_PATH, file)
            try:
                df = pd.read_csv(path, sep=None, engine="python")
                if 'Date' not in df.columns or 'Usage (Liters)' not in df.columns:
                    continue
                    
                df['Date'] = pd.to_datetime(df['Date'], format="%d-%m-%Y", errors='coerce')
                df = df.dropna(subset=['Date'])
                df['Month'] = df['Date'].dt.month_name()
                df['Year'] = df['Date'].dt.year
                df['Day'] = df['Date'].dt.day_name()
                df['Usage (Liters)'] = pd.to_numeric(
                    df['Usage (Liters)'], errors='coerce'
                ).fillna(0)
                
                if 'Sensor Name' not in df.columns:
                    base = os.path.splitext(file)[0]
                    df['Sensor Name'] = base
                    
                new_data.append(df)
            except Exception as e:
                print(f"Failed to load {file}: {e}")
                continue
        
        if new_data:
            self.data = pd.concat(new_data, ignore_index=True)
            self.data['Date'] = pd.to_datetime(self.data['Date'])
            self.populate_filter_dropdowns()
            self.filter_all_data()
            return True
        
        return False
    
    def populate_filter_dropdowns(self):
        """Enhanced dropdown population"""
        if self.data.empty:
            return
            
        months = sorted(
            self.data['Month'].dropna().unique(),
            key=lambda x: datetime.strptime(x, '%B').month
        )
        years = sorted(self.data['Year'].dropna().unique())
        sensors = sorted(self.data['Sensor Name'].dropna().unique())
        
        # Update dropdown values
        self.month_cb.configure(values=months)
        self.year_cb.configure(values=[str(y) for y in years])
        self.sensor_cb.configure(values=['All Sensors'] + list(sensors))
        
        # Set default values to most recent data
        try:
            last_date = self.data['Date'].max()
            self.month_var.set(last_date.strftime('%B'))
            self.year_var.set(str(last_date.year))
            self.sensor_var.set('All Sensors')
        except Exception:
            pass
    
    def update_data_status(self):
        """Update data status in status bar"""
        if self.data.empty:
            status = "No data loaded"
        else:
            rows = len(self.data)
            date_range = f"{self.data['Date'].min().strftime('%Y-%m-%d')} to {self.data['Date'].max().strftime('%Y-%m-%d')}"
            status = f"{rows} records | {date_range}"
        
        self.data_status_label.configure(text=status)
    
    def update_status(self, message):
        """Update status bar message"""
        self.status_label.configure(text=message)
        self.root.update_idletasks()
    
    # ============ Filter Functions ============
    
    def filter_today(self):
        """Filter data for today with enhanced feedback"""
        self.update_status("Filtering today's data...")
        
        today = datetime.today().date()
        df = self.data.copy()
        df['Date'] = pd.to_datetime(df['Date']).dt.date
        
        if self.sensor_var.get() and self.sensor_var.get() != 'All Sensors':
            df = df[df['Sensor Name'] == self.sensor_var.get()]
            
        self.filtered_data = df[df['Date'] == today]
        self.generate_reports()
        
        count = len(self.filtered_data)
        self.update_status(f"Showing today's data ({count} records)")
    
    def show_week_menu(self):
        """Enhanced week selection with modern dialog"""
        week_dialog = ctk.CTkToplevel(self.root)
        week_dialog.title("Select Week")
        week_dialog.geometry("350x450")
        week_dialog.transient(self.root)
        week_dialog.grab_set()
        
        # Center the dialog
        self.center_dialog(week_dialog, 350, 450)
        
        # Get month/year
        if not self.month_var.get() or not self.year_var.get():
            cur_date = datetime.now()
            month = cur_date.strftime('%B')
            year = str(cur_date.year)
        else:
            month = self.month_var.get()
            year = self.year_var.get()
        
        m_num = datetime.strptime(month, '%B').month
        y_num = int(year)
        
        # Generate weeks
        if m_num == 12:
            next_month_first = date(y_num + 1, 1, 1)
        else:
            next_month_first = date(y_num, m_num + 1, 1)
        last_day = next_month_first - timedelta(days=1)
        num_days = last_day.day
        
        weeks = [
            ("Week 1", 1, min(7, num_days)),
            ("Week 2", 8, min(14, num_days)),
            ("Week 3", 15, min(21, num_days)),
            ("Week 4", 22, min(28, num_days)),
        ]
        if num_days >= 29:
            weeks.append(("Week 5", 29, num_days))
        
        # Dialog content
        header_frame = ctk.CTkFrame(
            week_dialog,
            height=60,
            corner_radius=10,
            fg_color=("#0066cc", "#004499")
        )
        header_frame.pack(fill="x", padx=15, pady=(15, 10))
        header_frame.pack_propagate(False)
        
        ctk.CTkLabel(
            header_frame,
            text=f"📅 Select Week - {month} {year}",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color="white"
        ).pack(expand=True)
        
        # Week buttons
        for i, (label, start_day, end_day) in enumerate(weeks):
            week_btn = ModernButton(
                week_dialog,
                text=f"{label} – {start_day} to {end_day}",
                command=lambda s=start_day, e=end_day, m=m_num, y=y_num: 
                    self._apply_week_selection_and_close((label, s, e), m, y, week_dialog),
                width=300,
                height=45,
                corner_radius=10,
                fg_color="#0066cc",
                hover_color="#0088ff"
            )
            week_btn.pack(pady=8, padx=15)
        
        # Cancel button
        cancel_btn = ModernButton(
            week_dialog,
            text="❌ Cancel",
            command=week_dialog.destroy,
            width=300,
            height=35,
            corner_radius=10,
            fg_color="#666666",
            hover_color="#777777"
        )
        cancel_btn.pack(pady=(20, 15), padx=15)
    
    def center_dialog(self, dialog, width, height):
        """Center dialog on parent window"""
        dialog.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() // 2) - (width // 2)
        y = self.root.winfo_y() + (self.root.winfo_height() // 2) - (height // 2)
        dialog.geometry(f"{width}x{height}+{x}+{y}")
    
    def _apply_week_selection_and_close(self, selected_week, month_num, year_num, dialog):
        """Apply week selection and close dialog"""
        dialog.destroy()
        self._apply_week_selection(selected_week, month_num, year_num)
    
    def _apply_week_selection(self, selected_week, month_num, year_num):
        """Apply week selection filter"""
        start_day = selected_week[1]
        end_day = selected_week[2]
        start_date = date(year_num, month_num, start_day)
        end_date = date(year_num, month_num, end_day)
        
        df = self.data.copy()
        df['Date'] = pd.to_datetime(df['Date']).dt.date
        week_df = df[(df['Date'] >= start_date) & (df['Date'] <= end_date)]
        
        if self.sensor_var.get() and self.sensor_var.get() != 'All Sensors':
            week_df = week_df[week_df['Sensor Name'] == self.sensor_var.get()]
        
        self.filtered_data = week_df
        self.generate_reports()
        
        week_name = selected_week[0]
        count = len(self.filtered_data)
        self.update_status(f"Showing {week_name} data ({count} records)")
    
    def filter_last_month(self):
        """Filter last month's data"""
        self.update_status("Filtering last month's data...")
        
        cur_m, cur_y = self._get_selected_month_year()
        if cur_m == 1:
            m = 12
            y = cur_y - 1
        else:
            m = cur_m - 1
            y = cur_y
        
        df = self.data.copy()
        df['Date'] = pd.to_datetime(df['Date'])
        month_mask = (df['Date'].dt.month == m) & (df['Date'].dt.year == y)
        
        if self.sensor_var.get() and self.sensor_var.get() != 'All Sensors':
            df = df[df['Sensor Name'] == self.sensor_var.get()]
            
        self.filtered_data = df[month_mask]
        self.generate_reports()
        
        month_name = datetime(y, m, 1).strftime('%B %Y')
        count = len(self.filtered_data)
        self.update_status(f"Showing {month_name} data ({count} records)")
    
    def _get_selected_month_year(self):
        """Get selected month and year"""
        if self.month_var.get() and self.year_var.get():
            m = datetime.strptime(self.month_var.get(), '%B').month
            y = int(self.year_var.get())
            return m, y
        if not self.data.empty:
            last_date = pd.to_datetime(self.data['Date']).max()
            return int(last_date.month), int(last_date.year)
        now = datetime.now()
        return int(now.month), int(now.year)
    
    def filter_all_data(self):
        """Show all data"""
        self.filtered_data = self.data.copy()
        self.generate_reports()
        count = len(self.filtered_data)
        self.update_status(f"Showing all data ({count} records)")
    
    def filter_by_selection(self):
        """Apply custom filter selection"""
        try:
            month = self.month_var.get()
            year = self.year_var.get()
            sensor = self.sensor_var.get()
            
            if not month or not year:
                messagebox.showwarning(
                    "Missing Selection", 
                    "Please select both month and year."
                )
                return
            
            month_number = datetime.strptime(month, '%B').month
            year = int(year)
            
            if self.data.empty:
                messagebox.showinfo("No Data", "No data loaded to filter.")
                return
            
            self.update_status("Applying custom filter...")
            
            df = self.data[
                (self.data['Date'].dt.month == month_number) & 
                (self.data['Date'].dt.year == year)
            ]
            
            if sensor and sensor != 'All Sensors':
                df = df[df['Sensor Name'] == sensor]
            
            self.filtered_data = df
            self.generate_reports()
            
            filter_desc = f"{month} {year}"
            if sensor != 'All Sensors':
                filter_desc += f" - {sensor}"
            count = len(self.filtered_data)
            self.update_status(f"Custom filter applied: {filter_desc} ({count} records)")
            
        except Exception as e:
            messagebox.showerror("Filter Error", f"Error during filtering:\n{e}")
            self.update_status("Filter error occurred")
    
    # ============ Enhanced Reporting & Visualization ============
    
    def generate_reports(self):
        """Generate enhanced reports with better formatting"""
        self.report_text.delete("1.0", "end")
        
        if self.filtered_data.empty:
            self.report_text.insert("1.0", "🔭 No data available for the selected criteria.")
            self.clear_charts()
            return
        
        df = self.filtered_data.copy()
        df['Date'] = pd.to_datetime(df['Date'])
        
        # Calculate metrics
        daily_usage = df.groupby(df['Date'].dt.date)['Usage (Liters)'].sum().sort_index()
        sensor_usage = df.groupby('Sensor Name')['Usage (Liters)'].sum().sort_values(ascending=False)
        
        # Generate comprehensive report
        report_content = []
        report_content.append("📊 WATER USAGE ANALYSIS REPORT")
        report_content.append("=" * 50)
        report_content.append("")
        
        # Summary statistics
        total_usage = daily_usage.sum()
        avg_daily = daily_usage.mean()
        max_daily = daily_usage.max()
        min_daily = daily_usage.min()
        days_tracked = len(daily_usage)
        
        report_content.append("📈 SUMMARY STATISTICS")
        report_content.append("-" * 30)
        report_content.append(f"Total Usage: {total_usage:.2f} L")
        report_content.append(f"Average Daily: {avg_daily:.2f} L")
        report_content.append(f"Maximum Daily: {max_daily:.2f} L")
        report_content.append(f"Minimum Daily: {min_daily:.2f} L")
        report_content.append(f"Days Tracked: {days_tracked}")
        report_content.append("")
        
        # Daily breakdown
        report_content.append("📅 DAILY USAGE BREAKDOWN")
        report_content.append("-" * 30)
        for date, usage in daily_usage.items():
            day_name = date.strftime('%A')
            report_content.append(f"{date.strftime('%d %b %Y')} ({day_name}): {usage:.2f} L")
        report_content.append("")
        
        # Tap-wise analysis
        report_content.append("🚰 TAP-WISE ANALYSIS")
        report_content.append("-" * 30)
        for sensor, usage in sensor_usage.items():
            percentage = (usage / total_usage * 100) if total_usage > 0 else 0
            report_content.append(f"{sensor}: {usage:.2f} L ({percentage:.1f}%)")
        report_content.append("")
        
        # Peak usage analysis
        if len(daily_usage) > 0:
            peak_date = daily_usage.idxmax()
            peak_usage = daily_usage.max()
            report_content.append("🏆 PEAK USAGE ANALYSIS")
            report_content.append("-" * 30)
            report_content.append(f"Highest Usage Day: {peak_date.strftime('%A, %d %B %Y')}")
            report_content.append(f"Peak Usage Amount: {peak_usage:.2f} L")
            
            if avg_daily > 0:
                peak_ratio = peak_usage / avg_daily
                report_content.append(f"Peak vs Average: {peak_ratio:.1f}x higher")
            report_content.append("")
        
        # Efficiency insights
        report_content.append("💡 EFFICIENCY INSIGHTS")
        report_content.append("-" * 30)
        
        if len(sensor_usage) > 0:
            top_tap = sensor_usage.index[0]
            top_usage = sensor_usage.iloc[0]
            top_percentage = (top_usage / total_usage * 100) if total_usage > 0 else 0
            
            if top_percentage > 60:
                report_content.append(f"⚠️  '{top_tap}' accounts for {top_percentage:.0f}% of usage")
                report_content.append("   Consider checking for leaks or optimization opportunities")
            else:
                report_content.append("✅ Water usage is well distributed across taps")
        
        if avg_daily > 150:  # Assuming 150L is high daily usage
            report_content.append("⚠️  Daily usage is above recommended levels")
            report_content.append("   Consider water conservation measures")
        elif avg_daily < 50:
            report_content.append("✅ Excellent water conservation!")
        else:
            report_content.append("✅ Water usage is within normal range")
        
        # Insert report into textbox
        self.report_text.insert("1.0", "\n".join(report_content))
        
        # Generate simplified visualizations
        self.plot_simplified_charts(daily_usage, sensor_usage)
    
    def clear_charts(self):
        """Clear all chart widgets"""
        for widget in self.chart_frame.winfo_children():
            widget.destroy()
    
    def plot_simplified_charts(self, daily_usage, sensor_usage):
        """Generate only the 3 required charts"""
        self.clear_charts()
        
        # Set matplotlib style based on theme
        if self.is_dark_mode:
            plt.style.use('dark_background')
            text_color = '#ffffff'
            grid_color = '#404040'
            bg_color = '#2b2b2b'
        else:
            plt.style.use('default')
            text_color = '#333333'
            grid_color = '#e0e0e0'
            bg_color = '#ffffff'
        
        # Create main figure with 3 subplots only
        fig = plt.Figure(figsize=(16, 10), facecolor=bg_color)
        fig.patch.set_facecolor(bg_color)
        
        # 1. Daily usage trend (top, full width)
        ax1 = fig.add_subplot(2, 2, (1, 2))
        self.plot_daily_trend(ax1, daily_usage, text_color, grid_color)
        
        # 2. Usage by tap - bar chart (bottom left)
        ax2 = fig.add_subplot(2, 2, 3)
        self.plot_tap_bars(ax2, sensor_usage, text_color, grid_color)
        
        # 3. Usage distribution - pie chart (bottom right)
        ax3 = fig.add_subplot(2, 2, 4)
        self.plot_tap_pie(ax3, sensor_usage, text_color)
        
        # Adjust layout
        fig.tight_layout(pad=3.0)
        
        # Add to scrollable frame
        canvas = FigureCanvasTkAgg(fig, master=self.chart_frame)
        canvas.draw()
        chart_widget = canvas.get_tk_widget()
        chart_widget.pack(fill="both", expand=True, pady=10)
    
    def plot_daily_trend(self, ax, daily_usage, text_color, grid_color):
        """Plot daily usage trend with enhanced styling"""
        if len(daily_usage) == 0:
            ax.text(0.5, 0.5, 'No daily data available', 
                   ha='center', va='center', transform=ax.transAxes)
            return
        
        dates = list(daily_usage.index)
        values = daily_usage.values
        x_pos = np.arange(len(dates))
        
        # Plot line with markers
        ax.plot(x_pos, values, linewidth=3, marker='o', markersize=8,
               color='#0099ff', markerfacecolor='#0066cc', 
               markeredgecolor='white', markeredgewidth=2)
        
        # Add gradient fill
        ax.fill_between(x_pos, values, alpha=0.3, color='#0099ff')
        
        # Customize appearance
        ax.set_title("💧 Daily Water Usage Trend", 
                    fontsize=16, fontweight='bold', color=text_color, pad=20)
        ax.set_ylabel("Usage (Liters)", fontsize=12, color=text_color)
        ax.grid(True, linestyle='--', alpha=0.3, color=grid_color)
        ax.tick_params(colors=text_color)
        
        # Format x-axis
        step = max(1, len(dates) // 10)
        ax.set_xticks(x_pos[::step])
        ax.set_xticklabels([d.strftime('%d %b') for d in dates[::step]], 
                          rotation=45, ha='right', fontsize=9)
        
        # Add value annotations
        for i, (x, y) in enumerate(zip(x_pos, values)):
            if i % max(1, len(values) // 8) == 0:
                ax.annotate(f'{y:.0f}L', (x, y), textcoords="offset points", 
                          xytext=(0, 10), ha='center', fontsize=9, 
                          color=text_color, fontweight='bold')
    
    def plot_tap_bars(self, ax, sensor_usage, text_color, grid_color):
        """Plot tap-wise usage bar chart"""
        if len(sensor_usage) == 0:
            ax.text(0.5, 0.5, 'No sensor data available', 
                   ha='center', va='center', transform=ax.transAxes)
            return
        
        taps = list(sensor_usage.index)
        values = sensor_usage.values
        
        # Custom colors for taps
        colors = [TAP_COLORS.get(tap, FALLBACK_PALETTE[i % len(FALLBACK_PALETTE)]) 
                 for i, tap in enumerate(taps)]
        
        # Create bars
        bars = ax.bar(taps, values, color=colors, edgecolor='white', 
                     linewidth=2, alpha=0.8)
        
        # Add value labels
        for bar in bars:
            height = bar.get_height()
            ax.annotate(f'{height:.0f}L',
                       xy=(bar.get_x() + bar.get_width() / 2, height),
                       xytext=(0, 5), textcoords="offset points",
                       ha='center', va='bottom', fontsize=10, 
                       color=text_color, fontweight='bold')
        
        ax.set_title("🚰 Usage by Tap", fontsize=14, fontweight='bold', 
                    color=text_color, pad=15)
        ax.set_ylabel("Usage (Liters)", fontsize=12, color=text_color)
        ax.grid(axis='y', linestyle='--', alpha=0.3, color=grid_color)
        ax.tick_params(colors=text_color, axis='x', rotation=30)
    
    def plot_tap_pie(self, ax, sensor_usage, text_color):
        """Plot usage distribution pie chart"""
        if len(sensor_usage) == 0:
            ax.text(0.5, 0.5, 'No sensor data available', 
                   ha='center', va='center', transform=ax.transAxes)
            return
        
        taps = list(sensor_usage.index)
        values = sensor_usage.values
        colors = [TAP_COLORS.get(tap, FALLBACK_PALETTE[i % len(FALLBACK_PALETTE)]) 
                 for i, tap in enumerate(taps)]
        
        # Create pie chart
        wedges, texts, autotexts = ax.pie(
            values, labels=taps, autopct='%1.1f%%',
            startangle=90, colors=colors,
            explode=[0.05] * len(values),
            shadow=True, textprops={'color': text_color, 'fontsize': 10}
        )
        
        # Style the percentage text
        for autotext in autotexts:
            autotext.set_color('white')
            autotext.set_fontweight('bold')
            autotext.set_fontsize(9)
        
        ax.set_title("📊 Usage Distribution", fontsize=14, fontweight='bold', 
                    color=text_color, pad=15)
    
    # ============ Enhanced Chat Functions ============
    
    def load_chat_sessions_modern(self):
        """Load chat sessions with modern button styling"""
        # Clear existing buttons
        for widget in self.chat_sessions_frame.winfo_children():
            widget.destroy()
        
        # Load sessions from directory
        if not os.path.exists(CHAT_HISTORY_DIR):
            return
        
        sessions = []
        for file in sorted(os.listdir(CHAT_HISTORY_DIR)):
            if file.endswith(".json"):
                session_name = file.replace(".json", "")
                sessions.append(session_name)
        
        # Create session buttons
        for session_name in sessions:
            self.create_chat_session_button(session_name)
        
        if not sessions:
            no_sessions_label = ctk.CTkLabel(
                self.chat_sessions_frame,
                text="No chat sessions yet.\nClick 'New Chat' to start!",
                font=ctk.CTkFont(size=12),
                text_color=("gray50", "gray60")
            )
            no_sessions_label.pack(pady=20)
    
    def create_chat_session_button(self, session_name):
        """Create a modern chat session button"""
        # Truncate long names
        display_name = (session_name[:30] + "...") if len(session_name) > 30 else session_name
        
        session_btn = ctk.CTkButton(
            self.chat_sessions_frame,
            text=display_name,
            command=lambda s=session_name: self.load_selected_chat_modern(s),
            anchor="w",
            height=40,
            corner_radius=8,
            fg_color="transparent",
            text_color=("gray10", "gray90"),
            hover_color=("gray80", "gray30"),
            font=ctk.CTkFont(size=12)
        )
        session_btn.pack(fill="x", padx=5, pady=2)
    
    def load_selected_chat_modern(self, session_name):
        """Load selected chat session with enhanced UI feedback and fixed error handling"""
        file_path = os.path.join(CHAT_HISTORY_DIR, f"{session_name}.json")
        self.current_session_file = file_path
        
        if not os.path.exists(file_path):
            messagebox.showerror("Error", "Chat session file not found!")
            return
        
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                messages = json.load(f)
            
            # Clear and populate chat display
            self.chat_display.configure(state="normal")
            self.chat_display.delete("1.0", "end")
            
            for msg in messages:
                # Handle both old and new message formats
                if isinstance(msg, dict):
                    timestamp = msg.get("time", "")
                    role = msg.get("role", "")
                    content = msg.get("message", "")
                else:
                    # Skip invalid message formats
                    continue
                
                # Format timestamp
                try:
                    if timestamp:
                        dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                        time_str = dt.strftime("%H:%M")
                    else:
                        time_str = ""
                except:
                    time_str = timestamp[:5] if len(timestamp) > 5 else timestamp
                
                # Add role icon
                role_icon = "👤" if role == "You" else "🤖"
                
                self.chat_display.insert("end", f"{role_icon} {role} ({time_str}):\n{content}\n\n")
            
            self.chat_display.configure(state="disabled")
            self.chat_display.see("end")
            
            # Update status
            self.chat_status_label.configure(text=f"Loaded: {session_name[:40]}...")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load chat session:\n{str(e)}")
    
    def start_new_chat(self):
        """Start new chat session with modern input dialog"""
        dialog = ctk.CTkInputDialog(
            text="Enter a name for your new chat session:",
            title="New Chat Session"
        )
        name = dialog.get_input()
        
        if not name or not name.strip():
            return
        
        # Create new session file
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{timestamp} - {name.strip()}.json"
        self.current_session_file = os.path.join(CHAT_HISTORY_DIR, filename)
        
        # Clear chat display
        self.chat_display.configure(state="normal")
        self.chat_display.delete("1.0", "end")
        self.chat_display.configure(state="disabled")
        
        # Update status
        self.chat_status_label.configure(text=f"New session: {name}")
        
        # Refresh chat list
        self.load_chat_sessions_modern()
        
        # Add welcome message
        welcome_msg = f"🤖 Welcome to your new chat session '{name}'! Ask me anything about your water usage data."
        self._append_assistant_response(welcome_msg)
        self.save_chat_message("Assistant", welcome_msg)
    
    def delete_selected_chat(self):
        """Delete selected chat session"""
        if not self.current_session_file:
            messagebox.showwarning("No Selection", "Please select a chat session to delete.")
            return
        
        filename = os.path.basename(self.current_session_file)
        session_name = filename.replace(".json", "")
        
        # Confirm deletion
        result = messagebox.askyesno(
            "Delete Chat Session", 
            f"Are you sure you want to delete this chat session?\n\n'{session_name}'\n\nThis action cannot be undone."
        )
        
        if not result:
            return
        
        try:
            os.remove(self.current_session_file)
            self.current_session_file = None
            
            # Clear display
            self.chat_display.configure(state="normal")
            self.chat_display.delete("1.0", "end")
            self.chat_display.configure(state="disabled")
            
            # Update status
            self.chat_status_label.configure(text="Chat session deleted")
            
            # Refresh list
            self.load_chat_sessions_modern()
            
            self.show_notification("Chat session deleted successfully!")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to delete chat session:\n{e}")
    
    def clear_current_chat(self):
        """Clear current chat display"""
        result = messagebox.askyesno(
            "Clear Chat", 
            "Clear the current chat display?\n\nThis will not delete the saved session."
        )
        
        if result:
            self.chat_display.configure(state="normal")
            self.chat_display.delete("1.0", "end")
            self.chat_display.configure(state="disabled")
            self.chat_status_label.configure(text="Chat cleared")
    
    def on_chat_typing(self, event):
        """Handle typing in chat entry"""
        # Update status to show typing
        if self.chat_entry.get().strip():
            self.chat_status_label.configure(text="Type your question and press Enter...")
        else:
            self.chat_status_label.configure(text="Ready to help with water usage analysis")
    
    def use_suggestion(self, suggestion):
        """Use a suggested question"""
        self.chat_entry.delete(0, "end")
        self.chat_entry.insert(0, suggestion)
        self.chat_entry.focus()
    
    def handle_chat_query(self, event=None):
        """Handle chat query with enhanced processing"""
        query = self.chat_entry.get().strip()
        if not query:
            return
        
        self.chat_entry.delete(0, "end")
        
        # Update status
        self.chat_status_label.configure(text="Processing your question...")
        
        # Add user message to display
        self.chat_display.configure(state="normal")
        timestamp = datetime.now().strftime("%H:%M")
        self.chat_display.insert("end", f"👤 You ({timestamp}):\n{query}\n\n")
        self.chat_display.configure(state="disabled")
        self.chat_display.see("end")
        
        # Create new session if needed
        if not self.current_session_file:
            title = self.generate_chat_title(query)
            filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')} - {title}.json"
            self.current_session_file = os.path.join(CHAT_HISTORY_DIR, filename)
            self.load_chat_sessions_modern()
        
        # Save user message
        self.save_chat_message("You", query)
        
        # Generate response in background thread
        threading.Thread(
            target=self._generate_chat_response_thread,
            args=(query,),
            daemon=True
        ).start()
    
    def _generate_chat_response_thread(self, query):
        """Generate chat response in background thread"""
        try:
            response = self._generate_chat_response_internal(query)
            self.root.after(0, lambda: self._on_chat_response_ready(response))
        except Exception as e:
            error_msg = f"Sorry, I encountered an error: {str(e)}"
            self.root.after(0, lambda: self._on_chat_response_ready(error_msg))
    
    def _on_chat_response_ready(self, response):
        """Handle chat response ready"""
        self._append_assistant_response(response)
        self.save_chat_message("Assistant", response)
        self.chat_status_label.configure(text="Ready for your next question!")
    
    def _generate_chat_response_internal(self, query):
        """Internal chat response generation with faster responses"""
        df = self.filtered_data if not self.filtered_data.empty else self.data
        if df.empty:
            return "Please load SD card data first using the 'Read SD Card' button in the Usage Dashboard tab."
        
        q_lower = query.lower().strip()
        df_local = df.copy()
        df_local['Date'] = pd.to_datetime(df_local['Date'], errors='coerce').dt.date
        
        # Quick responses for common queries - prioritized for speed
        quick_responses = self._handle_quick_queries(q_lower, df_local)
        if quick_responses:
            return quick_responses
        
        # Local analysis (faster than Azure API)
        return self._generate_local_analysis(query, df_local)
    
    def _handle_quick_queries(self, q_lower, df_local):
        """Handle quick queries with immediate responses"""
        today = datetime.now().date()
        yesterday = today - timedelta(days=1)
        
        if "today" in q_lower and ("usage" in q_lower or "how much" in q_lower):
            total = df_local[df_local['Date'] == today]['Usage (Liters)'].sum()
            if total > 0:
                return f"📊 Today's water usage is {total:.2f} liters."
            else:
                return "📊 No water usage recorded for today yet."
        
        if "yesterday" in q_lower:
            total = df_local[df_local['Date'] == yesterday]['Usage (Liters)'].sum()
            return f"📊 Yesterday's water usage was {total:.2f} liters."
        
        if "this week" in q_lower or "weekly" in q_lower:
            week_start = today - timedelta(days=today.weekday())
            week_data = df_local[df_local['Date'] >= week_start]
            total = week_data['Usage (Liters)'].sum()
            return f"📊 This week's total usage is {total:.2f} liters ({len(week_data)} records)."
        
        if "total" in q_lower and ("month" in q_lower or "monthly" in q_lower):
            month_data = df_local[
                (pd.to_datetime(df_local['Date']).dt.month == today.month) &
                (pd.to_datetime(df_local['Date']).dt.year == today.year)
            ]
            total = month_data['Usage (Liters)'].sum()
            return f"📊 This month's total usage is {total:.2f} liters."
        
        if "which tap" in q_lower or "highest" in q_lower or "most water" in q_lower:
            tap_usage = df_local.groupby('Sensor Name')['Usage (Liters)'].sum().sort_values(ascending=False)
            if len(tap_usage) > 0:
                top_tap = tap_usage.index[0]
                top_usage = tap_usage.iloc[0]
                return f"🚰 {top_tap} uses the most water with {top_usage:.2f} liters."
            
        return None
    
    def _generate_local_analysis(self, query, df_local):
        """Generate local analysis response"""
        total_usage = df_local['Usage (Liters)'].sum()
        days_count = df_local['Date'].nunique()
        avg_daily = df_local.groupby('Date')['Usage (Liters)'].sum().mean() if days_count > 0 else 0
        
        # Tap analysis
        tap_usage = df_local.groupby('Sensor Name')['Usage (Liters)'].sum().sort_values(ascending=False)
        
        response_parts = []
        response_parts.append(f"📊 **Analysis Summary** ({days_count} day(s) of data)")
        response_parts.append("")
        response_parts.append(f"💧 **Total Usage:** {total_usage:.2f} liters")
        response_parts.append(f"📅 **Daily Average:** {avg_daily:.2f} liters")
        
        if len(tap_usage) > 0:
            top_tap = tap_usage.index[0]
            top_usage = tap_usage.iloc[0]
            percentage = (top_usage / total_usage * 100) if total_usage > 0 else 0
            
            response_parts.append("")
            response_parts.append(f"🚰 **Top Usage Tap:** {top_tap}")
            response_parts.append(f"   Usage: {top_usage:.2f}L ({percentage:.1f}% of total)")
            
            # Recommendations based on usage patterns
            if percentage > 60:
                response_parts.append("")
                response_parts.append(f"⚠️ **Recommendation:** The '{top_tap}' tap accounts for over 60% of your water usage. Consider checking for leaks or optimizing usage at this location.")
            elif avg_daily > 150:
                response_parts.append("")
                response_parts.append("💡 **Conservation Tip:** Your daily usage is quite high. Consider water-saving practices like shorter showers or fixing any drips.")
            elif avg_daily < 50:
                response_parts.append("")
                response_parts.append("🌟 **Great Job!** Your water usage is very efficient. Keep up the excellent conservation efforts!")
        
        # Query-specific responses
        if "compare" in query.lower():
            response_parts.append("")
            response_parts.append("📈 For detailed comparisons, try asking about specific time periods like 'Compare this week vs last week' or 'Show monthly trends'.")
        
        if "leak" in query.lower():
            response_parts.append("")
            if len(tap_usage) > 0 and (tap_usage.iloc[0] / total_usage) > 0.7:
                response_parts.append("🔍 **Leak Detection:** High concentration of usage in one tap might indicate a leak. Check the highest-usage location.")
            else:
                response_parts.append("🔍 **Leak Detection:** Usage appears distributed normally across taps. No obvious leak patterns detected.")
        
        return "\n".join(response_parts)
    
    def _append_assistant_response(self, response):
        """Add assistant response to chat display"""
        self.chat_display.configure(state="normal")
        timestamp = datetime.now().strftime("%H:%M")
        self.chat_display.insert("end", f"🤖 Assistant ({timestamp}):\n{response}\n\n")
        self.chat_display.see("end")
        self.chat_display.configure(state="disabled")
    
    def save_chat_message(self, role, message):
        """Save chat message to file"""
        if not self.current_session_file:
            filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_session.json"
            self.current_session_file = os.path.join(CHAT_HISTORY_DIR, filename)
        
        messages = []
        if os.path.exists(self.current_session_file):
            try:
                with open(self.current_session_file, "r", encoding="utf-8") as f:
                    messages = json.load(f)
            except:
                messages = []
        
        messages.append({
            "time": datetime.now().isoformat(),
            "role": role,
            "message": message
        })
        
        try:
            with open(self.current_session_file, "w", encoding="utf-8") as f:
                json.dump(messages, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Failed to save chat message: {e}")
    
    def generate_chat_title(self, query):
        """Generate title for new chat session"""
        # Clean and truncate query for title
        title = query.strip()
        title = "".join(c for c in title if c.isalnum() or c in " -_")
        return (title[:25] + "...") if len(title) > 25 else title


# ===== Main Application Entry Point =====
def main():
    """Main application entry point"""
    # Create root window
    root = ctk.CTk()
    
    # Set window icon (optional)
    try:
        # Uncomment and add your icon file
        # root.iconbitmap("water_icon.ico")
        pass
    except:
        pass
    
    # Initialize application
    app = ModernWaterUsageApp(root)
    
    # Start the application
    try:
        root.mainloop()
    except KeyboardInterrupt:
        print("Application interrupted by user")
    except Exception as e:
        print(f"Application error: {e}")
        messagebox.showerror("Application Error", f"An unexpected error occurred:\n{e}")


if __name__ == "__main__":
    main()