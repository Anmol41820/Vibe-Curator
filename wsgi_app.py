import os
import json
import time
import requests
from flask import Flask, request, jsonify, render_template_string

# --- Configuration ---

# We define these globally, but the main entry point will handle API Key injection
GEMINI_API_KEY = "AIzaSyCZHK0izVbmJDdphuCCsJfU6aqt90aRq8I"
API_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models/"
GEMINI_MODEL = "gemini-2.5-flash-preview-09-2025"

def create_app():
    app = Flask(__name__)
    # Note: Secret key not strictly necessary for this setup but good practice
    app.config['SECRET_KEY'] = os.environ.get('FLASK_SECRET_KEY', 'default_secret')

    # --- Utility Functions ---

    def get_gemini_response(prompt, system_prompt, response_schema, use_grounding=False):
        """
        Calls the Gemini API with structured output and exponential backoff.
        """
        global GEMINI_API_KEY
        
        # Ensure the API Key is read from environment variables on the serverless side
        current_api_key = os.environ.get("GEMINI_API_KEY", GEMINI_API_KEY)
        if not current_api_key:
            error_msg = "Error: GEMINI_API_KEY not set in environment."
            print(error_msg)
            return {"error": error_msg}

        api_url = f"{API_BASE_URL}{GEMINI_MODEL}:generateContent?key={current_api_key}"
        
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": { 
                "responseMimeType": "application/json",
                "responseSchema": response_schema
            },
            "systemInstruction": {"parts": [{"text": system_prompt}]},
        }
        
        if use_grounding:
            payload["tools"] = [{"google_search": {}}]

        max_retries = 5
        for attempt in range(max_retries):
            try:
                response = requests.post(api_url, json=payload, headers={'Content-Type': 'application/json'})
                response.raise_for_status() # Raise an exception for bad status codes

                result = response.json()
                candidate = result.get('candidates', [{}])[0]
                
                if candidate and candidate.get('content') and candidate['content']['parts']:
                    json_text = candidate['content']['parts'][0]['text']
                    return json.loads(json_text)

            except requests.exceptions.RequestException as e:
                print(f"API request failed on attempt {attempt + 1}: {e}")
                if attempt < max_retries - 1:
                    sleep_time = 2 ** attempt
                    time.sleep(sleep_time)
                else:
                    return {"error": "Failed to connect to the AI service after multiple retries."}
            except json.JSONDecodeError:
                print("AI response was not valid JSON.")
                return {"error": "AI generated an unparsable response."}

        return {"error": "Failed to get a recommendation from the AI."}


    def get_mock_weather(lat, lon):
        """
        Mocks a weather condition and city name based on coordinates for demonstration.
        """
        try:
            lat = float(lat)
            lon = float(lon)
        except (ValueError, TypeError):
            return "Unknown Location", "Clear" # Default if coordinates are invalid

        # Simple logic to mock conditions:
        if 30 < lat < 50 and -120 < lon < -70:
            if time.time() % 4 < 1: 
                vibe = "Rain"
                city = "Seattle"
            elif time.time() % 4 < 2:
                vibe = "Sun"
                city = "Miami"
            elif time.time() % 4 < 3:
                vibe = "Cloud"
                city = "New York"
            else:
                vibe = "Clear"
                city = "San Diego"
        else:
            vibe = "Clear"
            city = "A Global City"

        # Map the vibe to a descriptive condition
        if vibe == "Sun":
            condition = "Sunny and Clear"
        elif vibe == "Rain":
            condition = "Light Rain or Drizzle"
        elif vibe == "Cloud":
            condition = "Overcast and Cloudy"
        else:
            condition = "Clear and Mild"

        return city, condition, vibe, vibe 

    # --- API Routes ---

    @app.route('/api/weather', methods=['POST'])
    def get_weather():
        """Endpoint to mock weather based on user location."""
        data = request.json
        if not data or 'lat' not in data or 'lon' not in data:
            return jsonify({"error": "Latitude and longitude required."}), 400

        city, condition, vibe, _ = get_mock_weather(data['lat'], data['lon'])
        return jsonify({
            "city": city,
            "condition": condition,
            "vibe": vibe
        })

    @app.route('/api/recommendations', methods=['POST'])
    def get_recommendations():
        """Endpoint to get AI recommendations based on the weather vibe."""
        data = request.json
        vibe = data.get('vibe', 'Clear')
        category = data.get('category') 

        PUBLIC_AUDIO_MOCK_URL = "https://actions.google.com/sounds/v1/alarms/alarm_chime.ogg"
        POSTER_PLACEHOLDER_URL = "https://placehold.co/80x128/0f172a/94a3b8?text=Poster"
        
        if category == 'music':
            system_prompt = f"You are a Vibe DJ. Based on the user's weather condition, recommend a playlist of exactly 10 songs (title, artist, and a preview URL). Ensure the songs match the mood of the weather."
            prompt = f"The current weather vibe is '{vibe}'. Suggest a playlist. Use the following URL for the previewUrl field: {PUBLIC_AUDIO_MOCK_URL}"
            schema = {
                "type": "OBJECT",
                "properties": {
                    "playlistName": {"type": "STRING", "description": "A catchy name for the playlist."},
                    "songs": {
                        "type": "ARRAY",
                        "description": "A list of exactly 10 songs.",
                        "items": {
                            "type": "OBJECT",
                            "properties": {
                                "title": {"type": "STRING"},
                                "artist": {"type": "STRING"},
                                "previewUrl": {"type": "STRING", "description": f"Must be {PUBLIC_AUDIO_MOCK_URL}"}
                            },
                            "required": ["title", "artist", "previewUrl"]
                        }
                    }
                },
                "required": ["playlistName", "songs"]
            }
        
        elif category == 'movies':
            system_prompt = f"You are a Vibe Critic. Based on the user's weather condition, recommend exactly 5 movies or web series (title, year, summary, and a mock poster URL). Ensure the recommendations match the mood of the weather."
            prompt = f"The current weather vibe is '{vibe}'. Suggest 5 movies or series. Use the following URL for the posterUrl field: {POSTER_PLACEHOLDER_URL}"
            schema = {
                "type": "OBJECT",
                "properties": {
                    "categoryTitle": {"type": "STRING", "description": "A title for the movie/series recommendation list."},
                    "items": {
                        "type": "ARRAY",
                        "description": "A list of exactly 5 movies or web series.",
                        "items": {
                            "type": "OBJECT",
                            "properties": {
                                "title": {"type": "STRING"},
                                "year": {"type": "STRING"},
                                "summary": {"type": "STRING"},
                                "posterUrl": {"type": "STRING", "description": f"Must be {POSTER_PLACEHOLDER_URL}"}
                            },
                            "required": ["title", "year", "summary", "posterUrl"]
                        }
                    }
                },
                "required": ["categoryTitle", "items"]
            }

        else:
            return jsonify({"error": "Invalid recommendation category."}), 400

        result = get_gemini_response(prompt, system_prompt, schema, use_grounding=False)
        
        if not result.get('error') and category == 'music':
            for song in result.get('songs', []):
                song['previewUrl'] = PUBLIC_AUDIO_MOCK_URL
        
        return jsonify(result)


    # --- Main Route (Serves HTML) ---

    @app.route('/', defaults={'path': ''})
    @app.route('/<path:path>')
    def index(path):
        """Serves the main Vibe Curator HTML page."""
        
        html_content = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Vibe Curator 🌦️</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@100..900&display=swap" rel="stylesheet">
    <style>
        /* Define custom Tailwind color variables for dynamic theming */
        :root {{
            --bg-start: #3b82f6; /* Default Blue */
            --bg-end: #1d4ed8;
            --primary-color: #f1f5f9; /* Default text white/slate */
            --button-bg: #4f46e5;
            --button-hover: #6366f1;
        }}

        /* --- THEME COLORS --- */
        .bg-vibe-sun {{
            --bg-start: #fde047; /* Bright Yellow */
            --bg-end: #fb923c;   /* Warm Orange */
            --primary-color: #1f2937; /* Dark text for bright background */
            --button-bg: #ea580c;
            --button-hover: #fb923c;
        }}
        .bg-vibe-rain {{
            --bg-start: #475569; /* Slate Gray */
            --bg-end: #1e293b;   /* Dark Blue/Gray */
            --primary-color: #e5e7eb; /* Light text */
            --button-bg: #64748b;
            --button-hover: #94a3b8;
        }}
        .bg-vibe-cloud {{
            --bg-start: #cbd5e1; /* Light Gray */
            --bg-end: #64748b;   /* Medium Gray */
            --primary-color: #1f2937; /* Dark text */
            --button-bg: #475569;
            --button-hover: #64748b;
        }}
        .bg-vibe-clear {{
            --bg-start: #60a5fa; /* Sky Blue */
            --bg-end: #3b82f6;   /* Medium Blue */
            --primary-color: #f1f5f9;
            --button-bg: #1d4ed8;
            --button-hover: #2563eb;
        }}

        /* --- BASE STYLES & ANIMATION SETUP (ENHANCED) --- */
        body {{
            font-family: 'Inter', sans-serif;
            /* Smoother, slower transition for greater visual impact */
            transition: background 1.2s ease; 
            min-height: 100vh;
            background: linear-gradient(135deg, var(--bg-start), var(--bg-end));
            color: var(--primary-color);
            position: relative; /* Needed for pseudo-element */
        }}

        /* Animation Overlay Pseudo-element - Increased opacity for visibility */
        body::after {{
            content: '';
            position: absolute;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            pointer-events: none;
            z-index: 0; /* Behind content */
            opacity: 0.9; /* Increased from 0.7 */
            transition: opacity 0.8s ease;
            /* Essential: Cover the whole screen, but allow content to sit above and scroll */
            position: fixed; 
        }}

        .vibe-card {{
            background-color: rgba(255, 255, 255, 0.15); /* Slightly less transparent */
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255, 255, 255, 0.3); /* Stronger border for separation */
            z-index: 10; /* Ensure card is above background animation */
            position: relative;
        }}

        .vibe-button {{
            background-color: var(--button-bg);
            transition: background-color 0.3s ease, transform 0.1s ease;
            box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
        }}
        .vibe-button:hover {{
            background-color: var(--button-hover);
            transform: translateY(-2px); /* More pronounced lift */
            box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.2);
        }}

        /* --- VIBE-SPECIFIC KEYFRAME ANIMATIONS (ENHANCED) --- */

        /* Sun Animation: Subtle pulsing light */
        .bg-vibe-sun::after {{
            background: radial-gradient(circle at 80% 20%, rgba(255, 255, 100, 0.6) 10%, transparent 70%); /* Brighter highlight */
            animation: sun-shine 10s infinite alternate;
        }}
        @keyframes sun-shine {{
            from {{ transform: scale(1.0); opacity: 0.8; }}
            to {{ transform: scale(1.1); opacity: 1.0; }}
        }}

        /* Rain Animation: Falling vertical lines - FASTER AND DENSER */
        .bg-vibe-rain::after {{
            background-image: repeating-linear-gradient(
                0deg, 
                rgba(255, 255, 255, 0.4), /* Changed to white streaks for visibility */
                rgba(255, 255, 255, 0.4) 2px, /* Increased thickness to 2px */
                transparent 2px, 
                transparent 8px /* Reduced spacing */
            );
            background-size: 100% 80px; /* Reduced size for closer lines */
            animation: rain-fall 0.4s linear infinite; /* Increased speed */
        }}
        @keyframes rain-fall {{
            from {{ background-position: 0 0; }}
            to {{ background-position: 0 80px; }}
        }}

        /* Cloud Animation: Slow, diagonal drift - SLIGHTLY FASTER */
        .bg-vibe-cloud::after {{
            background: repeating-linear-gradient(
                -45deg,
                rgba(255, 255, 255, 0.3),
                rgba(255, 255, 255, 0.3) 25px,
                transparent 25px,
                transparent 50px
            );
            background-size: 200% 200%;
            animation: cloud-drift 60s linear infinite; /* Slightly faster drift */
        }}
        @keyframes cloud-drift {{
            from {{ background-position: 0% 0%; }}
            to {{ background-position: 100% 100%; }}
        }}
        
        /* Clear Animation: Subtle, slow wave/breath effect */
        .bg-vibe-clear::after {{
            background: radial-gradient(circle, rgba(255, 255, 255, 0.4) 15%, transparent 70%); /* Stronger effect */
            animation: clear-breath 15s infinite ease-in-out alternate;
        }}
        @keyframes clear-breath {{
            from {{ transform: scale(1.0); opacity: 0.7; }}
            to {{ transform: scale(1.3); opacity: 1.0; }} /* More pronounced scaling */
        }}

        /* Ensure content is positioned correctly */
        #app {{
            z-index: 10;
        }}
    </style>
