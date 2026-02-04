import warnings
warnings.filterwarnings("ignore", category=FutureWarning)

import cv2
import torch
import face_recognition
import numpy as np
import requests
from vosk import Model, KaldiRecognizer
import sounddevice as sd
import json
import queue
import sys
import threading
import time
from datetime import datetime
import pvporcupine
import pyaudio
import struct
import noisereduce as nr
import pickle
import pyttsx3
import re
import os
import base64
from PIL import Image
import io
import gc
import aiohttp
import asyncio
from datetime import datetime, timedelta
import feedparser
from cachetools import TTLCache

# Optional: pythoncom (recommended on Windows)
try:
    import pythoncom
    HAVE_PYWIN32 = True
except Exception:
    HAVE_PYWIN32 = False

# ------------------ OPTIMIZED CONFIG ------------------
ENCODINGS_PATH = "encodings.pickle"
VOSK_MODEL_PATH = r"C:\Users\Samir\Desktop\Project\vosk-model-en-in-0.5"
WAKE_PPN_PATH = r"C:\Users\Samir\Desktop\Project\model\Hey-Robo_en_windows_v3_0_0.ppn"
PV_ACCESS_KEY = "e2JHVW/axfBr8zRqCSBtVlnIQAdruq6k3u/P8Avt7nj6wwv/Rb6XnA=="
CHAT_HISTORY_PATH = "chat_history.jsonl"

# ðŸŒ REAL-TIME DATA API KEYS
NEWSAPI_KEY = "ade5be88df9e408e954bb03241f8c320"
OPENWEATHER_KEY = "f43b9dc9ae7a16c5a85949f939e6f06d"
SERP_API_KEY = "a4401e9f3dec58121de26266a0a99de1ca473f4b92f0e7188a540a1e97f65082"

# LLaVA Vision Model Configuration
OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "llava:7b"
USE_VISION = True

# Performance Optimizations
CAMERA_WIDTH = 1280
CAMERA_HEIGHT = 720
CAMERA_FPS = 30
DISPLAY_SKIP_FRAMES = 1
PROCESSING_SKIP_FRAMES = 3
VISION_FRAME_SIZE = (640, 480)

# Hardware Settings
YOLO_DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
CV_SCALER = 3
OBJECT_DETECTION_INTERVAL = 8
FACE_RECOGNITION_TOLERANCE = 0.6
FACE_UPSAMPLE_TIMES = 1

# Timing Settings
STT_TIMEOUT = 5.0
LLM_TIMEOUT = 30  # Increased for real-time data processing
TTS_MAX_CHARS = 400  # Increased for longer responses

# Face Enrollment Config
FACE_ENROLLMENT_PHRASES = [
    "say my name", "learn my face", "remember me", "who am i",
    "add my face", "enroll my face", "teach me my name"
]
ENROLLMENT_CAPTURE_COUNT = 5
ENROLLMENT_PHOTOS_DIR = "enrollment_photos"
ENROLLMENT_DELAY = 3.0

# ------------------ GLOBAL STATE ------------------
state_lock = threading.Lock()
stop_event = threading.Event()
interaction_active = threading.Event()
enrollment_active = threading.Event()

latest_frame = None
processed_frame = None
latest_recognized_faces = "no faces"
latest_object_list = "no objects"
tts_queue = queue.Queue()
tts_is_speaking = threading.Event()

frame_processing_count = 0
conversation_history = []

print("INFO: Initializing Enhanced RoboFriend with Real-Time Data...")

# Create directories
if not os.path.exists(ENROLLMENT_PHOTOS_DIR):
    os.makedirs(ENROLLMENT_PHOTOS_DIR)

# ------------------ ðŸŒ REAL-TIME DATA SYSTEMS ------------------

class NewsAPIClient:
    def __init__(self, api_key):
        self.api_key = api_key
        self.base_url = "https://newsapi.org/v2"
        self.cache = TTLCache(maxsize=50, ttl=300)  # 5-minute cache
    
    async def get_headlines(self, query="", category="general", count=3):
        cache_key = f"news_{query}_{category}_{count}"
        if cache_key in self.cache:
            print("ðŸ“° Using cached news data")
            return self.cache[cache_key]
        
        async with aiohttp.ClientSession() as session:
            try:
                if query:
                    url = f"{self.base_url}/everything"
                    params = {
                        'apiKey': self.api_key,
                        'q': query,
                        'language': 'en',
                        'sortBy': 'publishedAt',
                        'pageSize': count
                    }
                else:
                    url = f"{self.base_url}/top-headlines"
                    params = {
                        'apiKey': self.api_key,
                        'category': category,
                        'language': 'en',
                        'country': 'us',
                        'pageSize': count
                    }
                
                async with session.get(url, params=params, timeout=10) as response:
                    if response.status == 200:
                        data = await response.json()
                        articles = []
                        for article in data.get('articles', [])[:count]:
                            if article.get('title') and article.get('title') != '[Removed]':
                                articles.append({
                                    'title': article['title'],
                                    'description': article.get('description', ''),
                                    'source': article.get('source', {}).get('name', 'Unknown'),
                                    'publishedAt': article.get('publishedAt', '')
                                })
                        
                        self.cache[cache_key] = articles
                        print(f"ðŸ“° Fetched {len(articles)} news articles")
                        return articles
                    else:
                        print(f"News API error: {response.status}")
                        return []
            except Exception as e:
                print(f"News API error: {e}")
                return []

