import os
import json
import base64
import websockets
from fastapi import WebSocket
from dotenv import load_dotenv
load_dotenv()
# (In production, load this from your .env file)
SARVAM_API_KEY = os.getenv("SARVAM_API_KEY")

async def stream_text_to_speech(text: str, websocket: WebSocket):
    """
    Takes text, sends it to Sarvam's TTS API, and streams the audio 
    bytes directly back to the user's browser.
    """
    # Sarvam's endpoint for generating speech
    url = "https://api.sarvam.ai/text-to-speech"
    
    # We will use their REST API for this iteration, but stream the chunks 
    # back to the client via our FastAPI WebSocket.
    headers = {
        "api-subscription-key": SARVAM_API_KEY,
        "Content-Type": "application/json"
    }
    
    payload = {
        "text": text, # v3 uses 'text' instead of an 'inputs' array
        "target_language_code": "en-IN", 
        "speaker": "ritu", # 'ritu' is an incredibly natural female voice in v3
        "model": "bulbul:v3",
        "pace": 1.05
    }

    import httpx
    
    # We use httpx for async HTTP requests so we don't block our server
    async with httpx.AsyncClient() as client:
        try:
            print(f"Sending to Sarvam: {text[:50]}...")
            response = await client.post(url, json=payload, headers=headers, timeout=10.0)
            
            if response.status_code == 200:
                data = response.json()
                # Sarvam returns audio as a base64 encoded string
                audio_base64 = data.get("audios", [])[0]
                
                # Send the audio string down our WebSocket pipe to the frontend
                await websocket.send_json({
                    "type": "audio",
                    "data": audio_base64
                })
            else:
                print(f"Sarvam Error: {response.text}")
        except Exception as e:
            print(f"TTS Error: {e}")