</head>
<body class="p-4 sm:p-8">

    <!-- Added 'mx-auto' for horizontal centering when body is not a flex container -->
    <div id="app" class="w-full max-w-4xl p-6 md:p-10 rounded-xl shadow-2xl vibe-card mx-auto">
        <header class="text-center mb-10">
            <h1 class="text-4xl sm:text-5xl font-extrabold mb-2">Vibe Curator 🎧🎬</h1>
            <p class="text-lg opacity-80">Your weather, your entertainment.</p>
        </header>

        <!-- Location and Weather Display -->
        <section class="mb-8 p-4 rounded-lg bg-white/20">
            <h2 id="status-message" class="text-xl font-semibold mb-2">
                Locating your vibe... 🌍
            </h2>
            <div id="weather-info" class="text-center space-y-2 hidden">
                <p class="text-xl font-medium">📍 <span id="city-name"></span></p>
                <p class="text-3xl font-bold">☁️ <span id="weather-condition"></span></p>
                <p class="text-sm opacity-70 italic">Vibe: <span id="vibe-keyword"></span></p>
            </div>
        </section>

        <!-- Recommendation Buttons -->
        <section id="controls" class="flex flex-col sm:flex-row gap-4 mb-10 hidden">
            <button id="song-button" class="vibe-button flex-1 py-3 rounded-lg font-bold shadow-lg hover:shadow-xl">
                🎶 Discover Songs
            </button>
            <button id="movie-button" class="vibe-button flex-1 py-3 rounded-lg font-bold shadow-lg hover:shadow-xl">
                🍿 Find Movies / Series
            </button>
        </section>
        
        <!-- Loading Indicator -->
        <div id="loading" class="text-center py-10 hidden">
            <svg class="animate-spin h-8 w-8 text-white mx-auto" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
            </svg>
            <p class="mt-3">Consulting the Vibe AI...</p>
        </div>

        <!-- Results Display -->
        <section id="results-area" class="mt-8">
            <h2 id="results-title" class="text-3xl font-bold mb-4 text-center hidden"></h2>
            
            <!-- Music Player / Playlist -->
            <div id="music-results" class="space-y-4 hidden">
                <!-- Music items will be inserted here -->
            </div>

            <!-- Movie/Series List -->
            <div id="movie-results" class="grid grid-cols-1 md:grid-cols-2 gap-6 hidden">
                <!-- Movie items will be inserted here -->
            </div>
            
            <!-- Error Message Box -->
            <div id="error-message" class="hidden p-4 bg-red-800/80 rounded-lg text-white font-medium"></div>

        </section>
    </div>

    <!-- The fixed JavaScript logic that runs client-side -->
    <script>
        const API_KEY = ""; // Kept empty, handled by Canvas runtime for API calls
        // In Netlify, the base URL for the function endpoint will be /<function-name>/<flask-route>
        const apiBaseUrl = '/.netlify/functions/main/api'; 

        let currentVibe = null;

        const ui = {{
            status: document.getElementById('status-message'),
            weatherInfo: document.getElementById('weather-info'),
            city: document.getElementById('city-name'),
            condition: document.getElementById('weather-condition'),
            vibe: document.getElementById('vibe-keyword'),
            controls: document.getElementById('controls'),
            songButton: document.getElementById('song-button'),
            movieButton: document.getElementById('movie-button'),
            loading: document.getElementById('loading'),
            resultsArea: document.getElementById('results-area'),
            resultsTitle: document.getElementById('results-title'),
            musicResults: document.getElementById('music-results'),
            movieResults: document.getElementById('movie-results'),
            error: document.getElementById('error-message')
        }};

        function showError(message) {{
            ui.error.textContent = message;
            ui.error.classList.remove('hidden');
        }}

        function hideAllResults() {{
            ui.resultsTitle.classList.add('hidden');
            ui.musicResults.classList.add('hidden');
            ui.movieResults.classList.add('hidden');
            ui.error.classList.add('hidden');
        }}

        function setVibeTheme(vibeKeyword) {{
            const body = document.body;
            // Remove all existing vibe classes
            body.className = body.className.split(' ').filter(c => !c.startsWith('bg-vibe-')).join(' ');
            
            // Add the new vibe class and the base classes
            body.classList.add('bg-vibe-' + vibeKeyword.toLowerCase());
        }}

        // --- Geolocation and Weather Fetching ---

        function fetchWeather(lat, lon) {{
            ui.status.textContent = "Fetching weather vibe...";
            // Note: The /weather route is now part of the function path
            fetch(`${{apiBaseUrl}}/weather`, {{ 
                method: 'POST',
                headers: {{'Content-Type': 'application/json'}},
                body: JSON.stringify({{ lat, lon }})
            }})
            .then(response => response.json())
            .then(data => {{
                if (data.error) {{
                    showError(`Weather API Error: ${{data.error}}`);
                    ui.status.textContent = "Could not get local weather.";
                    return;
                }}
                
                // Set global vibe variable
                currentVibe = data.vibe;
                
                // Update UI elements and set theme
                setVibeTheme(data.vibe.toLowerCase());
                ui.city.textContent = data.city;
                ui.condition.textContent = data.condition;
                ui.vibe.textContent = data.vibe;
                
                // Show the weather info and controls
                ui.status.classList.add('hidden');
                ui.weatherInfo.classList.remove('hidden');
                ui.controls.classList.remove('hidden');
            }})
            .catch(e => {{
                showError(`Network error while fetching weather: ${{e.message}}`);
                ui.status.textContent = "Error fetching weather.";
            }});
        }}

        function getLocation() {{
            if (!navigator.geolocation) {{
                showError('Geolocation is not supported by your browser.');
                ui.status.textContent = "Location required.";
            }} else {{
                navigator.geolocation.getCurrentPosition(
                    (position) => {{
                        fetchWeather(position.coords.latitude, position.coords.longitude);
                    }},
                    (error) => {{
                        showError(`Location access denied. Using default vibe.`);
                        // Fallback to a default vibe
                        fetchWeather(40.7128, -74.0060); 
                    }}
                );
            }}
        }}

        // --- Recommendation Fetching ---

        function fetchRecommendations(category) {{
            if (!currentVibe) {{
                showError("Please wait for the weather vibe to load first.");
                return;
            }}
            
            hideAllResults();
            ui.loading.classList.remove('hidden');

            fetch(`${{apiBaseUrl}}/recommendations`, {{ // Note: Changed base URL
                method: 'POST',
                headers: {{'Content-Type': 'application/json'}},
                body: JSON.stringify({{ vibe: currentVibe, category: category }})
            }})
            .then(response => response.json())
            .then(data => {{
                ui.loading.classList.add('hidden');
                
                // Check for error returned by Python backend (API Key missing)
                if (data.error) {{
                    showError(`AI Error: ${{data.error}}`);
                    return;
                }}
                
                if (category === 'music') {{
                    renderMusic(data);
                }} else if (category === 'movies') {{
                    renderMovies(data);
                }}
            }})
            .catch(e => {{
                ui.loading.classList.add('hidden');
                showError(`Network error during AI call: ${{e.message}}`);
            }});
        }}

        // --- Rendering Functions ---

        function renderMusic(data) {{
            ui.musicResults.innerHTML = '';
            ui.resultsTitle.textContent = data.playlistName || 'Recommended Playlist';
            ui.resultsTitle.classList.remove('hidden');
            ui.musicResults.classList.remove('hidden');

            data.songs.forEach((song, index) => {{
                const item = document.createElement('div');
                item.className = 'flex items-center justify-between p-3 rounded-lg vibe-card';
                item.innerHTML = `
                    <div class="flex-1 min-w-0">
                        <p class="font-bold truncate">${{song.title}}</p>
                        <p class="text-sm opacity-70">${{song.artist}}</p>
                    </div>
                    <!-- Audio element is populated with the guaranteed working URL -->
                    <audio controls class="ml-4 w-1/3 min-w-[150px]">
                        <source src="${{song.previewUrl}}" type="audio/ogg">
                        Your browser does not support the audio element.
                    </audio>
                `;
                ui.musicResults.appendChild(item);
            }});
        }}

        function renderMovies(data) {{
            ui.movieResults.innerHTML = '';
            ui.resultsTitle.textContent = data.categoryTitle || 'Movies & Series Vibe';
            ui.resultsTitle.classList.remove('hidden');
            ui.movieResults.classList.remove('hidden');

            data.items.forEach(item => {{
                const card = document.createElement('div');
                card.className = 'flex gap-4 p-4 rounded-lg vibe-card shadow-md';
                card.innerHTML = `
                    <!-- Fixed height class (h-32) and reliable placeholder URL for visibility -->
                    <img src="${{item.posterUrl}}" alt="Poster for ${{item.title}}" 
                         class="w-20 h-32 rounded object-cover flex-shrink-0"
                         onerror="this.onerror=null; this.src='https://placehold.co/80x128/0f172a/94a3b8?text=Poster';">
                    <div class="flex-1">
                        <h3 class="text-xl font-bold mb-1">${{item.title}} <span class="text-sm opacity-70">(${{item.year}})</span></h3>
                        <p class="text-sm opacity-90">${{item.summary}}</p>
                    </div>
                `;
                ui.movieResults.appendChild(card);
            }});
        }}

        // --- Event Listeners ---

        ui.songButton.addEventListener('click', () => fetchRecommendations('music'));
        ui.movieButton.addEventListener('click', () => fetchRecommendations('movies'));

        // Start the process
        getLocation();

    </script>
</body>
</html>
"""
        return render_template_string(html_content)
    
    return app