class WeatherAPIClient:
    def __init__(self, api_key):
        self.api_key = api_key
        self.base_url = "https://api.openweathermap.org/data/2.5"
        self.cache = TTLCache(maxsize=20, ttl=600)  # 10-minute cache
    
    async def get_current_weather(self, location="New York"):
        cache_key = f"weather_{location.lower()}"
        if cache_key in self.cache:
            print("ðŸŒ¤ï¸ Using cached weather data")
            return self.cache[cache_key]
        
        async with aiohttp.ClientSession() as session:
            try:
                url = f"{self.base_url}/weather"
                params = {
                    'q': location,
                    'appid': self.api_key,
                    'units': 'metric'
                }
                
                async with session.get(url, params=params, timeout=10) as response:
                    if response.status == 200:
                        data = await response.json()
                        weather_data = {
                            'location': data['name'],
                            'country': data['sys'].get('country', ''),
                            'temperature': round(data['main']['temp']),
                            'feels_like': round(data['main']['feels_like']),
                            'description': data['weather'][0]['description'].title(),
                            'humidity': data['main']['humidity'],
                            'wind_speed': data.get('wind', {}).get('speed', 0)
                        }
                        
                        self.cache[cache_key] = weather_data
                        print(f"ðŸŒ¤ï¸ Fetched weather for {weather_data['location']}")
                        return weather_data
                    else:
                        print(f"Weather API error: {response.status}")
                        return None
            except Exception as e:
                print(f"Weather API error: {e}")
                return None

class EnhancedRoboFriend:
    def __init__(self):
        self.news_client = NewsAPIClient(NEWSAPI_KEY)
        self.weather_client = WeatherAPIClient(OPENWEATHER_KEY)
        self.intent_patterns = {
            "news":     ["news", "latest", "recent", "today", "breaking", "headlines", "current events", "what's happening"],
            "weather":  ["weather", "temperature", "rain", "sunny", "forecast", "climate", "hot", "cold"],
            "vision":   ["see", "look", "describe", "what am i", "analyze", "camera", "show me", "what do you see"],
            "greeting": ["hello", "hi", "hey", "good morning", "good evening"],
            "name":     ["my name", "who am i", "do you know me", "recognize me"],
            "time":     ["time", "what time", "clock", "date"]
        }

    def classify_intent(self, user_text: str):  # â¬…ï¸ removed has_image param
        """Return list of intents purely from user text"""
        intents = set()
        text_lower = user_text.lower().strip()
        for intent, keywords in self.intent_patterns.items():
            if any(kw in text_lower for kw in keywords):
                intents.add(intent)
        # vision is already covered above; do NOT auto-add
        return list(intents) if intents else ["general"]

# --- call site update ---
# BEFORE: intents = enhanced_assistant.classify_intent(user_text, has_image=(current_frame is not None))
# AFTER :
        intents = enhanced_assistant.classify_intent(user_text)
    
    def extract_location_from_text(self, text):
        """Extract location from weather queries"""
        text_lower = text.lower()
        
        # Common patterns
        weather_patterns = [
            "weather in ", "weather for ", "temperature in ", "forecast for ",
            "climate in ", "how's the weather in ", "what's the weather like in "
        ]
        
        for pattern in weather_patterns:
            if pattern in text_lower:
                location_part = text_lower.split(pattern, 1)[1].strip()
                # Take first few words as location
                location_words = location_part.split()[:3]
                return " ".join(location_words).title()
        
        # Default locations for different contexts
        return "New York"  # Default
    
    def extract_news_topic(self, text):
        """Extract specific topic from news queries"""
        text_lower = text.lower()
        
        # Remove common news words
        stop_words = ["news", "latest", "recent", "about", "on", "today", "breaking"]
        words = text_lower.split()
        
        # Filter out stop words
        topic_words = [word for word in words if word not in stop_words and len(word) > 2]
        
        return " ".join(topic_words[:3]) if topic_words else ""
    
    async def gather_real_time_data(self, intents, user_text):
        """Gather relevant real-time data based on user intents"""
        data = {}
        
        try:
            if "news" in intents:
                print("ðŸŒ Fetching news data...")
                news_topic = self.extract_news_topic(user_text)
                data['news'] = await self.news_client.get_headlines(query=news_topic, count=3)
            
            if "weather" in intents:
                print("ðŸŒ Fetching weather data...")
                location = self.extract_location_from_text(user_text)
                data['weather'] = await self.weather_client.get_current_weather(location)
            
            if "time" in intents:
                data['time'] = datetime.now().strftime("%I:%M %p on %A, %B %d, %Y")
            
        except Exception as e:
            print(f"Error gathering real-time data: {e}")
        
        return data
    
    def format_real_time_data(self, data):
        """Format real-time data for LLM context"""
        formatted_parts = []
        
        if data.get('news'):
            news_items = []
            for item in data['news'][:3]:
                title = item['title'][:100] + "..." if len(item['title']) > 100 else item['title']
                news_items.append(f"â€¢ {title} ({item['source']})")
            
            if news_items:
                formatted_parts.append("ðŸ”´ LATEST NEWS:\n" + "\n".join(news_items))
        
        if data.get('weather'):
            weather = data['weather']
            weather_text = (f"ðŸŒ¤ï¸ WEATHER in {weather['location']}: "
                          f"{weather['temperature']}Â°C, {weather['description']}, "
                          f"feels like {weather['feels_like']}Â°C, "
                          f"humidity {weather['humidity']}%")
            formatted_parts.append(weather_text)
        
        if data.get('time'):
            formatted_parts.append(f"ðŸ• CURRENT TIME: {data['time']}")
        
        return "\n\n".join(formatted_parts)

