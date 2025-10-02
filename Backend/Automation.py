from AppOpener import close, open as appopen
from webbrowser import open as webopen
from dotenv import dotenv_values
from rich import print
from groq import Groq
import webbrowser
import subprocess
import requests
import keyboard
import asyncio
import urllib.parse
import os

# ==========================================================
# Load environment variables
# ==========================================================
env_var = dotenv_values('.env')
GroqApiKey = env_var.get('GROQ_API_KEY') or env_var.get('GroqApiKey')
Username = env_var.get('Username', 'Assistant')

# Initialize Groq client if API key is available
client = None
if GroqApiKey:
    try:
        client = Groq(api_key=GroqApiKey)
        print(f"[INFO] Groq client initialized successfully")
    except Exception as e:
        print(f"[WARNING] Failed to initialize Groq client: {e}")
else:
    print("[WARNING] No Groq API key found. Content generation will be disabled.")

# ==========================================================
# Enhanced Google Search
# ==========================================================
def GoogleSearch(topic: str) -> bool:
    """Open Google search in browser with the given topic"""
    try:
        search_query = topic.strip()
        if not search_query:
            print("[ERROR] Empty search query")
            return False
            
        encoded_query = urllib.parse.quote_plus(search_query)
        search_url = f"https://www.google.com/search?q={encoded_query}"
        
        print(f"[INFO] Searching Google for: {search_query}")
        webbrowser.open(search_url)
        return True
    except Exception as e:
        print(f"[ERROR] GoogleSearch failed: {e}")
        return False

# ==========================================================
# Enhanced YouTube Functions
# ==========================================================
def YouTubeSearch(topic: str) -> bool:
    """Open YouTube search in browser"""
    try:
        search_query = topic.strip()
        if not search_query:
            return False
            
        encoded_query = urllib.parse.quote_plus(search_query)
        youtube_url = f"https://www.youtube.com/results?search_query={encoded_query}"
        
        print(f"[INFO] Searching YouTube for: {search_query}")
        webbrowser.open(youtube_url)
        return True
    except Exception as e:
        print(f"[ERROR] YouTubeSearch failed: {e}")
        return False

def PlayYoutube(query: str) -> bool:
    """Play a video on YouTube using pywhatkit for direct video play"""
    try:
        search_query = query.strip()
        if not search_query:
            return False
            
        # Try using pywhatkit for direct video playback
        try:
            import pywhatkit
            pywhatkit.playonyt(search_query)
            print(f"[SUCCESS] Playing on YouTube: {search_query}")
            return True
        except ImportError:
            print("[INFO] pywhatkit not available, using regular search")
            # Fallback to search
            return YouTubeSearch(search_query)
            
    except Exception as e:
        print(f"[ERROR] PlayYoutube failed: {e}")
        return YouTubeSearch(query)  # Final fallback

# ==========================================================
# Website Opening Function
# ==========================================================
def OpenWebsite(site: str) -> bool:
    """Open specific websites in browser"""
    try:
        site = site.lower().strip()
        
        # Map common site names to URLs
        website_map = {
            'facebook': 'https://facebook.com',
            'fb': 'https://facebook.com',
            'instagram': 'https://instagram.com',
            'insta': 'https://instagram.com', 
            'twitter': 'https://twitter.com',
            'x': 'https://x.com',
            'youtube': 'https://youtube.com',
            'yt': 'https://youtube.com',
            'gmail': 'https://gmail.com',
            'google': 'https://google.com',
            'github': 'https://github.com',
            'linkedin': 'https://linkedin.com',
            'whatsapp': 'https://web.whatsapp.com',
            'reddit': 'https://reddit.com'
        }
        
        # Check if it's a mapped website
        if site in website_map:
            url = website_map[site]
            webbrowser.open(url)
            print(f"[SUCCESS] Opened website: {url}")
            return True
        else:
            # Try as generic website
            if not site.startswith(('http://', 'https://')):
                if '.' in site:
                    url = f"https://{site}"
                else:
                    url = f"https://www.{site}.com"
            else:
                url = site
                
            webbrowser.open(url)
            print(f"[SUCCESS] Opened website: {url}")
            return True
            
    except Exception as e:
        print(f"[ERROR] Failed to open website {site}: {e}")
        return False

