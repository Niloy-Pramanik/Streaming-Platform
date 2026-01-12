"""
Stream Routes
=============
API endpoints for video streaming functionality.

Phase 2: Implements actual streaming proxy logic with Range support.
"""

from flask import Blueprint, request, render_template_string, jsonify, Response, stream_with_context
import urllib.parse
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.streaming import (
    stream_video_chunk, 
    get_video_info, 
    StreamingError,
    get_url_type,
    extract_youtube_id,
    is_direct_video_url
)

# Create blueprint for streaming API
stream_bp = Blueprint('stream', __name__)

# In-memory storage for user preferences (Phase 4 will use SQLite)
user_preferences = {
    'stableVolume': True,
    'voiceBoost': False,
    'ambientMode': False,
    'playbackSpeed': 1.0,
    'quality': 'auto',
    'subtitles': 'off',
    'sleepTimer': 'off'
}


@stream_bp.route('/preferences', methods=['GET'])
def get_preferences():
    """
    Get user preferences for video player settings.
    Phase 4: Will retrieve from SQLite based on user session.
    """
    return jsonify(user_preferences)


@stream_bp.route('/preferences', methods=['PUT'])
def update_preferences():
    """
    Update user preferences for video player settings.
    Phase 4: Will persist to SQLite.
    """
    data = request.get_json()
    if data:
        user_preferences.update(data)
    return jsonify(user_preferences)


@stream_bp.route('/video/subtitles')
def get_subtitles():
    """
    Get available subtitle tracks for a video.
    Phase 2: Will parse actual video metadata.
    """
    # Mock subtitle data
    return jsonify({
        'tracks': [
            {'id': 'en', 'label': 'English', 'language': 'en', 'default': True},
            {'id': 'es', 'label': 'Spanish', 'language': 'es', 'default': False},
            {'id': 'fr', 'label': 'French', 'language': 'fr', 'default': False},
        ]
    })


@stream_bp.route('/video/qualities')
def get_qualities():
    """
    Get available quality options for a video.
    Phase 2: Will detect actual available qualities.
    """
    # Mock quality data
    return jsonify({
        'qualities': [
            {'id': 'auto', 'label': 'Auto', 'resolution': '1080p HD', 'default': True},
            {'id': '1080p', 'label': '1080p HD', 'resolution': '1920x1080', 'default': False},
            {'id': '720p', 'label': '720p HD', 'resolution': '1280x720', 'default': False},
            {'id': '480p', 'label': '480p', 'resolution': '854x480', 'default': False},
            {'id': '360p', 'label': '360p', 'resolution': '640x360', 'default': False},
            {'id': '240p', 'label': '240p', 'resolution': '426x240', 'default': False},
        ],
        'current': 'auto',
        'currentResolution': '1080p HD'
    })