# Initialize enhanced assistant
enhanced_assistant = EnhancedRoboFriend()

# ------------------ [Previous functions remain the same] ------------------
# Face enrollment, TTS, camera, vision processing functions stay exactly the same
# I'll just include the key modified functions:

def clear_tts_queue():
    try:
        while not tts_queue.empty():
            tts_queue.get_nowait()
    except queue.Empty:
        pass

def speak_immediate(text):
    clear_tts_queue()
    tts_queue.put(text)
    time.sleep(0.5)
    while tts_is_speaking.is_set():
        time.sleep(0.1)
    time.sleep(0.3)

def detect_enrollment_request(user_text):
    user_text_lower = user_text.lower().strip()
    return any(phrase in user_text_lower for phrase in FACE_ENROLLMENT_PHRASES)

def get_user_name_via_voice():
    attempts = 0
    max_attempts = 3
    
    while attempts < max_attempts:
        speak_immediate("What's your name? Please speak clearly.")
        user_name = listen_for_command(timeout=8)
        
        if user_name and len(user_name.strip()) > 1:
            name_parts = user_name.strip().split()
            if len(name_parts) >= 1:
                name = " ".join(name_parts[:2]).title()
                speak_immediate(f"I heard your name as {name}. Is that correct? Say yes to confirm.")
                confirmation = listen_for_command(timeout=5)
                
                if confirmation and ("yes" in confirmation.lower() or "correct" in confirmation.lower()):
                    speak_immediate(f"Perfect! Nice to meet you, {name}!")
                    return name
                else:
                    speak_immediate("Let me try again.")
                    attempts += 1
            else:
                speak_immediate("I didn't catch a clear name. Let me try again.")
                attempts += 1
        else:
            speak_immediate("I couldn't hear your name clearly. Please try again.")
            attempts += 1
    
    speak_immediate("I'm having trouble getting your name. Please try again later.")
    return None

def capture_enrollment_photos_fixed(name):
    enrollment_images = []
    successful_captures = 0
    
    speak_immediate(f"Perfect {name}! I'll take {ENROLLMENT_CAPTURE_COUNT} photos of you.")
    speak_immediate("Please look at the camera. I'll give you clear instructions for each photo.")
    
    instructions = [
        "Look straight at the camera",
        "Turn your head slightly to the left", 
        "Turn your head slightly to the right",
        "Look straight again",
        "Tilt your chin up slightly"
    ]
    
    try:
        for i in range(ENROLLMENT_CAPTURE_COUNT):
            instruction = instructions[i] if i < len(instructions) else "Look at the camera"
            
            speak_immediate(f"Photo {i+1} of {ENROLLMENT_CAPTURE_COUNT}. {instruction}")
            time.sleep(1.5)
            
            speak_immediate("Hold still... capturing now!")
            time.sleep(0.5)
            
            current_frame = None
            with state_lock:
                if latest_frame is not None:
                    current_frame = latest_frame.copy()
            
            if current_frame is not None:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"{name}_{timestamp}_{i+1}.jpg"
                filepath = os.path.join(ENROLLMENT_PHOTOS_DIR, filename)
                
                try:
                    cv2.imwrite(filepath, current_frame)
                    enrollment_images.append(current_frame.copy())
                    successful_captures += 1
                    speak_immediate("Got it!")
                    print(f"INFO: Saved enrollment photo: {filepath}")
                except Exception as e:
                    print(f"ERROR saving photo {i+1}: {e}")
                    speak_immediate("Photo issue, but continuing...")
            else:
                speak_immediate("Can't see you clearly. Please check your camera position.")
                print(f"WARNING: No frame available for photo {i+1}")
            
            if i < ENROLLMENT_CAPTURE_COUNT - 1:
                time.sleep(1.0)
    
    except Exception as e:
        print(f"ERROR during photo capture: {e}")
        speak_immediate("Something went wrong during photo capture.")
        return []
    
    speak_immediate(f"Excellent! I captured {successful_captures} photos. Now processing them...")
    return enrollment_images