# ==========================================================
# Folder Opening Function
# ==========================================================
def OpenFolder(folder_path: str) -> bool:
    """Open specific folders in file explorer"""
    try:
        folder_path = folder_path.strip()
        
        # Common folders mapping
        common_folders = {
            'documents': os.path.expanduser('~/Documents'),
            'downloads': os.path.expanduser('~/Downloads'),
            'desktop': os.path.expanduser('~/Desktop'),
            'pictures': os.path.expanduser('~/Pictures'),
            'music': os.path.expanduser('~/Music'),
            'videos': os.path.expanduser('~/Videos'),
        }
        
        # Check if it's a common folder
        if folder_path.lower() in common_folders:
            actual_path = common_folders[folder_path.lower()]
        else:
            # Try as direct path or folder name
            if os.path.exists(folder_path):
                actual_path = folder_path
            else:
                # Search in common locations
                search_locations = [
                    os.path.expanduser('~/Desktop'),
                    os.path.expanduser('~/Documents'),
                    os.path.expanduser('~/Downloads')
                ]
                
                actual_path = None
                for location in search_locations:
                    potential_path = os.path.join(location, folder_path)
                    if os.path.exists(potential_path):
                        actual_path = potential_path
                        break
                
                if not actual_path:
                    print(f"[ERROR] Folder not found: {folder_path}")
                    return False
        
        # Open folder in file explorer
        if os.name == 'nt':  # Windows
            os.startfile(actual_path)
        else:  # macOS/Linux
            subprocess.run(['open', actual_path] if os.name == 'posix' else ['xdg-open', actual_path])
        
        print(f"[SUCCESS] Opened folder: {actual_path}")
        return True
        
    except Exception as e:
        print(f"[ERROR] Failed to open folder {folder_path}: {e}")
        return False

# ==========================================================
# Enhanced App Opening
# ==========================================================
def OpenApp(app: str) -> bool:
    """Open application, website, or folder based on context"""
    try:
        app_lower = app.lower().strip()
        
        # First check if it's a website
        website_keywords = ['.com', '.org', '.net', 'http', 'www.', 'facebook', 'instagram', 'twitter', 'youtube', 'linkedin']
        if any(keyword in app_lower for keyword in website_keywords):
            return OpenWebsite(app)
        
        # Check if it's a folder (common indicators)
        folder_indicators = ['folder', 'directory', 'documents', 'downloads', 'desktop', 'pictures']
        if any(indicator in app_lower for indicator in folder_indicators):
            folder_name = app_lower.replace('folder', '').replace('directory', '').strip()
            return OpenFolder(folder_name if folder_name else app)
        
        # Check for specific folder names
        if app_lower in ['fyp', 'project', 'projects', 'work']:
            return OpenFolder(app)
        
        # Try to open as application
        try:
            appopen(app, match_closest=True, output=False, throw_error=False)
            print(f"[SUCCESS] Opened application: {app}")
            return True
        except Exception as app_error:
            print(f"[INFO] App not found, trying as website: {app}")
            return OpenWebsite(app)
            
    except Exception as e:
        print(f"[ERROR] OpenApp failed for {app}: {e}")
        return False

# ==========================================================
# AI Content Writer (with better error handling)
# ==========================================================
def Content(topic: str) -> bool:
    """Generate content via AI and open in Notepad."""
    if not client:
        print("[ERROR] Groq client not available for content generation")
        print("[INFO] This could mean: 1) No API key, 2) Invalid key, 3) Out of tokens")
        print("[INFO] Check your .env file and ensure GROQ_API_KEY is valid")
        return False

    def open_in_notepad(file: str):
        try:
            subprocess.Popen(['notepad.exe', file])
            return True
        except Exception as e:
            print(f"[ERROR] Failed to open notepad: {e}")
            return False

    def content_writer_ai(prompt: str) -> str:
        try:
            messages = [{
                "role": "system", 
                "content": f"You are a professional content writer. Write comprehensive, well-structured content about: {prompt}"
            }]
            
            completion = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=messages,
                max_tokens=800,
                temperature=0.7,
            )
            
            answer = completion.choices[0].message.content
            return answer or f"Content about {prompt}"
        except Exception as e:
            print(f"[ERROR] AI content generation failed: {e}")
            return f"Could not generate content due to API error: {str(e)}"

    try:
        os.makedirs("Data", exist_ok=True)
        
        topic_str = topic.replace("content", "").replace("write", "").replace("about", "").strip()
        if not topic_str:
            topic_str = "general_content"
            
        print(f"[INFO] Generating content about: {topic_str}")
        content_by_ai = content_writer_ai(topic_str)

        file_name = f"Data/{topic_str.lower().replace(' ', '_')}_content.txt"
        with open(file_name, "w", encoding="utf-8") as f:
            f.write(f"Content about: {topic_str}\n")
            f.write("=" * 50 + "\n\n")
            f.write(content_by_ai)

        print(f"[SUCCESS] Content written to: {file_name}")
        open_in_notepad(file_name)
        return True
    except Exception as e:
        print(f"[ERROR] Content generation failed: {e}")
        return False

