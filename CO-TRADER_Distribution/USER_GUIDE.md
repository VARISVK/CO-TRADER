# CO-TRADER - AI-Enhanced Trading Journal

## 🚀 Quick Start Guide

### 1. First Time Setup
1. **Run CO-TRADER.exe**
2. **Click the 🔑 button** (top right)
3. **Enter your Binance API keys**:
   - API Key: (from your Binance account)
   - Secret Key: (from your Binance account)
4. **Click "Setup the keys"**
5. **You're ready to trade!**

### 2. Getting Binance API Keys
1. Go to [Binance.com](https://www.binance.com)
2. Login → Account → API Management
3. Create New Key
4. **Enable Futures Trading** (required)
5. Copy both API Key and Secret Key

### 3. Main Features
- **⚡ Trace Realtime Trades**: Monitor live SL/TP triggers
- **📊 Live P&L Tracker**: Real-time profit/loss tracking
- **🤖 AI Analysis**: Smart trade analysis (optional Gemini AI)
- **📈 Chart Analysis**: Enhanced trading charts
- **📋 Reports**: Detailed trading reports

### 4. Optional: AI Features
For AI-powered analysis, add your Gemini API key to the `.env` file:
```
GEMINI_API_KEY="your_gemini_api_key_here"
```

### 5. Support
- Make sure Binance API has Futures permissions
- Keep the CO-TRADER.exe file in its own folder
- Internet connection required for live features

---
**Version**: 2.0  
**Built with**: Python, TKinter, Real-time WebSocket  
**Compatible**: Windows 10/11