def process_face_encodings_safe(images, name):
    global known_face_encodings, known_face_names
    
    if not images:
        speak_immediate("No images to process.")
        return False
    
    new_encodings = []
    successful_encodings = 0
    
    try:
        speak_immediate("Processing your photos. This may take a moment...")
        print(f"INFO: Processing {len(images)} images for {name}")
        
        for i, image in enumerate(images):
            try:
                print(f"INFO: Processing image {i+1}/{len(images)}")
                rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
                face_locations = face_recognition.face_locations(rgb_image, model="hog", number_of_times_to_upsample=1)
                
                if len(face_locations) == 1:
                    face_encodings = face_recognition.face_encodings(rgb_image, face_locations)
                    if face_encodings and len(face_encodings) > 0:
                        new_encodings.append(face_encodings[0])
                        successful_encodings += 1
                        print(f"SUCCESS: Encoded face from image {i+1}")
                    else:
                        print(f"WARNING: Could not encode face from image {i+1}")
                elif len(face_locations) == 0:
                    print(f"WARNING: No face found in image {i+1}")
                else:
                    print(f"WARNING: Found {len(face_locations)} faces in image {i+1}, expected 1")
                
                gc.collect()
                    
            except Exception as e:
                print(f"ERROR processing image {i+1}: {e}")
                continue
        
        print(f"INFO: Successfully encoded {successful_encodings} out of {len(images)} images")
        
        if successful_encodings >= 2:
            for encoding in new_encodings:
                known_face_encodings.append(encoding)
                known_face_names.append(name)
            
            if save_face_encodings_safe():
                speak_immediate(f"Fantastic! I've learned your face, {name}. I created {successful_encodings} reference encodings.")
                print(f"SUCCESS: Added {successful_encodings} face encodings for {name}")
                return True
            else:
                speak_immediate("I learned your face but couldn't save it. Please try again.")
                return False
        else:
            speak_immediate(f"I could only process {successful_encodings} photos clearly. I need at least 2 good images. Let's try again with better lighting.")
            return False
            
    except Exception as e:
        print(f"CRITICAL ERROR in face encoding: {e}")
        speak_immediate("There was a serious error processing your photos. Please try again.")
        return False
    finally:
        gc.collect()

def save_face_encodings_safe():
    try:
        if os.path.exists(ENCODINGS_PATH):
            backup_path = ENCODINGS_PATH.replace(".pickle", "_backup.pickle")
            import shutil
            shutil.copy2(ENCODINGS_PATH, backup_path)
            print(f"INFO: Created backup: {backup_path}")
        
        data = {
            "encodings": known_face_encodings,
            "names": known_face_names,
            "last_updated": datetime.now().isoformat(),
            "total_people": len(set(known_face_names))
        }
        
        temp_path = ENCODINGS_PATH + ".tmp"
        with open(temp_path, "wb") as f:
            pickle.dump(data, f)
        
        if os.path.exists(temp_path):
            os.replace(temp_path, ENCODINGS_PATH)
            print(f"SUCCESS: Face encodings saved! Total people known: {len(set(known_face_names))}")
            return True
        else:
            print("ERROR: Temporary file not created")
            return False
        
    except Exception as e:
        print(f"ERROR saving face encodings: {e}")
        return False

def perform_face_enrollment_safe():
    enrollment_active.set()
    
    try:
        print("INFO: Starting face enrollment process")
        speak_immediate("Great! Let's add your face to my memory.")
        
        user_name = get_user_name_via_voice()
        if not user_name:
            speak_immediate("I couldn't get your name. Please try enrollment again later.")
            return False
        
        print(f"INFO: Enrolling user: {user_name}")
        
        if user_name in known_face_names:
            speak_immediate(f"I already know someone named {user_name}. Would you like to add more photos? Say yes to continue or no to cancel.")
            response = listen_for_command(timeout=5)
            if not response or "no" in response.lower():
                speak_immediate("Enrollment cancelled.")
                return False
            else:
                speak_immediate(f"Adding more photos for {user_name}.")
        
        with state_lock:
            if latest_frame is None:
                speak_immediate("I can't access the camera right now. Please make sure the camera is working.")
                return False
        
        speak_immediate("Make sure you're well-lit and clearly visible to the camera.")
        time.sleep(2)
        
        enrollment_images = capture_enrollment_photos_fixed(user_name)
        
        if len(enrollment_images) < 2:
            speak_immediate("I didn't get enough clear photos. Please try again.")
            return False
        
        success = process_face_encodings_safe(enrollment_images, user_name)
        
        if success:
            speak_immediate(f"Perfect! I now recognize you, {user_name}. Try asking 'What's my name?' to test it!")
            print("SUCCESS: Face enrollment completed")
            return True
        else:
            speak_immediate("Enrollment didn't complete successfully. Please try again.")
            return False
            
    except Exception as e:
        print(f"CRITICAL ERROR during face enrollment: {e}")
        speak_immediate("A serious error occurred during enrollment. Please restart and try again.")
        return False
    finally:
        enrollment_active.clear()
        gc.collect()
        print("INFO: Face enrollment process ended")

def encode_image_for_llava(frame):
    try:
        resized = cv2.resize(frame, VISION_FRAME_SIZE, interpolation=cv2.INTER_AREA)
        rgb_frame = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        pil_image = Image.fromarray(rgb_frame)
        buffer = io.BytesIO()
        pil_image.save(buffer, format='JPEG', quality=80, optimize=True)
        img_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
        return img_base64
    except Exception as e:
        print(f"ERROR encoding image for LLaVA: {e}")
        return None

def analyze_scene_context(objects, faces):
    context = []
    if faces != "no faces" and "Unknown" not in faces:
        context.append(f"I recognize {faces}")
    elif faces != "no faces":
        context.append("I see familiar faces")
    
    if objects != "no objects":
        obj_list = objects.lower()
        if any(food in obj_list for food in ["cup", "bottle", "bowl"]):
            context.append("dining activity")
        if any(tech in obj_list for tech in ["laptop", "phone", "keyboard", "mouse"]):
            context.append("work environment")
        if any(item in obj_list for item in ["book", "paper"]):
            context.append("study/reading")
    
    return "; ".join(context) if context else "general scene"