def CloseApp(app_name: str) -> bool:
    """Close application"""
    if app_name.lower() in ['chrome', 'browser', 'web browser']:
        print("[INFO] Skipping browser close for safety.")
        return True

    try:
        close(app_name, match_closest=True, output=False, throw_error=False)
        print(f"[SUCCESS] Closed {app_name} via AppOpener.")
        return True
    except Exception as e:
        print(f"[INFO] AppOpener failed, trying taskkill: {e}")
        try:
            process_names = [
                app_name + ".exe",
                app_name.lower() + ".exe",
            ]
            
            for proc_name in process_names:
                try:
                    result = subprocess.run(
                        f"taskkill /f /im {proc_name}", 
                        shell=True, 
                        capture_output=True, 
                        text=True,
                        timeout=10
                    )
                    if result.returncode == 0:
                        print(f"[SUCCESS] Force closed {proc_name}")
                        return True
                except:
                    continue
                    
            print(f"[ERROR] Could not close {app_name}")
            return False
        except Exception as task_error:
            print(f"[ERROR] Taskkill failed: {task_error}")
            return False

def System(command: str) -> bool:
    """Execute system commands"""
    mapping = {
        "mute": "volume mute",
        "unmute": "volume mute", 
        "volume up": "volume up",
        "volume down": "volume down",
    }
    
    cmd_lower = command.lower().strip()
    if cmd_lower in mapping:
        try:
            keyboard.press_and_release(mapping[cmd_lower])
            print(f"[SUCCESS] Executed system command: {command}")
            return True
        except Exception as e:
            print(f"[ERROR] System command failed: {e}")
            return False
    else:
        print(f"[WARN] Unknown system command: {command}")
        return False

# ==========================================================
# Enhanced Command Parser with Multiple Command Support
# ==========================================================
def parse_commands(command: str) -> list[tuple[str, str]]:
    """Parse natural language command and return list of (action, target) pairs"""
    command = command.lower().strip()
    commands = []
    
    # Handle multiple commands with "and"
    if ' and ' in command:
        parts = command.split(' and ')
        for part in parts:
            commands.extend(parse_commands(part.strip()))
        return commands
    
    # Handle comma-separated commands
    if ',' in command:
        parts = command.split(',')
        for part in parts:
            commands.extend(parse_commands(part.strip()))
        return commands
    
    # Single command parsing
    action, target = 'unknown', command
    
    # Open commands
    open_keywords = ['open', 'launch', 'start']
    for keyword in open_keywords:
        if keyword in command:
            target = command.split(keyword, 1)[1].strip()
            action = 'open'
            break
    
    # Close commands  
    close_keywords = ['close', 'exit', 'quit', 'stop']
    for keyword in close_keywords:
        if keyword in command:
            target = command.split(keyword, 1)[1].strip()
            action = 'close'
            break
    
    # Search commands
    search_patterns = [
        ('search google for', 'google_search'),
        ('google search for', 'google_search'), 
        ('search for', 'google_search'),
        ('search youtube for', 'youtube_search'),
        ('youtube search for', 'youtube_search'),
    ]
    
    for pattern, action_type in search_patterns:
        if pattern in command:
            target = command.split(pattern, 1)[1].strip()
            action = action_type
            break
    
    # Play commands
    if any(word in command for word in ['play', 'watch']):
        for word in ['play', 'watch']:
            if word in command:
                target = command.split(word, 1)[1].strip()
                # Remove "on youtube" if present
                target = target.replace('on youtube', '').strip()
                action = 'play'
                break
    
    # Content commands
    content_patterns = ['write about', 'content about', 'generate content about']
    for pattern in content_patterns:
        if pattern in command:
            target = command.split(pattern, 1)[1].strip()
            action = 'content'
            break
    
    # System commands
    if any(word in command for word in ['volume', 'mute', 'unmute']):
        if 'volume up' in command or 'increase volume' in command:
            action, target = 'system', 'volume up'
        elif 'volume down' in command or 'decrease volume' in command:
            action, target = 'system', 'volume down'
        elif 'mute' in command:
            action, target = 'system', 'mute'
        elif 'unmute' in command:
            action, target = 'system', 'unmute'
    
    if action != 'unknown':
        commands.append((action, target))
    
    return commands