@stream_bp.route('/load-player', methods=['POST'])
def load_player():
    """
    HTMX endpoint: Receives a video URL and returns the video player HTML.
    
    Validates the URL and returns appropriate player or error message.
    
    Returns:
        HTML fragment containing the video player (consumed by HTMX)
    """
    # Get the video URL from form data
    video_url = request.form.get('video_url', '').strip()
    
    # Basic validation
    if not video_url:
        return render_template_string('''
            <div class="bg-red-500/20 border border-red-500 text-red-400 px-4 py-3 rounded-lg">
                <p class="font-semibold">Error</p>
                <p class="text-sm">Please enter a valid video URL</p>
            </div>
        ''')
    
    # Validate URL format
    try:
        parsed = urllib.parse.urlparse(video_url)
        if not parsed.scheme or not parsed.netloc:
            raise ValueError("Invalid URL")
    except Exception:
        return render_template_string('''
            <div class="bg-red-500/20 border border-red-500 text-red-400 px-4 py-3 rounded-lg">
                <p class="font-semibold">Invalid URL Format</p>
                <p class="text-sm">Please enter a complete URL starting with http:// or https://</p>
            </div>
        ''')
    
    # URL-encode the video URL for use in the streaming endpoint
    encoded_url = urllib.parse.quote(video_url, safe='')
    
    # Check URL type for appropriate handling
    url_type = get_url_type(video_url)
    
    # Handle YouTube URLs with embedded player
    if url_type == 'youtube':
        youtube_id = extract_youtube_id(video_url)
        if youtube_id:
            return render_template_string('''
                <div x-data="{ loading: false }" class="space-y-4">
                    <!-- YouTube Embedded Player -->
                    <div class="relative bg-black rounded-lg overflow-hidden aspect-video">
                        <iframe 
                            src="https://www.youtube.com/embed/{{ youtube_id }}?autoplay=1&rel=0"
                            class="w-full h-full"
                            frameborder="0"
                            allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                            allowfullscreen>
                        </iframe>
                    </div>
                    
                    <!-- Video Info Bar -->
                    <div class="flex items-center justify-between text-sm text-gray-400">
                        <div class="flex items-center space-x-2">
                            <span class="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-red-500/20 text-red-400">
                                <svg class="w-3 h-3 mr-1" fill="currentColor" viewBox="0 0 24 24">
                                    <path d="M19.615 3.184c-3.604-.246-11.631-.245-15.23 0-3.897.266-4.356 2.62-4.385 8.816.029 6.185.484 8.549 4.385 8.816 3.6.245 11.626.246 15.23 0 3.897-.266 4.356-2.62 4.385-8.816-.029-6.185-.484-8.549-4.385-8.816zm-10.615 12.816v-8l8 3.993-8 4.007z"/>
                                </svg>
                                YouTube
                            </span>
                        </div>
                        <div class="text-xs text-gray-500 truncate max-w-md">
                            {{ video_url[:60] }}{{ '...' if video_url|length > 60 else '' }}
                        </div>
                    </div>
                    
                    <div class="bg-yellow-500/20 border border-yellow-500/50 text-yellow-400 px-4 py-3 rounded-lg">
                        <p class="text-sm">
                            <strong>Note:</strong> YouTube videos are played using embedded player. 
                            For full streaming features, use direct video URLs (.mp4, .webm, etc.)
                        </p>
                    </div>
                </div>
            ''', video_url=video_url, youtube_id=youtube_id)
    
    # For non-YouTube URLs, validate that it's actually a video
    # Try to get video info to check if URL is streamable
    try:
        video_info = get_video_info(video_url)
        content_type = video_info.get('content_type', '')
        
        # Check if content type indicates a video
        is_video_content = any(t in content_type.lower() for t in ['video/', 'application/octet-stream', 'binary'])
        is_html = 'text/html' in content_type.lower()
        
        if is_html:
            # URL returns HTML - it's a webpage, not a direct video
            return render_template_string('''
                <div class="space-y-4">
                    <div class="bg-yellow-500/20 border border-yellow-500 text-yellow-400 px-4 py-3 rounded-lg">
                        <p class="font-semibold flex items-center">
                            <svg class="w-5 h-5 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"/>
                            </svg>
                            This is a webpage, not a direct video link
                        </p>
                        <p class="text-sm mt-2">The URL you provided leads to an HTML webpage. You need a <strong>direct video URL</strong> that points to the actual video file.</p>
                    </div>
                    
                    <div class="bg-gray-800/50 border border-gray-700 rounded-lg p-4">
                        <h4 class="text-white font-semibold mb-3">🎯 How to get a direct video link:</h4>
                        <ol class="text-gray-300 text-sm space-y-2 list-decimal list-inside">
                            <li><strong>Right-click on the video</strong> on the webpage and select "Copy video address"</li>
                            <li><strong>Or use Developer Tools:</strong>
                                <ul class="ml-6 mt-1 list-disc list-inside text-gray-400">
                                    <li>Press F12 → Network tab → Filter by "Media"</li>
                                    <li>Play the video → Look for .mp4/.mkv requests</li>
                                    <li>Right-click → Copy URL</li>
                                </ul>
                            </li>
                            <li><strong>For download sites:</strong> Right-click the download button → "Copy link address"</li>
                        </ol>
                        
                        <div class="mt-4 p-3 bg-gray-900/50 rounded border border-gray-600">
                            <p class="text-xs text-gray-500 mb-1">✅ Direct URL looks like:</p>
                            <code class="text-green-400 text-xs">https://server.com/movies/file.mp4</code>
                            <p class="text-xs text-gray-500 mt-2 mb-1">❌ Webpage URL looks like:</p>
                            <code class="text-red-400 text-xs">https://site.com/watch/movie-name</code>
                        </div>
                    </div>
                    
                    <div class="text-center">
                        <p class="text-gray-500 text-sm">URL you entered:</p>
                        <code class="text-gray-400 text-xs break-all">{{ video_url }}</code>
                    </div>
                </div>
            ''', video_url=video_url)
            
    except StreamingError as e:
        # URL is not accessible or returns error
        return render_template_string('''
            <div class="space-y-4">
                <div class="bg-red-500/20 border border-red-500 text-red-400 px-4 py-3 rounded-lg">
                    <p class="font-semibold flex items-center">
                        <svg class="w-5 h-5 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/>
                        </svg>
                        Cannot access this URL
                    </p>
                    <p class="text-sm mt-2">{{ error }}</p>
                </div>
                
                <div class="bg-gray-800/50 border border-gray-700 rounded-lg p-4">
                    <h4 class="text-white font-semibold mb-2">Possible reasons:</h4>
                    <ul class="text-gray-300 text-sm space-y-1 list-disc list-inside">
                        <li>The URL requires authentication or cookies</li>
                        <li>The server blocks direct access</li>
                        <li>The link has expired</li>
                        <li>Geographic restrictions (geo-blocked)</li>
                    </ul>
                </div>
                
                <div class="text-center">
                    <p class="text-gray-500 text-sm">URL you entered:</p>
                    <code class="text-gray-400 text-xs break-all">{{ video_url }}</code>
                </div>
            </div>
        ''', video_url=video_url, error=str(e))
    
    # Return the video player HTML fragment with streaming endpoint
    return render_template_string('''
        <div x-data="videoPlayer()" x-init="init()" class="space-y-4">
            <!-- Video Player Container -->
            <div class="relative bg-black rounded-lg overflow-hidden aspect-video group"
                 @mousemove="showControls = true; clearTimeout(controlsTimeout); controlsTimeout = setTimeout(() => showControls = false, 3000)"
                 @mouseleave="showControls = false">
                
                <!-- Ambient Mode Glow Effect -->
                <div x-show="settings.ambientMode" 
                     x-transition
                     class="absolute -inset-4 bg-gradient-to-r from-purple-500/30 via-pink-500/30 to-blue-500/30 blur-3xl -z-10 animate-pulse"></div>
                
                <!-- Buffering Overlay -->
                <div x-show="buffering" 
                     x-transition
                     class="absolute inset-0 flex items-center justify-center bg-black/50 z-20">
                    <div class="flex flex-col items-center space-y-3">
                        <div class="w-12 h-12 border-4 border-purple-500 border-t-transparent rounded-full animate-spin"></div>
                        <p class="text-white text-sm">Buffering...</p>
                    </div>
                </div>
                
                <!-- Video Element -->
                <video 
                    x-ref="videoElement"
                    class="w-full h-full"
                    controls
                    preload="metadata"
                    :playbackRate="settings.playbackSpeed"
                    @waiting="buffering = true"
                    @playing="buffering = false; applyPlaybackSpeed()"
                    @canplay="buffering = false"
                    @loadstart="loading = true"
                    @loadeddata="loading = false; applyPlaybackSpeed()"
                    @timeupdate="checkSleepTimer()"
                    @error="handleError($event)"
                >
                    <!-- Stream video through proxy endpoint for Range support -->
                    <source src="/api/stream?url={{ encoded_url }}" type="video/mp4">
                    Your browser does not support the video tag.
                </video>
                
                <!-- Settings Button (Top Right) -->
                <button 
                    @click="settingsOpen = !settingsOpen"
                    x-show="showControls || settingsOpen"
                    x-transition
                    class="absolute top-4 right-4 z-30 p-2 bg-black/60 hover:bg-black/80 rounded-lg transition-all duration-200"
                    aria-label="Video Settings"
                >
                    <svg class="w-6 h-6 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z"></path>
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"></path>
                    </svg>
                </button>
                
                <!-- Settings Panel Overlay -->
                <div x-show="settingsOpen" 
                     x-transition:enter="transition ease-out duration-200"
                     x-transition:enter-start="opacity-0 translate-x-4"
                     x-transition:enter-end="opacity-100 translate-x-0"
                     x-transition:leave="transition ease-in duration-150"
                     x-transition:leave-start="opacity-100 translate-x-0"
                     x-transition:leave-end="opacity-0 translate-x-4"
                     @click.outside="settingsOpen = false; activeSubmenu = null"
                     @keydown.escape.window="settingsOpen = false; activeSubmenu = null"
                     class="absolute top-0 right-0 h-full w-72 bg-gray-900/95 backdrop-blur-sm z-30 overflow-hidden flex flex-col">
                    
                    <!-- Settings Header -->
                    <div class="flex items-center justify-between px-4 py-3 border-b border-gray-700/50">
                        <button 
                            x-show="activeSubmenu"
                            @click="activeSubmenu = null"
                            class="p-1 hover:bg-gray-700/50 rounded-lg transition-colors"
                            aria-label="Go back"
                        >
                            <svg class="w-5 h-5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7"></path>
                            </svg>
                        </button>
                        <h3 class="text-white font-semibold" x-text="activeSubmenu ? submenuTitles[activeSubmenu] : 'Settings'"></h3>
                        <button 
                            @click="settingsOpen = false; activeSubmenu = null"
                            class="p-1 hover:bg-gray-700/50 rounded-lg transition-colors"
                            aria-label="Close settings"
                        >
                            <svg class="w-5 h-5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path>
                            </svg>
                        </button>
                    </div>
                    
                    <!-- Main Settings Menu -->
                    <div x-show="!activeSubmenu" class="flex-1 overflow-y-auto py-2">
                        
                        <!-- Stable Volume Toggle -->
                        <div class="flex items-center justify-between px-4 py-3 hover:bg-gray-700/30 transition-colors cursor-pointer"
                             @click="toggleSetting('stableVolume')"
                             role="switch"
                             :aria-checked="settings.stableVolume"
                             tabindex="0"
                             @keydown.enter="toggleSetting('stableVolume')"
                             @keydown.space.prevent="toggleSetting('stableVolume')">
                            <div class="flex items-center space-x-3">
                                <div class="w-8 h-8 bg-gray-700/50 rounded-lg flex items-center justify-center">
                                    <svg class="w-5 h-5 text-gray-300" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 19V6l12-3v13M9 19c0 1.105-1.343 2-3 2s-3-.895-3-2 1.343-2 3-2 3 .895 3 2zm12-3c0 1.105-1.343 2-3 2s-3-.895-3-2 1.343-2 3-2 3 .895 3 2zM9 10l12-3"></path>
                                    </svg>
                                </div>
                                <span class="text-white text-sm">Stable Volume</span>
                            </div>
                            <div class="relative w-11 h-6 rounded-full transition-colors duration-200"
                                 :class="settings.stableVolume ? 'bg-purple-600' : 'bg-gray-600'">
                                <div class="absolute top-0.5 left-0.5 w-5 h-5 bg-white rounded-full shadow transition-transform duration-200"
                                     :class="settings.stableVolume ? 'translate-x-5' : 'translate-x-0'"></div>
                            </div>
                        </div>
                        
                        <!-- Voice Boost Toggle -->
                        <div class="flex items-center justify-between px-4 py-3 hover:bg-gray-700/30 transition-colors cursor-pointer"
                             @click="toggleSetting('voiceBoost')"
                             role="switch"
                             :aria-checked="settings.voiceBoost"
                             tabindex="0"
                             @keydown.enter="toggleSetting('voiceBoost')"
                             @keydown.space.prevent="toggleSetting('voiceBoost')">
                            <div class="flex items-center space-x-3">
                                <div class="w-8 h-8 bg-gray-700/50 rounded-lg flex items-center justify-center">
                                    <svg class="w-5 h-5 text-gray-300" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15.536 8.464a5 5 0 010 7.072m2.828-9.9a9 9 0 010 12.728M5.586 15H4a1 1 0 01-1-1v-4a1 1 0 011-1h1.586l4.707-4.707C10.923 3.663 12 4.109 12 5v14c0 .891-1.077 1.337-1.707.707L5.586 15z"></path>
                                    </svg>
                                </div>
                                <span class="text-white text-sm">Voice Boost</span>
                            </div>
                            <div class="relative w-11 h-6 rounded-full transition-colors duration-200"
                                 :class="settings.voiceBoost ? 'bg-purple-600' : 'bg-gray-600'">
                                <div class="absolute top-0.5 left-0.5 w-5 h-5 bg-white rounded-full shadow transition-transform duration-200"
                                     :class="settings.voiceBoost ? 'translate-x-5' : 'translate-x-0'"></div>
                            </div>
                        </div>
                        
                        <!-- Ambient Mode Toggle -->
                        <div class="flex items-center justify-between px-4 py-3 hover:bg-gray-700/30 transition-colors cursor-pointer"
                             @click="toggleSetting('ambientMode')"
                             role="switch"
                             :aria-checked="settings.ambientMode"
                             tabindex="0"
                             @keydown.enter="toggleSetting('ambientMode')"
                             @keydown.space.prevent="toggleSetting('ambientMode')">
                            <div class="flex items-center space-x-3">
                                <div class="w-8 h-8 bg-gray-700/50 rounded-lg flex items-center justify-center">
                                    <svg class="w-5 h-5 text-gray-300" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z"></path>
                                    </svg>
                                </div>
                                <span class="text-white text-sm">Ambient Mode</span>
                            </div>
                            <div class="relative w-11 h-6 rounded-full transition-colors duration-200"
                                 :class="settings.ambientMode ? 'bg-purple-600' : 'bg-gray-600'">
                                <div class="absolute top-0.5 left-0.5 w-5 h-5 bg-white rounded-full shadow transition-transform duration-200"
                                     :class="settings.ambientMode ? 'translate-x-5' : 'translate-x-0'"></div>
                            </div>
                        </div>
                        
                        <div class="border-t border-gray-700/50 my-2"></div>
                        
                        <!-- Subtitles/CC Expandable -->
                        <div class="flex items-center justify-between px-4 py-3 hover:bg-gray-700/30 transition-colors cursor-pointer"
                             @click="activeSubmenu = 'subtitles'"
                             tabindex="0"
                             @keydown.enter="activeSubmenu = 'subtitles'">
                            <div class="flex items-center space-x-3">
                                <div class="w-8 h-8 bg-gray-700/50 rounded-lg flex items-center justify-center">
                                    <svg class="w-5 h-5 text-gray-300" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M7 8h10M7 12h4m1 8l-4-4H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-3l-4 4z"></path>
                                    </svg>
                                </div>
                                <span class="text-white text-sm">Subtitles/CC <span class="text-gray-500">(3)</span></span>
                            </div>
                            <div class="flex items-center space-x-2 text-gray-400">
                                <span class="text-sm" x-text="getSubtitleLabel()"></span>
                                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7"></path>
                                </svg>
                            </div>
                        </div>
                        
                        <!-- Sleep Timer Expandable -->
                        <div class="flex items-center justify-between px-4 py-3 hover:bg-gray-700/30 transition-colors cursor-pointer"
                             @click="activeSubmenu = 'sleepTimer'"
                             tabindex="0"
                             @keydown.enter="activeSubmenu = 'sleepTimer'">
                            <div class="flex items-center space-x-3">
                                <div class="w-8 h-8 bg-gray-700/50 rounded-lg flex items-center justify-center">
                                    <svg class="w-5 h-5 text-gray-300" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M20.354 15.354A9 9 0 018.646 3.646 9.003 9.003 0 0012 21a9.003 9.003 0 008.354-5.646z"></path>
                                    </svg>
                                </div>
                                <span class="text-white text-sm">Sleep Timer</span>
                            </div>
                            <div class="flex items-center space-x-2 text-gray-400">
                                <span class="text-sm" x-text="getSleepTimerLabel()"></span>
                                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7"></path>
                                </svg>
                            </div>
                        </div>
                        
                        <!-- Playback Speed Expandable -->
                        <div class="flex items-center justify-between px-4 py-3 hover:bg-gray-700/30 transition-colors cursor-pointer"
                             @click="activeSubmenu = 'playbackSpeed'"
                             tabindex="0"
                             @keydown.enter="activeSubmenu = 'playbackSpeed'">
                            <div class="flex items-center space-x-3">
                                <div class="w-8 h-8 bg-gray-700/50 rounded-lg flex items-center justify-center">
                                    <svg class="w-5 h-5 text-gray-300" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 10V3L4 14h7v7l9-11h-7z"></path>
                                    </svg>
                                </div>
                                <span class="text-white text-sm">Playback Speed</span>
                            </div>
                            <div class="flex items-center space-x-2 text-gray-400">
                                <span class="text-sm" x-text="getSpeedLabel()"></span>
                                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7"></path>
                                </svg>
                            </div>
                        </div>
                        
                        <!-- Quality Expandable -->
                        <div class="flex items-center justify-between px-4 py-3 hover:bg-gray-700/30 transition-colors cursor-pointer"
                             @click="activeSubmenu = 'quality'"
                             tabindex="0"
                             @keydown.enter="activeSubmenu = 'quality'">
                            <div class="flex items-center space-x-3">
                                <div class="w-8 h-8 bg-gray-700/50 rounded-lg flex items-center justify-center">
                                    <svg class="w-5 h-5 text-gray-300" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z"></path>
                                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"></path>
                                    </svg>
                                </div>
                                <span class="text-white text-sm">Quality</span>
                            </div>
                            <div class="flex items-center space-x-2 text-gray-400">
                                <span class="text-sm" x-text="getQualityLabel()"></span>
                                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7"></path>
                                </svg>
                            </div>
                        </div>
                        
                    </div>
                    
                    <!-- Subtitles Submenu -->
                    <div x-show="activeSubmenu === 'subtitles'" class="flex-1 overflow-y-auto py-2">
                        <template x-for="subtitle in subtitleOptions" :key="subtitle.id">
                            <div class="flex items-center justify-between px-4 py-3 hover:bg-gray-700/30 transition-colors cursor-pointer"
                                 @click="settings.subtitles = subtitle.id; saveSettings()"
                                 :class="settings.subtitles === subtitle.id ? 'bg-purple-600/20' : ''">
                                <span class="text-white text-sm" x-text="subtitle.label"></span>
                                <svg x-show="settings.subtitles === subtitle.id" class="w-5 h-5 text-purple-400" fill="currentColor" viewBox="0 0 24 24">
                                    <path d="M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41L9 16.17z"></path>
                                </svg>
                            </div>
                        </template>
                    </div>
                    
                    <!-- Sleep Timer Submenu -->
                    <div x-show="activeSubmenu === 'sleepTimer'" class="flex-1 overflow-y-auto py-2">
                        <template x-for="option in sleepTimerOptions" :key="option.value">
                            <div class="flex items-center justify-between px-4 py-3 hover:bg-gray-700/30 transition-colors cursor-pointer"
                                 @click="setSleepTimer(option.value)"
                                 :class="settings.sleepTimer === option.value ? 'bg-purple-600/20' : ''">
                                <span class="text-white text-sm" x-text="option.label"></span>
                                <svg x-show="settings.sleepTimer === option.value" class="w-5 h-5 text-purple-400" fill="currentColor" viewBox="0 0 24 24">
                                    <path d="M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41L9 16.17z"></path>
                                </svg>
                            </div>
                        </template>
                    </div>
                    
                    <!-- Playback Speed Submenu -->
                    <div x-show="activeSubmenu === 'playbackSpeed'" class="flex-1 overflow-y-auto py-2">
                        <template x-for="speed in playbackSpeedOptions" :key="speed.value">
                            <div class="flex items-center justify-between px-4 py-3 hover:bg-gray-700/30 transition-colors cursor-pointer"
                                 @click="setPlaybackSpeed(speed.value)"
                                 :class="settings.playbackSpeed === speed.value ? 'bg-purple-600/20' : ''">
                                <span class="text-white text-sm" x-text="speed.label"></span>
                                <svg x-show="settings.playbackSpeed === speed.value" class="w-5 h-5 text-purple-400" fill="currentColor" viewBox="0 0 24 24">
                                    <path d="M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41L9 16.17z"></path>
                                </svg>
                            </div>
                        </template>
                    </div>
                    
                    <!-- Quality Submenu -->
                    <div x-show="activeSubmenu === 'quality'" class="flex-1 overflow-y-auto py-2">
                        <template x-for="quality in qualityOptions" :key="quality.id">
                            <div class="flex items-center justify-between px-4 py-3 hover:bg-gray-700/30 transition-colors cursor-pointer"
                                 @click="settings.quality = quality.id; saveSettings()"
                                 :class="settings.quality === quality.id ? 'bg-purple-600/20' : ''">
                                <div class="flex items-center space-x-2">
                                    <span class="text-white text-sm" x-text="quality.label"></span>
                                    <span x-show="quality.id === 'auto'" class="text-xs text-gray-500" x-text="'(' + quality.resolution + ')'"></span>
                                </div>
                                <svg x-show="settings.quality === quality.id" class="w-5 h-5 text-purple-400" fill="currentColor" viewBox="0 0 24 24">
                                    <path d="M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41L9 16.17z"></path>
                                </svg>
                            </div>
                        </template>
                    </div>
                    
                </div>
            </div>
            
            <!-- Video Info Bar -->
            <div class="flex items-center justify-between text-sm text-gray-400">
                <div class="flex items-center space-x-3">
                    <span class="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium"
                          :class="buffering ? 'bg-yellow-500/20 text-yellow-400' : 'bg-green-500/20 text-green-400'">
                        <span class="w-2 h-2 rounded-full mr-1.5"
                              :class="buffering ? 'bg-yellow-400 animate-pulse' : 'bg-green-400'"></span>
                        <span x-text="buffering ? 'Buffering' : 'Ready'"></span>
                    </span>
                    
                    <!-- Speed indicator if not normal -->
                    <span x-show="settings.playbackSpeed !== 1" 
                          class="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-purple-500/20 text-purple-400">
                        <span x-text="settings.playbackSpeed + 'x'"></span>
                    </span>
                    
                    <!-- Sleep timer countdown -->
                    <span x-show="sleepTimerRemaining > 0" 
                          class="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-blue-500/20 text-blue-400">
                        <svg class="w-3 h-3 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M20.354 15.354A9 9 0 018.646 3.646 9.003 9.003 0 0012 21a9.003 9.003 0 008.354-5.646z"></path>
                        </svg>
                        <span x-text="formatTime(sleepTimerRemaining)"></span>
                    </span>
                </div>
                <div class="text-xs text-gray-500 truncate max-w-md" title="{{ video_url }}">
                    {{ video_url[:60] }}{{ '...' if video_url|length > 60 else '' }}
                </div>
            </div>
            
            <!-- Error Message Container -->
            <div x-show="error" x-transition class="bg-red-500/20 border border-red-500 text-red-400 px-4 py-3 rounded-lg">
                <p class="font-semibold">Playback Error</p>
                <p class="text-sm" x-text="errorMessage"></p>
            </div>
        </div>
    ''', video_url=video_url, encoded_url=encoded_url)