def add_to_conversation_history(user_input, ai_response):
    global conversation_history
    conversation_history.append(f"User: {user_input}")
    conversation_history.append(f"AI: {ai_response}")
    if len(conversation_history) > 20:
        conversation_history = conversation_history[-20:]

# Initialize components (same as before)
try:
    porcupine = pvporcupine.create(
        access_key=PV_ACCESS_KEY,
        keyword_paths=[WAKE_PPN_PATH],
        sensitivities=[0.5]
    )
    pa = pyaudio.PyAudio()
    audio_stream = pa.open(
        rate=porcupine.sample_rate,
        channels=1,
        format=pyaudio.paInt16,
        input=True,
        frames_per_buffer=porcupine.frame_length
    )
    print("INFO: Wake word engine initialized.")
except Exception as e:
    print(f"FATAL: Porcupine init failed: {e}")
    sys.exit(1)

try:
    vosk_model = Model(VOSK_MODEL_PATH)
    print("INFO: Vosk model initialized.")
except Exception as e:
    print(f"FATAL: Vosk model load failed: {e}")
    sys.exit(1)

try:
    with open(ENCODINGS_PATH, "rb") as f:
        data = pickle.load(f)
        known_face_encodings = data["encodings"]
        known_face_names = data["names"]
    print(f"INFO: Face encodings loaded - I know {len(set(known_face_names))} people")
except FileNotFoundError:
    print("INFO: No existing encodings file found. Creating new one.")
    known_face_encodings = []
    known_face_names = []
    data = {"encodings": [], "names": [], "last_updated": datetime.now().isoformat()}
    with open(ENCODINGS_PATH, "wb") as f:
        pickle.dump(data, f)
except Exception as e:
    print(f"ERROR loading encodings: {e}")
    known_face_encodings = []
    known_face_names = []

try:
    yolo_model = torch.hub.load('ultralytics/yolov5', 'yolov5s', pretrained=True).to(YOLO_DEVICE)
    yolo_model.eval()
    print(f"INFO: YOLOv5s model loaded onto '{YOLO_DEVICE}'.")
except Exception as e:
    print(f"FATAL: YOLO load failed: {e}")
    sys.exit(1)

print("\n--- Enhanced RoboFriend with Real-Time Data Ready! ---")

# ------------------ THREAD FUNCTIONS (same as before) ------------------
def camera_thread():
    global latest_frame
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)
    cap.set(cv2.CAP_PROP_FPS, CAMERA_FPS)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc('M', 'J', 'P', 'G'))
    
    if not cap.isOpened():
        print("FATAL: Cannot open camera.")
        stop_event.set()
        return
    
    print(f"INFO: Camera optimized - {CAMERA_WIDTH}x{CAMERA_HEIGHT}@{CAMERA_FPS}fps")
    
    try:
        while not stop_event.is_set():
            ret, frame = cap.read()
            if not ret:
                time.sleep(0.001)
                continue
            with state_lock:
                latest_frame = frame.copy()
            time.sleep(1/120)
    finally:
        cap.release()
        print("INFO: Camera thread stopped.")

def vision_processing_thread():
    global processed_frame, latest_recognized_faces, latest_object_list, frame_processing_count
    
    while not stop_event.is_set():
        frame_copy = None
        with state_lock:
            if latest_frame is not None:
                frame_copy = latest_frame.copy()
        if frame_copy is None:
            time.sleep(0.1)
            continue

        do_heavy_processing = (frame_processing_count % PROCESSING_SKIP_FRAMES == 0)
        
        if do_heavy_processing and not enrollment_active.is_set():
            try:
                small = cv2.resize(frame_copy, (0, 0), fx=1/CV_SCALER, fy=1/CV_SCALER)
                rgb_small = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)

                faces_now = []
                objs_now = []

                if frame_processing_count % OBJECT_DETECTION_INTERVAL == 0:
                    try:
                        yolo_frame = cv2.resize(frame_copy, (416, 416))
                        results = yolo_model(yolo_frame)
                        df_list = results.pandas().xyxy
                        
                        if isinstance(df_list, list) and len(df_list) > 0:
                            df = df_list[0]
                            if 'name' in df.columns and len(df) > 0:
                                confident_objects = df[df['confidence'] > 0.5]
                                if len(confident_objects) > 0:
                                    objs_now = confident_objects['name'].tolist()
                        elif hasattr(df_list, 'columns') and 'name' in df_list.columns:
                            confident_objects = df_list[df_list['confidence'] > 0.5]
                            if len(confident_objects) > 0:
                                objs_now = confident_objects['name'].tolist()
                    except Exception as e:
                        if frame_processing_count % 100 == 0:
                            print(f"Vision->YOLO error: {e}")
                else:
                    try:
                        locs = face_recognition.face_locations(rgb_small, model="hog", number_of_times_to_upsample=FACE_UPSAMPLE_TIMES)
                        
                        if locs:
                            encs = face_recognition.face_encodings(rgb_small, locs)
                            names = []
                            for enc in encs:
                                matches = face_recognition.compare_faces(known_face_encodings, enc, tolerance=FACE_RECOGNITION_TOLERANCE)
                                name = "Unknown"
                                if known_face_encodings:
                                    dists = face_recognition.face_distance(known_face_encodings, enc)
                                    if len(dists) > 0:
                                        i = np.argmin(dists)
                                        if matches[i] and dists[i] < 0.5:
                                            name = known_face_names[i]
                                names.append(name)
                            faces_now = names
                    except Exception as e:
                        if frame_processing_count % 100 == 0:
                            print(f"Vision->Face error: {e}")

                with state_lock:
                    if faces_now:
                        latest_recognized_faces = ", ".join(sorted(set(faces_now)))
                    if objs_now:
                        latest_object_list = ", ".join(sorted(set(objs_now)))

            except Exception as e:
                if frame_processing_count % 100 == 0:
                    print(f"Vision processing error: {e}")

        try:
            with state_lock:
                if latest_frame is not None:
                    display_frame = latest_frame.copy()
                    
                    cv2.putText(display_frame, f"Faces: {latest_recognized_faces}", (10,30),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,255,0), 2)
                    cv2.putText(display_frame, f"Objects: {latest_object_list}", (10,65),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255,255,0), 2)
                    
                    status = f"ðŸ“· VISION + ðŸŒ REAL-TIME | GPU: {YOLO_DEVICE.upper()}"
                    cv2.putText(display_frame, status, (10,100),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0,255,255), 2)
                    
                    if enrollment_active.is_set():
                        cv2.putText(display_frame, "ðŸŽ¯ ENROLLMENT MODE ACTIVE", (10,135),
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,0,255), 2)
                    
                    cv2.putText(display_frame, f"Known: {len(set(known_face_names))} people", (10,170),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255,255,255), 1)
                    
                    processed_frame = display_frame.copy()
        except Exception:
            pass

        frame_processing_count += 1
        time.sleep(0.02)
    print("INFO: Vision processing thread stopped.")