# ==========================================================
# Command execution
# ==========================================================
async def execute_single_command(action: str, target: str) -> bool:
    """Execute a single parsed command"""
    try:
        if action == 'open':
            return OpenApp(target)
        elif action == 'close':
            return CloseApp(target)
        elif action == 'play':
            return PlayYoutube(target)
        elif action == 'content':
            return Content(target)
        elif action == 'google_search':
            return GoogleSearch(target)
        elif action == 'youtube_search':
            return YouTubeSearch(target)
        elif action == 'system':
            return System(target)
        else:
            print(f"[WARN] Unknown action: {action} for: {target}")
            return False
    except Exception as e:
        print(f"[ERROR] Command execution failed: {e}")
        return False

async def Automation(commands) -> bool:
    """Main automation function"""
    try:
        if isinstance(commands, str):
            command_list = [commands]
        elif isinstance(commands, list):
            command_list = commands
        else:
            return False
        
        all_commands = []
        
        # Parse all commands first
        for command in command_list:
            parsed_commands = parse_commands(command)
            all_commands.extend(parsed_commands)
        
        if not all_commands:
            print("[ERROR] No valid commands found")
            return False
        
        # Execute commands
        results = []
        for i, (action, target) in enumerate(all_commands):
            print(f"\n[{i+1}/{len(all_commands)}] Executing: {action} '{target}'")
            result = await execute_single_command(action, target)
            results.append(result)
            await asyncio.sleep(1)  # Small delay between commands
        
        return any(results)
        
    except Exception as e:
        print(f"[ERROR] Automation failed: {e}")
        return False

# ==========================================================
# Test function
# ==========================================================
async def test_automation():
    """Test all automation functions"""
    test_commands = [
        "open facebook and instagram",
        "play shape of you",
        "search google for python tutorials", 
        "open documents folder",
        "write about artificial intelligence",
        "volume up"
    ]
    
    print("🧪 TESTING AUTOMATION MODULE...")
    for command in test_commands:
        print(f"\n{'='*50}")
        print(f"Testing: {command}")
        print('='*50)
        success = await Automation(command)
        print(f"Result: {'✅ PASS' if success else '❌ FAIL'}")
        await asyncio.sleep(3)

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        command = " ".join(sys.argv[1:])
        asyncio.run(Automation(command))
    else:
        print("🤖 ENHANCED AUTOMATION MODULE READY")
        print("Supported: open websites/apps/folders, play videos, search, content generation")
        
        # Run comprehensive tests
        print("\nRunning comprehensive tests...")
        asyncio.run(test_automation())
        
        # Interactive mode
        print("\n🎯 INTERACTIVE MODE - Try commands like:")
        print("  'open facebook and instagram'")
        print("  'play shape of you'") 
        print("  'open documents folder'")
        print("  'search google for python tutorials'")
        
        try:
            while True:
                user_input = input("\n💬 Enter command (or 'exit'): ").strip()
                if user_input.lower() in ['exit', 'quit', 'bye']:
                    print("Goodbye 👋")
                    break
                if user_input:
                    asyncio.run(Automation(user_input))
        except KeyboardInterrupt:
            print("\nGoodbye 👋")