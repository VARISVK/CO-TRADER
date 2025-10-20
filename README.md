# 🚀 CO-TRADER - AI-Enhanced Trading Journal

A comprehensive trading analysis platform that combines historical trade analysis with real-time monitoring and AI-powered insights.

## ✨ Features

### 📊 **Advanced Historical Analysis**
- Load and analyze order/trade history from CSV/XLSX files
- Advanced charting with multi-level SL/TP visualization  
- Trade reconstruction from order history
- Risk/reward analysis and trade validation
- AI-powered trade summaries and insights

### ⚡ **Real-time Trading Monitoring**
- Live monitoring of Binance futures positions
- Automatic SL/TP trigger detection
- Popup notifications for trade events
- Database logging for comprehensive analysis

### 🤖 **AI Integration**
- Gemini AI integration for trade analysis
- Automated report generation
- Smart trading insights and recommendations
- Performance analytics and suggestions

### 📦 **Production Ready**
- Standalone executable (no Python required)
- Optimized performance and memory management
- Professional error handling and logging
- Complete documentation and user guides

## 🚀 Quick Start

### Option 1: Use the Standalone Executable (Recommended)
1. **Download** the `CO-TRADER_Distribution` folder
2. **Run** `CO-TRADER.exe` - No installation required!
3. **Setup** your API keys using the 🔑 button in the interface

### Option 2: Run from Source
1. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure API Keys**
   - Click the 🔑 button in the interface, or
   - Create a `.env` file with your keys:
   ```env
   BINANCE_API_KEY=your_api_key_here
   BINANCE_API_SECRET=your_secret_here
   GEMINI_API_KEY=your_gemini_key_here  # Optional for AI features
   ```

3. **Run the Application**
   ```bash
   python main.py
   ```

## 📖 Usage Guide

### 🔍 **Historical Analysis**
1. Click "Load & Analyze Data" to import your trade history
2. Select timeframe and symbol for analysis  
3. Generate enhanced charts with position visualization
4. Use "Analyze Your Trades" for AI-powered insights

### ⚡ **Real-time Monitoring**
1. Click "⚡ Trace Realtime Trades" button
2. Start real-time monitoring in the popup window
3. Receive instant notifications for SL/TP triggers
4. View comprehensive trade logs and analytics

### 🤖 **AI Features**
1. Get automated trade summaries and analysis
2. Receive performance insights and recommendations
3. Generate professional trading reports
4. Chat with AI about your trading patterns
5. Use "🔍 Analyze Your Trades" to view database analysis

## File Structure

- `mian.py` - Main application with trade journal and real-time features
- `listener_precise.py` - Binance WebSocket listener for real-time events
- `ui.py` - Popup notification system for SL/TP alerts
- `trigger.json` - Communication file between listener and UI
- `trades.db` - SQLite database for trade logging

## Real-time System

The real-time system works by:
1. `listener_precise.py` connects to Binance WebSocket streams
2. Monitors for ORDER_TRADE_UPDATE events
3. Detects STOP_MARKET (SL) and TAKE_PROFIT_MARKET (TP) orders
4. Writes trigger events to `trigger.json`
5. `ui.py` monitors `trigger.json` and shows popup notifications

## Testing

To test the real-time system:
```bash
python test_realtime_system.py
```

This will create test triggers and verify the popup system works.

## Requirements

- Python 3.8+
- Binance Futures API key
- Required packages listed in requirements.txt




=======
# CO-TRADER
Meet the Best friend of traders.This tool will help traders monitor their trades real time with real time notificaiton with quotes which can help balance their trading psychology and end to end journals with advanced analysis along with AI features.
>>>>>>> c2453cfcb35c9901d8ddd1285ec0b3b9f2efdd08