def tts_worker_thread():
    use_sapi = False
    sapi_speaker = None
    engine = None

    try:
        import importlib
        win32com_spec = importlib.util.find_spec("win32com.client")
        if win32com_spec is not None:
            if HAVE_PYWIN32:
                try:
                    pythoncom.CoInitialize()
                except Exception as e:
                    print(f"WARNING: pythoncom.CoInitialize failed: {e}")

            import win32com.client
            try:
                sapi_speaker = win32com.client.Dispatch("SAPI.SpVoice")
                sapi_speaker.Rate = 2
                use_sapi = True
                print("INFO: Using Windows SAPI for TTS.")
            except Exception as e:
                print(f"WARNING: Windows SAPI init failed: {e}")
                sapi_speaker = None
    except Exception:
        sapi_speaker = None
        use_sapi = False

    if not use_sapi:
        try:
            engine = pyttsx3.init()
            engine.setProperty('rate', 175)
            engine.setProperty('volume', 1.0)
            print("INFO: Using pyttsx3 engine for TTS.")
        except Exception as e:
            engine = None
            print(f"WARNING: pyttsx3 init failed: {e}")

    while not stop_event.is_set():
        try:
            text = tts_queue.get(timeout=0.5)
        except queue.Empty:
            continue

        if text == "TERMINATE":
            break
        if not text or not text.strip():
            continue

        tts_is_speaking.set()
        try:
            if use_sapi and sapi_speaker is not None:
                try:
                    print(f"ðŸ¤– Speaking: {text}")
                    sapi_speaker.Speak(text)
                except Exception as e:
                    print(f"TTS SAPI error: {e}")
            elif engine is not None:
                try:
                    print(f"ðŸ¤– Speaking: {text}")
                    engine.say(text)
                    engine.runAndWait()
                except Exception as e:
                    print(f"TTS pyttsx3 error: {e}")
            else:
                print("ERROR: No TTS engine available")
        except Exception as e:
            print(f"TTS critical error: {e}")
        finally:
            tts_is_speaking.clear()

    try:
        if engine is not None:
            engine.stop()
    except Exception:
        pass

    if use_sapi and HAVE_PYWIN32:
        try:
            pythoncom.CoUninitialize()
        except Exception:
            pass

    print("INFO: TTS worker thread stopped.")

def listen_for_command(timeout=STT_TIMEOUT):
    print("ðŸŽ¤ Listening...")
    audio_q = queue.Queue()

    def callback(indata, frames, time_info, status):
        if status:
            print(status, file=sys.stderr)
        audio_q.put(bytes(indata))

    rec = KaldiRecognizer(vosk_model, 16000)
    raw = bytearray()
    start = time.time()
    
    try:
        with sd.RawInputStream(samplerate=16000, blocksize=8000, dtype='int16', channels=1, callback=callback):
            while time.time() - start < timeout:
                try:
                    data = audio_q.get(timeout=0.25)
                    raw.extend(data)
                    rec.AcceptWaveform(data)
                except queue.Empty:
                    continue
            
            res = json.loads(rec.FinalResult())
            text = res.get('text', '').strip()
            
            if not text and len(raw) > 0:
                audio_np = np.frombuffer(bytes(raw), dtype=np.int16)
                try:
                    reduced = nr.reduce_noise(y=audio_np.astype(np.float32), sr=16000, prop_decrease=0.8)
                    reduced = reduced.astype(np.int16)
                    rec.AcceptWaveform(reduced.tobytes())
                    res = json.loads(rec.FinalResult())
                    text = res.get('text', '').strip()
                except Exception:
                    pass
            
            return text
    except Exception as e:
        print(f"ERROR during listening: {e}")
        return ""

