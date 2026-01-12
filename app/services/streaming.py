"""
Streaming Service
=================
Handles video streaming from remote URLs with Range request support.

This service acts as a proxy between the client and the remote video server,
enabling progressive streaming without downloading the full file.
"""

import requests
from typing import Generator, Tuple, Optional, Dict
import re


# Chunk size for streaming (64KB provides good balance between latency and efficiency)
CHUNK_SIZE = 64 * 1024  # 64KB

# Default headers to mimic a browser request
DEFAULT_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': '*/*',
    'Accept-Language': 'en-US,en;q=0.9',
    'Accept-Encoding': 'identity',  # Don't accept compressed for video streaming
    'Connection': 'keep-alive',
}

# Timeout settings
CONNECT_TIMEOUT = 10  # seconds
READ_TIMEOUT = 30  # seconds


class StreamingError(Exception):
    """Custom exception for streaming errors"""
    pass


def get_video_info(url: str) -> Dict:
    """
    Fetch video metadata from remote URL using HEAD request.
    
    Args:
        url: Remote video URL
        
    Returns:
        Dict containing content_length, content_type, accept_ranges
    """
    try:
        response = requests.head(
            url, 
            headers=DEFAULT_HEADERS,
            timeout=(CONNECT_TIMEOUT, READ_TIMEOUT),
            allow_redirects=True
        )
        response.raise_for_status()
        
        return {
            'content_length': int(response.headers.get('Content-Length', 0)),
            'content_type': response.headers.get('Content-Type', 'video/mp4'),
            'accept_ranges': response.headers.get('Accept-Ranges', 'none'),
            'supports_range': response.headers.get('Accept-Ranges', '').lower() == 'bytes',
            'final_url': response.url  # After redirects
        }
    except requests.RequestException as e:
        raise StreamingError(f"Failed to fetch video info: {str(e)}")


def stream_video_chunk(
    url: str, 
    range_header: Optional[str] = None
) -> Tuple[Generator[bytes, None, None], Dict[str, str], int]:
    """
    Stream video content from remote URL with optional Range support.
    
    Args:
        url: Remote video URL
        range_header: Optional HTTP Range header from client request
        
    Returns:
        Tuple of (generator, response_headers, status_code)
    """
    headers = DEFAULT_HEADERS.copy()
    
    # Forward Range header if provided
    if range_header:
        headers['Range'] = range_header
    
    try:
        response = requests.get(
            url,
            headers=headers,
            stream=True,  # Critical: Don't load entire file into memory
            timeout=(CONNECT_TIMEOUT, READ_TIMEOUT),
            allow_redirects=True
        )
        response.raise_for_status()
        
        # Determine status code (206 for partial content, 200 for full)
        status_code = response.status_code
        
        # Build response headers
        response_headers = {
            'Content-Type': response.headers.get('Content-Type', 'video/mp4'),
            'Accept-Ranges': 'bytes',
        }
        
        # Include Content-Length if available
        if 'Content-Length' in response.headers:
            response_headers['Content-Length'] = response.headers['Content-Length']
        
        # Include Content-Range for partial responses
        if 'Content-Range' in response.headers:
            response_headers['Content-Range'] = response.headers['Content-Range']
        
        # Generator function to yield chunks
        def generate():
            try:
                for chunk in response.iter_content(chunk_size=CHUNK_SIZE):
                    if chunk:
                        yield chunk
            except requests.RequestException as e:
                print(f"Streaming error: {e}")
            finally:
                response.close()
        
        return generate(), response_headers, status_code
        
    except requests.RequestException as e:
        raise StreamingError(f"Failed to stream video: {str(e)}")


def is_direct_video_url(url: str) -> bool:
    """
    Check if URL points directly to a video file.
    
    Args:
        url: URL to check
        
    Returns:
        True if URL appears to be a direct video link
    """
    video_extensions = ['.mp4', '.webm', '.mkv', '.avi', '.mov', '.m4v', '.ogg', '.ogv']
    url_lower = url.lower().split('?')[0]  # Remove query params
    return any(url_lower.endswith(ext) for ext in video_extensions)


def is_youtube_url(url: str) -> bool:
    """
    Check if URL is a YouTube video.
    
    Args:
        url: URL to check
        
    Returns:
        True if URL is a YouTube video
    """
    youtube_patterns = [
        r'(youtube\.com/watch\?v=)',
        r'(youtu\.be/)',
        r'(youtube\.com/embed/)',
        r'(youtube\.com/v/)',
    ]
    return any(re.search(pattern, url) for pattern in youtube_patterns)


def extract_youtube_id(url: str) -> Optional[str]:
    """
    Extract video ID from YouTube URL.
    
    Args:
        url: YouTube URL
        
    Returns:
        Video ID or None
    """
    patterns = [
        r'(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/embed/|youtube\.com/v/)([a-zA-Z0-9_-]{11})',
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


def get_url_type(url: str) -> str:
    """
    Determine the type of video URL.
    
    Args:
        url: Video URL
        
    Returns:
        'direct', 'youtube', or 'unknown'
    """
    if is_youtube_url(url):
        return 'youtube'
    elif is_direct_video_url(url):
        return 'direct'
    else:
        return 'unknown'
