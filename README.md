# 🤖 RoboFriend: Advanced AI Assistant Robot

**RoboFriend** is a cutting-edge, locally-hosted AI assistant that combines **Computer Vision**, **Voice Interaction**, and **Local LLMs** to create a truly interactive robotic companion. It can see you, recognize your face, talk to you, and provide real-time information about the world.

## ✨ Features

### 🧠 Core Intelligence
*   **Local LLM Brain**: Powered by **Ollama** (supports DeepSeek, LLaVA, TinyLlama) for private, offline intelligence.
*   **Context Awareness**: Understands visual context (e.g., "I see you and a laptop") and conversation history.

### 👀 Computer Vision ("The Eyes")
*   **Object Detection**: Real-time object recognition using **YOLOv5** (e.g., detecting cups, phones, laptops).
*   **Face Recognition**: Identifies known users and greets them by name.
*   **Face Enrollment**: "Learn my face" feature allows you to teach the robot new faces via voice commands.

### 🗣️ Voice Interaction ("The Ears & Mouth")
*   **Wake Word**: Listens for **"Hey Robo"** efficiently using **Picovoice Porcupine**.
*   **Speech Recognition**: Offline speech-to-text using **Vosk**.
*   **TTS with Interruption**: Speaks naturally using `pyttsx3` and can be interrupted mid-sentence (Full Duplex).

### 🌐 Real-Time Data
*   **Live News**: Fetches top headlines via **NewsAPI**.
*   **Live Weather**: Provides accurate weather forecasts via **OpenWeatherMap**.

---

## 🛠️ Technology Stack

### Software
*   **Language**: Python 3.9+
*   **Vision**: `opencv-python`, `face_recognition`, `torch` (YOLOv5)
*   **Audio**: `pyaudio`, `sounddevice`, `vosk`, `pvporcupine`
*   **LLM Interface**: `ollama`, `requests`
*   **Data**: `aiohttp` (Async fetching)

### Services Used
1.  **[Ollama](https://ollama.ai/)**: Runs the Large Language Models locally.
2.  **[Picovoice Porcupine](https://picovoice.ai/platform/porcupine/)**: Wake word detection.
3.  **[Vosk](https://alphacephei.com/vosk/)**: Offline speech recognition.
4.  **[NewsAPI](https://newsapi.org/)**: Real-time news aggregation.
5.  **[OpenWeatherMap](https://openweathermap.org/)**: Weather data.

---

## 🚀 Installation & Usage

### 1. Prerequisites
*   Windows 10/11 (Python 3.9+ recommended)
*   **Ollama** installed and running (`ollama serve`).
*   A webcam and microphone.

### 2. Setup
Clone the repository:
```bash
git clone https://github.com/samirkumar13/robofriend.git
cd robofriend
```

Install dependencies:
```bash
pip install -r requirements.txt
```
*(Note: You may need to install `dlib` and `pyaudio` binaries manually if pip fails)*

### 3. Models Setup
Ensure you have the required models in the project directory:
*   `vosk-model-en-in-0.5/` (Extract to project root)
*   `model/Hey-Robo_en_windows_v3_0_0.ppn` (Wake word file)
*   `yolov5s.pt` (Will auto-download)

### 4. Running RoboFriend
Start the assistant:
```bash
python main.py
```

### 5. Interaction Guide
*   **Wake it up**: Say **"Hey Robo"**.
*   **Introduction**: "What is my name?" / "Who am I?"
*   **Enrollment**: "Learn my face" / "Add my face" (Follow voice instructions).
*   **News**: "What's the news today?"
*   **Weather**: "What's the weather in London?"
*   **Vision**: "What do you see?"

---

## 📁 Directory Structure
*   `main.py`: The core application loop (Integrated Vision, Voice, LLM).
*   `encodings.pickle`: Database of learned faces.
*   `enrollment_photos/`: Temporary storage for face learning.
*   `requirements.txt`: Python dependencies.

## ⚠️ Notes
*   **Privacy**: Face data (`encodings.pickle`) and Chat History are stored **locally**.
*   **Performance**: A GPU (CUDA) is recommended for smoother object detection.

---
**Author**: Samir Kumar
