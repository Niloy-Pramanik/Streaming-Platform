# StreamFlow - Progressive Video Streaming Platform

A web application that allows users to paste a video URL and immediately stream it without waiting for the full download, using progressive buffering.

## 🚀 Features

- **Instant Playback**: Start watching immediately without full download
- **Smart Buffering**: Intelligent pre-loading prevents interruptions  
- **Seek Support**: Jump to any position with HTTP Range request support
- **Modern UI**: Clean, responsive interface with dark theme

## 🛠️ Tech Stack

- **Backend**: Python Flask
- **Frontend**: HTMX + Alpine.js + Tailwind CSS
- **Streaming**: HTTP Range Requests with chunked responses
- **Database**: SQLite (planned for Phase 4)

## 📁 Project Structure

```
app/
├── app.py              # Application entry point
├── routes/
│   ├── main.py         # Main page routes
│   └── stream.py       # Streaming API endpoints
├── services/           # Business logic (Phase 2+)
├── utils/              # Utility functions
├── templates/
│   └── index.html      # Main application template
└── static/             # Static assets
```

## 🏃 Quick Start

### 1. Create virtual environment
```bash
python3 -m venv venv
source venv/bin/activate  # macOS/Linux
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Run the application
```bash
cd app
python app.py
```

### 4. Open in browser
Navigate to `http://localhost:5000`

## 📋 Development Phases

### Phase 1 ✅ — Frontend MVP
- Base HTML layout with Tailwind CSS
- HTMX form for video URL submission
- Alpine.js for loading/buffering states
- Mock backend responses

### Phase 2 — Backend Streaming
- HTTP Range request handling
- Chunked response streaming
- Proxy between client and remote server

### Phase 3 — Smart Buffering
- Ahead-of-time chunk fetching
- Buffer window management
- Memory optimization

### Phase 4 — Enhancements
- SQLite for watched links
- Resume playback
- Bandwidth optimization

## 📝 License

MIT License