# ------------------ ðŸŒ ENHANCED LLaVA WITH REAL-TIME DATA ------------------
async def ask_llava_with_realtime_data(faces, objects, user_text, current_frame=None):
    """Enhanced LLaVA with real-time data integration"""
    
    try:
        # Classify user intent
        intents = enhanced_assistant.classify_intent(user_text, has_image=(current_frame is not None))
        print(f"ðŸŽ¯ Detected intents: {intents}")
        
        # Gather real-time data if needed
        real_time_data = {}
        if any(intent in ["news", "weather", "time"] for intent in intents):
            print("ðŸŒ Gathering real-time data...")
            real_time_data = await enhanced_assistant.gather_real_time_data(intents, user_text)
        
        # Build comprehensive context
        scene_context = analyze_scene_context(objects, faces)
        real_time_context = enhanced_assistant.format_real_time_data(real_time_data)
        
        # Conversation memory
        context_prompt = ""
        if conversation_history:
            recent = conversation_history[-4:]
            context_prompt = "\nRecent conversation:\n" + "\n".join(recent)
        
        if USE_VISION and current_frame is not None and "vision" in intents:
            img_base64 = encode_image_for_llava(current_frame)
            
            if img_base64:
                prompt = f"""You are RoboFriend, an intelligent AI assistant with computer vision and real-time data access.

VISUAL CONTEXT: I can see the current scene through my camera.
Scene analysis: {scene_context}
My sensors detect: faces={faces}, objects={objects}

{real_time_context}

{context_prompt}

USER QUERY: {user_text}

Instructions:
- Respond naturally in first person (I can see..., I notice..., According to the latest news...)
- Integrate visual information with real-time data when relevant
- Be conversational and helpful
- Keep response to 3-4 sentences maximum
- If asked about news, mention 1-2 specific headlines
- If asked about weather, give specific temperature and conditions

My response:"""
                
                payload = {
                    "model": OLLAMA_MODEL,
                    "prompt": prompt,
                    "images": [img_base64],
                    "options": {
                        "temperature": 0.3,
                        "num_ctx": 8000,
                        "num_predict": 200,
                        "top_p": 0.9,
                        "repeat_penalty": 1.1
                    },
                    "stream": False
                }
                print("ðŸ“·ðŸŒ Processing with LLaVA vision + real-time data...")
            else:
                # Text-only fallback with real-time data
                prompt = f"""You are RoboFriend, a helpful AI assistant.

{real_time_context}

Scene context: {scene_context}
My sensors detect: faces={faces}, objects={objects}
{context_prompt}

User: {user_text}

Respond naturally incorporating real-time information. 2-3 sentences max."""
                
                payload = {
                    "model": OLLAMA_MODEL,
                    "prompt": prompt,
                    "options": {"temperature": 0.25, "num_ctx": 4000},
                    "stream": False
                }
        else:
            # Text-only with real-time data
            prompt = f"""You are RoboFriend, a helpful AI assistant with real-time data access.

{real_time_context}

Environmental context: {scene_context}
My sensors detect: faces={faces}, objects={objects}
{context_prompt}

USER: {user_text}

Respond naturally incorporating real-time information when relevant. 2-3 sentences max."""
            
            payload = {
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "options": {"temperature": 0.25, "num_ctx": 4000},
                "stream": False
            }

        r = requests.post(OLLAMA_URL, json=payload, timeout=LLM_TIMEOUT)
        r.raise_for_status()
        resp = r.json().get("response", "").strip()
        
        # Clean response
        if "<think>" in resp:
            resp = resp.split("</think>")[-1].replace("<think>", "").strip()
        if len(resp) > 500:
            resp = resp[:500].rstrip() + "..."
        
        resp = resp.replace("The robot", "I").replace("RoboFriend", "I")
        add_to_conversation_history(user_text, resp)
        
        return resp or "I'm ready to help with current information!"
        
    except Exception as e:
        print(f"Enhanced LLaVA error: {e}")
        return "I'm having trouble accessing current information right now."

def speak(text):
    if not text:
        return
    clean = text.strip()
    if "<think>" in clean:
        if "</think>" in clean:
            clean = clean.split("</think>")[-1].strip()
        clean = clean.replace("<think>", "")
    clean = re.sub(r'[.]{2,}', '.', clean)
    clean = re.sub(r'[!]{2,}', '!', clean)
    if len(clean) > TTS_MAX_CHARS:
        clean = clean[:TTS_MAX_CHARS].rstrip() + "..."
    tts_queue.put(clean)