@stream_bp.route('/stream')
def stream_video():
    """
    Video streaming endpoint with Range request support.
    
    Acts as a proxy between client and remote video server.
    Supports HTTP Range requests for seeking.
    
    Query Parameters:
        url: URL-encoded remote video URL
    """
    # Get the video URL from query parameters
    encoded_url = request.args.get('url', '')
    if not encoded_url:
        return jsonify({'error': 'No URL provided'}), 400
    
    # Decode the URL
    try:
        video_url = urllib.parse.unquote(encoded_url)
    except Exception:
        return jsonify({'error': 'Invalid URL encoding'}), 400
    
    # Check URL type
    url_type = get_url_type(video_url)
    
    if url_type == 'youtube':
        # YouTube requires special handling - return error with helpful message
        return jsonify({
            'error': 'YouTube videos cannot be streamed directly',
            'message': 'YouTube uses proprietary streaming. Try using a direct video URL (.mp4, .webm, etc.)',
            'suggestion': 'Use a direct download link or video hosting service that provides direct URLs'
        }), 400
    
    # Get Range header from client request (for seeking)
    range_header = request.headers.get('Range')
    
    try:
        # Stream the video content
        generator, response_headers, status_code = stream_video_chunk(video_url, range_header)
        
        # Create streaming response
        response = Response(
            stream_with_context(generator),
            status=status_code,
            mimetype=response_headers.get('Content-Type', 'video/mp4')
        )
        
        # Set response headers
        for key, value in response_headers.items():
            response.headers[key] = value
        
        # Add CORS headers for cross-origin requests
        response.headers['Access-Control-Allow-Origin'] = '*'
        response.headers['Access-Control-Allow-Headers'] = 'Range'
        response.headers['Access-Control-Expose-Headers'] = 'Content-Range, Content-Length, Accept-Ranges'
        
        return response
        
    except StreamingError as e:
        return jsonify({'error': str(e)}), 502
    except Exception as e:
        return jsonify({'error': f'Streaming failed: {str(e)}'}), 500


@stream_bp.route('/stream/info')
def stream_info():
    """
    Get information about a video URL before streaming.
    
    Query Parameters:
        url: URL-encoded remote video URL
    """
    encoded_url = request.args.get('url', '')
    if not encoded_url:
        return jsonify({'error': 'No URL provided'}), 400
    
    try:
        video_url = urllib.parse.unquote(encoded_url)
        url_type = get_url_type(video_url)
        
        if url_type == 'youtube':
            video_id = extract_youtube_id(video_url)
            return jsonify({
                'type': 'youtube',
                'video_id': video_id,
                'streamable': False,
                'message': 'YouTube videos require special handling'
            })
        
        # Try to get video info
        try:
            info = get_video_info(video_url)
            return jsonify({
                'type': url_type,
                'streamable': True,
                'content_type': info['content_type'],
                'content_length': info['content_length'],
                'supports_range': info['supports_range'],
                'final_url': info['final_url']
            })
        except StreamingError as e:
            return jsonify({
                'type': url_type,
                'streamable': False,
                'error': str(e)
            }), 400
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500