def log_chat(user, assistant):
    entry = {
        "timestamp": datetime.now().isoformat(),
        "user": user,
        "assistant": assistant,
        "scene_context": analyze_scene_context(latest_object_list, latest_recognized_faces),
        "vision_enabled": USE_VISION
    }
    try:
        with open(CHAT_HISTORY_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
    except Exception as e:
        print(f"Log error: {e}")

# ------------------ ðŸŒ ENHANCED WAKE LOOP ------------------
def wake_loop():
    """Enhanced wake loop with real-time data support"""
    consecutive_wake_detections = 0
    
    while not stop_event.is_set():
        try:
            pcm_bytes = audio_stream.read(porcupine.frame_length, exception_on_overflow=False)
            pcm = struct.unpack_from("h" * porcupine.frame_length, pcm_bytes)
            
            if porcupine.process(pcm) >= 0:
                consecutive_wake_detections += 1
                
                if consecutive_wake_detections > 1:
                    time.sleep(0.5)
                    consecutive_wake_detections = 0
                    continue
                
                if interaction_active.is_set() or tts_is_speaking.is_set():
                    consecutive_wake_detections = 0
                    continue
                    
                interaction_active.set()
                print("\nðŸ”Š Wake word detected!")
                
                user_text = listen_for_command(timeout=STT_TIMEOUT)
                if user_text and len(user_text.strip()) > 0:
                    print(f"You: {user_text}")
                    
                    if detect_enrollment_request(user_text):
                        print("ðŸŽ¯ Face enrollment requested!")
                        try:
                            success = perform_face_enrollment_safe()
                            if success:
                                print("âœ… Face enrollment completed!")
                            else:
                                print("âŒ Face enrollment failed")
                        except Exception as e:
                            print(f"ENROLLMENT ERROR: {e}")
                            speak_immediate("Enrollment failed. Please try again.")
                    else:
                        # ðŸŒ ENHANCED INTERACTION WITH REAL-TIME DATA
                        try:
                            current_frame = None
                            with state_lock:
                                faces = latest_recognized_faces
                                objs = latest_object_list
                                if latest_frame is not None:
                                    current_frame = latest_frame.copy()
                            
                            # Use async function for real-time data
                            loop = asyncio.new_event_loop()
                            asyncio.set_event_loop(loop)
                            response = loop.run_until_complete(
                                ask_llava_with_realtime_data(faces, objs, user_text, current_frame)
                            )
                            loop.close()
                            
                            print(f"AI: {response}")
                            speak(response)
                            log_chat(user_text, response)
                        except Exception as e:
                            print(f"INTERACTION ERROR: {e}")
                            speak("Sorry, I had trouble processing that request.")
                        
                interaction_active.clear()
                consecutive_wake_detections = 0
            else:
                consecutive_wake_detections = 0
                
        except Exception as e:
            print(f"ERROR in wake_loop: {e}")
            consecutive_wake_detections = 0
            time.sleep(0.2)
    print("INFO: Wake loop thread stopped.")

# ------------------ MAIN ------------------
if __name__ == "__main__":
    threads = [
        threading.Thread(target=camera_thread, daemon=True, name="Camera"),
        threading.Thread(target=vision_processing_thread, daemon=True, name="Vision"),
        threading.Thread(target=tts_worker_thread, daemon=True, name="TTS"),
        threading.Thread(target=wake_loop, daemon=True, name="WakeLoop")
    ]
    
    for t in threads:
        t.start()
        print(f"INFO: Started {t.name} thread")

    display_frame_count = 0
    try:
        print("\nðŸš€ Enhanced RoboFriend with Real-Time Data Running!")
        print("ðŸ’¡ Vision Commands:")
        print("   - 'What do you see?', 'Describe this room', 'What am I holding?'")
        print("ðŸŒ Real-Time Commands:")
        print("   - 'What's the latest news?', 'News about AI', 'Breaking news'")
        print("   - 'What's the weather?', 'Weather in Tokyo', 'How's the weather?'")
        print("   - 'What time is it?'")
        print("ðŸŽ¯ Face Enrollment:")
        print("   - 'Say my name', 'Learn my face', 'Remember me'")
        print("ðŸ”§ Mixed Commands:")
        print("   - 'Show me the weather while I work' (vision + weather)")
        print("   - 'What's the news? Also, what do you see?' (news + vision)")
        
        while not stop_event.is_set():
            if display_frame_count % DISPLAY_SKIP_FRAMES == 0:
                frame_to_show = None
                with state_lock:
                    if processed_frame is not None:
                        frame_to_show = processed_frame.copy()
                    elif latest_frame is not None:
                        frame_to_show = latest_frame.copy()
                
                if frame_to_show is not None:
                    cv2.imshow("ðŸŒ RoboFriend - Vision + Real-Time Data", frame_to_show)
            
            display_frame_count += 1
            
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                print("INFO: 'q' pressed. Shutting down...")
                break
            elif key == ord('v'):
                USE_VISION = not USE_VISION
                print(f"INFO: Vision mode {'enabled' if USE_VISION else 'disabled'}")
                
    except KeyboardInterrupt:
        print("INFO: Keyboard interrupt. Shutting down...")
    finally:
        print("ðŸ›‘ Shutting down enhanced assistant...")
        stop_event.set()
        tts_queue.put("TERMINATE")

        for t in threads:
            try:
                t.join(timeout=5)
                print(f"INFO: {t.name} thread stopped")
            except Exception:
                pass

        try:
            porcupine.delete()
            audio_stream.stop_stream()
            audio_stream.close()
            pa.terminate()
            cv2.destroyAllWindows()
        except Exception:
            pass

        print("ðŸ›‘ Enhanced RoboFriend Shutdown Complete!")
        print(f"ðŸ‘¥ People I know: {len(set(known_face_names))}")